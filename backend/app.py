from functools import wraps
from flask import Flask, jsonify, request, g
from flask_cors import CORS
from flask_mysqldb import MySQL
from dotenv import load_dotenv
import os
import datetime
import jwt
import MySQLdb
from werkzeug.security import check_password_hash
from email_service import enviar_email
from ml_service import predict_priority, priority_label, risk_score, predict_completion_days

# =========================
# CONFIGURACIÓN
# =========================

load_dotenv()

SECRET_KEY = os.getenv("SECRET_KEY", "municipalidad_secret_key")
API_HOST = os.getenv("API_HOST", "0.0.0.0")
API_PORT = int(os.getenv("API_PORT", 5000))

app = Flask(__name__)
CORS(app)

app.config["MYSQL_HOST"] = os.getenv("MYSQL_HOST")
app.config["MYSQL_USER"] = os.getenv("MYSQL_USER")
app.config["MYSQL_PASSWORD"] = os.getenv("MYSQL_PASSWORD")
app.config["MYSQL_DB"] = os.getenv("MYSQL_DB")
app.config["MYSQL_PORT"] = int(os.getenv("MYSQL_PORT", 3306))

mysql = MySQL(app)

PRIORITY_MAP = {
    1: "Alta",
    2: "Media",
    3: "Baja",
}

STATUS_MAP = {
    1: "Pendiente",
    2: "En Proceso",
    3: "Aprobado",
    4: "Rechazado",
}

VALID_ROLES = {"admin", "operador", "ciudadano"}

# =========================
# UTILIDADES
# =========================

def auth_error(message="Token inválido"):
    return jsonify({"mensaje": message}), 401


def get_authorization_token():
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        return auth_header[7:]
    return auth_header


def decode_token(token):
    try:
        return jwt.decode(token, SECRET_KEY, algorithms=["HS256"])
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None


def get_db_cursor():
    try:
        connection = mysql.connection
        try:
            connection.ping()
        except MySQLdb.OperationalError:
            try:
                connection.close()
            except Exception:
                pass
            connection = mysql.connection
            connection.ping()
        return connection.cursor()
    except MySQLdb.OperationalError as err:
        raise RuntimeError(f"Error de conexión a la base de datos: {err}")


def query_user_by_email(email):
    cursor = get_db_cursor()
    cursor.execute(
        "SELECT id, nombre, email, password, rol FROM usuarios_login WHERE email = %s",
        (email,),
    )
    row = cursor.fetchone()
    cursor.close()
    if not row:
        return None
    return {
        "id": row[0],
        "nombre": row[1],
        "email": row[2],
        "password": row[3],
        "rol": row[4].strip().lower() if row[4] else "",
    }


def query_user_by_id(user_id):
    cursor = get_db_cursor()
    cursor.execute(
        "SELECT id, nombre, email, rol FROM usuarios_login WHERE id = %s",
        (user_id,),
    )
    row = cursor.fetchone()
    cursor.close()
    if not row:
        return None
    return {
        "id": row[0],
        "nombre": row[1],
        "email": row[2],
        "rol": row[3].strip().lower() if row[3] else "",
    }


def get_current_user():
    token = get_authorization_token()
    if not token:
        raise ValueError("Token requerido")

    payload = decode_token(token)
    if not payload or not payload.get("id") or not payload.get("rol"):
        raise ValueError("Token inválido")

    user = query_user_by_id(payload.get("id"))
    if not user:
        raise ValueError("Usuario no encontrado")

    if user.get("rol") not in VALID_ROLES:
        raise ValueError("Rol inválido")

    return user


def create_notification(usuario_id, mensaje):
    cursor = get_db_cursor()
    cursor.execute(
        "INSERT INTO notificaciones (usuario_id, mensaje, leido) VALUES (%s, %s, %s)",
        (usuario_id, mensaje, 0),
    )
    mysql.connection.commit()
    cursor.close()


def log_tramite_audit(tramite_id, usuario_id, action_by_id, estado_anterior, estado_nuevo, descripcion=""):
    cursor = get_db_cursor()
    cursor.execute(
        "INSERT INTO tramite_auditoria (tramite_id, usuario_id, cambiado_por_id, estado_anterior, estado_nuevo, descripcion) VALUES (%s, %s, %s, %s, %s, %s)",
        (
            tramite_id,
            usuario_id,
            action_by_id,
            estado_anterior,
            estado_nuevo,
            descripcion,
        ),
    )
    mysql.connection.commit()
    cursor.close()


def ensure_schema():
    cursor = get_db_cursor()
    cursor.execute(
        "CREATE TABLE IF NOT EXISTS notificaciones ("
        "id INT AUTO_INCREMENT PRIMARY KEY,"
        "usuario_id INT NOT NULL,"
        "mensaje TEXT NOT NULL,"
        "leido TINYINT(1) DEFAULT 0,"
        "fecha_envio TIMESTAMP DEFAULT CURRENT_TIMESTAMP,"
        "FOREIGN KEY (usuario_id) REFERENCES usuarios_login(id)"
        ") ENGINE=InnoDB"
    )
    cursor.execute(
        "CREATE TABLE IF NOT EXISTS tramite_auditoria ("
        "id INT AUTO_INCREMENT PRIMARY KEY,"
        "tramite_id INT NOT NULL,"
        "usuario_id INT NOT NULL,"
        "cambiado_por_id INT NOT NULL,"
        "estado_anterior VARCHAR(100),"
        "estado_nuevo VARCHAR(100),"
        "descripcion TEXT,"
        "fecha_cambio TIMESTAMP DEFAULT CURRENT_TIMESTAMP,"
        "FOREIGN KEY (tramite_id) REFERENCES tramites(id),"
        "FOREIGN KEY (usuario_id) REFERENCES usuarios_login(id),"
        "FOREIGN KEY (cambiado_por_id) REFERENCES usuarios_login(id)"
        ") ENGINE=InnoDB"
    )
    cursor.close()

with app.app_context():
    try:
        ensure_schema()
    except Exception as err:
        print(f"[app] No se pudo asegurar el esquema de la base de datos: {err}")


def token_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        try:
            g.user = get_current_user()
        except ValueError as err:
            return auth_error(str(err))
        return f(*args, **kwargs)

    return decorated


def role_required(*allowed_roles):
    def wrapper(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            try:
                g.user = get_current_user()
            except ValueError as err:
                return auth_error(str(err))

            if g.user["rol"] not in allowed_roles:
                return jsonify({"mensaje": "Permisos insuficientes para esta acción"}), 403

            return f(*args, **kwargs)

        return decorated

    return wrapper


def build_tramite_response(row, user_stats):
    usuario_id = int(row[1]) if row[1] is not None else None
    tipo_tramite = row[4] or ""
    tiempo_estimado = int(row[8]) if row[8] is not None else 0
    prioridad_id = int(row[6]) if row[6] is not None else 2
    estado_id = int(row[7]) if row[7] is not None else 1
    historial_usuario = user_stats.get(usuario_id, 0)

    return {
        "id": int(row[0]),
        "usuario_id": usuario_id,
        "usuario_nombre": row[2] or "Desconocido",
        "usuario_email": row[3] or "",
        "tipo_tramite": tipo_tramite,
        "descripcion": row[5] or "",
        "prioridad_id": prioridad_id,
        "prioridad": PRIORITY_MAP.get(prioridad_id, "Media"),
        "estado_id": estado_id,
        "estado": STATUS_MAP.get(estado_id, "Pendiente"),
        "tiempo_estimado": tiempo_estimado,
        "dias_esperados_ml": predict_completion_days(tipo_tramite, tiempo_estimado, historial_usuario),
        "observaciones": row[9] or "",
        "fecha_registro": str(row[10]) if row[10] else "",
        "fecha_actualizacion": str(row[11]) if row[11] else "",
        "riesgo_retraso": risk_score(tipo_tramite, tiempo_estimado, historial_usuario, prioridad_id),
    }


# =========================
# RUTAS PÚBLICAS
# =========================

@app.route("/")
def inicio():
    return jsonify({"mensaje": "API Municipalidad funcionando"})


@app.route("/login", methods=["POST"])
def login():
    datos = request.get_json() or {}
    email = (datos.get("email") or "").strip()
    password = datos.get("password") or ""

    if not email or not password:
        return jsonify({"mensaje": "Email y contraseña son obligatorios"}), 400

    user = query_user_by_email(email)
    if not user:
        return jsonify({"mensaje": "Usuario no encontrado"}), 401

    if not user["password"] or not check_password_hash(user["password"], password):
        return jsonify({"mensaje": "Credenciales inválidas"}), 401

    payload = {
        "id": user["id"],
        "email": user["email"],
        "rol": user["rol"],
        "exp": datetime.datetime.utcnow() + datetime.timedelta(hours=8),
    }

    token = jwt.encode(payload, SECRET_KEY, algorithm="HS256")
    if isinstance(token, bytes):
        token = token.decode("utf-8")

    return jsonify({
        "token": token,
        "usuario": user["nombre"],
        "rol": user["rol"],
        "user_id": user["id"],
    })


# =========================
# RUTAS PROTEGIDAS
# =========================

@app.route("/tramites", methods=["GET"])
@token_required
def obtener_tramites():
    user = g.user
    cursor = get_db_cursor()
    params = []
    filter_clause = ""

    if user["rol"] == "ciudadano":
        filter_clause = "WHERE t.usuario_id = %s"
        params.append(user["id"])

    consulta = f"""
        SELECT
            t.id,
            t.usuario_id,
            u.nombre,
            u.email,
            t.tipo_tramite,
            t.descripcion,
            t.prioridad_id,
            t.estado_id,
            t.tiempo_estimado,
            t.observaciones,
            t.fecha_registro,
            t.fecha_actualizacion
        FROM tramites t
        LEFT JOIN usuarios_login u ON t.usuario_id = u.id
        {filter_clause}
        ORDER BY t.fecha_registro DESC
    """

    cursor.execute(consulta, params)
    rows = cursor.fetchall()

    cursor.execute("SELECT usuario_id, COUNT(*) FROM tramites GROUP BY usuario_id")
    user_stats = {row[0]: row[1] for row in cursor.fetchall()}
    cursor.close()

    tramites = [build_tramite_response(row, user_stats) for row in rows]
    return jsonify(tramites)


@app.route("/crear_tramite", methods=["POST"])
@token_required
def crear_tramite():
    user = g.user
    datos = request.get_json() or {}

    tipo_tramite = (datos.get("tipo_tramite") or "").strip()
    descripcion = (datos.get("descripcion") or "").strip()
    tiempo_estimado = datos.get("tiempo_estimado")
    observaciones = (datos.get("observaciones") or "").strip()

    if not tipo_tramite or tiempo_estimado is None:
        return jsonify({"mensaje": "tipo_tramite y tiempo_estimado son obligatorios"}), 400

    try:
        tiempo_estimado = int(tiempo_estimado)
    except ValueError:
        return jsonify({"mensaje": "tiempo_estimado debe ser un número"}), 400

    cursor = get_db_cursor()
    cursor.execute("SELECT COUNT(*) FROM tramites WHERE usuario_id = %s", (user["id"],))
    historial_usuario = cursor.fetchone()[0] or 0

    prioridad_id = predict_priority(tipo_tramite, tiempo_estimado, historial_usuario)
    prioridad_label = priority_label(prioridad_id)
    riesgo = risk_score(tipo_tramite, tiempo_estimado, historial_usuario, prioridad_id)

    cursor.execute(
        """
        INSERT INTO tramites (
            usuario_id,
            tipo_tramite,
            descripcion,
            prioridad_id,
            estado_id,
            tiempo_estimado,
            observaciones
        ) VALUES (%s, %s, %s, %s, %s, %s, %s)
        """,
        (
            user["id"],
            tipo_tramite,
            descripcion,
            prioridad_id,
            1,
            tiempo_estimado,
            observaciones,
        ),
    )
    mysql.connection.commit()
    tramite_id = cursor.lastrowid
    cursor.close()

    enviar_email(
        user["email"],
        "Trámite registrado en Municipalidad",
        f"Hola {user['nombre']},\n\nSu trámite '{tipo_tramite}' fue registrado correctamente con prioridad {prioridad_label}.\nEstado: Pendiente.\nRiesgo de retraso: {riesgo}%.",
    )

    create_notification(
        user["id"],
        f"Su trámite '{tipo_tramite}' fue registrado correctamente con prioridad {prioridad_label}.",
    )

    return jsonify({
        "mensaje": "Trámite registrado correctamente",
        "tramite_id": tramite_id,
        "prioridad": prioridad_label,
        "riesgo_retraso": riesgo,
    })


@app.route("/actualizar_estado/<int:tramite_id>", methods=["PUT"])
@role_required("admin", "operador")
def actualizar_estado(tramite_id):
    datos = request.get_json() or {}
    nuevo_estado = datos.get("estado_id")
    observaciones = (datos.get("observaciones") or "").strip()

    if nuevo_estado not in STATUS_MAP:
        return jsonify({"mensaje": "estado_id inválido"}), 400

    cursor = get_db_cursor()
    cursor.execute(
        "SELECT t.usuario_id, u.nombre, u.email, t.tipo_tramite, t.estado_id FROM tramites t LEFT JOIN usuarios_login u ON t.usuario_id = u.id WHERE t.id = %s",
        (tramite_id,),
    )
    row = cursor.fetchone()
    if not row:
        cursor.close()
        return jsonify({"mensaje": "Trámite no encontrado"}), 404

    usuario_id = row[0]
    usuario_nombre = row[1] or "Usuario"
    usuario_email = row[2] or ""
    tipo_tramite = row[3] or ""
    actual_estado = int(row[4]) if row[4] is not None else 1

    cursor.execute(
        "UPDATE tramites SET estado_id = %s, observaciones = %s WHERE id = %s",
        (nuevo_estado, observaciones, tramite_id),
    )
    mysql.connection.commit()
    cursor.close()

    log_tramite_audit(
        tramite_id,
        usuario_id,
        g.user["id"],
        STATUS_MAP.get(actual_estado, "Desconocido"),
        STATUS_MAP[nuevo_estado],
        observaciones,
    )

    enviar_email(
        usuario_email,
        "Actualización de estado de trámite",
        f"Hola {usuario_nombre},\n\nEl trámite '{tipo_tramite}' ha cambiado a estado: {STATUS_MAP[nuevo_estado]}.\nObservaciones: {observaciones}",
    )

    create_notification(
        usuario_id,
        f"El trámite '{tipo_tramite}' ha cambiado a estado: {STATUS_MAP[nuevo_estado]}.",
    )

    return jsonify({"mensaje": "Estado actualizado correctamente"})


@app.route("/dashboard_stats", methods=["GET"])
@role_required("admin", "operador", "ciudadano")
def dashboard_stats():
    user = g.user
    cursor = get_db_cursor()

    filtro = ""
    params = []
    if user["rol"] == "ciudadano":
        filtro = "WHERE usuario_id = %s"
        params = [user["id"]]

    cursor.execute(f"SELECT COUNT(*) FROM tramites {filtro}", params)
    total_tramites = cursor.fetchone()[0] or 0

    cursor.execute(f"SELECT estado_id, COUNT(*) FROM tramites {filtro} GROUP BY estado_id", params)
    por_estado = {STATUS_MAP.get(row[0], "Desconocido"): row[1] for row in cursor.fetchall()}

    # KPI de Eficiencia: Tiempo promedio de resolución (de Pendiente a Aprobado/Rechazado)
    cursor.execute("""
        SELECT AVG(TIMESTAMPDIFF(HOUR, t.fecha_registro, a.fecha_cambio))
        FROM tramites t
        JOIN tramite_auditoria a ON t.id = a.tramite_id
        WHERE a.estado_nuevo IN ('Aprobado', 'Rechazado')
    """)
    avg_resolution_time = cursor.fetchone()[0] or 0

    cursor.close()

    return jsonify({
        "total": total_tramites,
        "por_estado": por_estado,
        "eficiencia_horas": round(float(avg_resolution_time), 1)
    })


@app.route("/tramites/<int:tramite_id>/trazabilidad", methods=["GET"])
@token_required
def obtener_trazabilidad(tramite_id):
    user = g.user
    cursor = get_db_cursor()

    # Verificar que el trámite pertenezca al usuario si es ciudadano
    cursor.execute("SELECT usuario_id FROM tramites WHERE id = %s", (tramite_id,))
    row = cursor.fetchone()
    if not row:
        cursor.close()
        return jsonify({"mensaje": "Trámite no encontrado"}), 404

    if user["rol"] == "ciudadano" and row[0] != user["id"]:
        cursor.close()
        return jsonify({"mensaje": "No tiene permiso para ver este trámite"}), 403

    cursor.execute("""
        SELECT a.estado_anterior, a.estado_nuevo, a.descripcion, a.fecha_cambio, u.nombre
        FROM tramite_auditoria a
        LEFT JOIN usuarios_login u ON a.cambiado_por_id = u.id
        WHERE a.tramite_id = %s
        ORDER BY a.fecha_cambio ASC
    """, (tramite_id,))
    
    trazabilidad = []
    for row in cursor.fetchall():
        trazabilidad.append({
            "estado_anterior": row[0],
            "estado_nuevo": row[1],
            "descripcion": row[2],
            "fecha": str(row[3]),
            "usuario": row[4]
        })
    
    cursor.close()
    return jsonify(trazabilidad)


@app.route("/analisis/cuellos-botella", methods=["GET"])
@role_required("admin")
def cuellos_botella():
    cursor = get_db_cursor()
    
    # Tiempo promedio en cada estado por tipo de trámite
    cursor.execute("""
        SELECT 
            t.tipo_tramite,
            a.estado_nuevo,
            AVG(TIMESTAMPDIFF(HOUR, t.fecha_registro, a.fecha_cambio)) as horas_promedio
        FROM tramites t
        JOIN tramite_auditoria a ON t.id = a.tramite_id
        GROUP BY t.tipo_tramite, a.estado_nuevo
    """)
    
    resultados = []
    for row in cursor.fetchall():
        resultados.append({
            "tipo_tramite": row[0],
            "estado": row[1],
            "horas_promedio": round(float(row[2]), 1)
        })
    
    cursor.close()
    return jsonify(resultados)


@app.route("/notificaciones", methods=["GET"])
@token_required
def obtener_notificaciones():
    user = g.user
    cursor = get_db_cursor()
    params = []
    query = "SELECT id, usuario_id, mensaje, leido, fecha_envio FROM notificaciones"

    if user["rol"] == "ciudadano":
        query += " WHERE usuario_id = %s"
        params.append(user["id"])

    query += " ORDER BY fecha_envio DESC LIMIT 20"
    cursor.execute(query, params)
    rows = cursor.fetchall()
    cursor.close()

    notificaciones = [
        {
            "id": int(row[0]),
            "usuario_id": int(row[1]) if row[1] is not None else None,
            "mensaje": row[2] or "",
            "leido": bool(row[3]),
            "fecha_envio": str(row[4]) if row[4] else "",
        }
        for row in rows
    ]

    return jsonify(notificaciones)


@app.route("/notificaciones/marcar_leido/<int:notificacion_id>", methods=["PUT"])
@token_required
def marcar_notificacion_leida(notificacion_id):
    user = g.user
    cursor = get_db_cursor()
    cursor.execute(
        "SELECT usuario_id FROM notificaciones WHERE id = %s",
        (notificacion_id,),
    )
    row = cursor.fetchone()
    if not row:
        cursor.close()
        return jsonify({"mensaje": "Notificación no encontrada"}), 404

    if user["rol"] == "ciudadano" and row[0] != user["id"]:
        cursor.close()
        return jsonify({"mensaje": "Permiso denegado"}), 403

    cursor.execute(
        "UPDATE notificaciones SET leido = 1 WHERE id = %s",
        (notificacion_id,),
    )
    mysql.connection.commit()
    cursor.close()

    return jsonify({"mensaje": "Notificación marcada como leída"})


if __name__ == "__main__":
    app.run(host=API_HOST, port=API_PORT, debug=True)
