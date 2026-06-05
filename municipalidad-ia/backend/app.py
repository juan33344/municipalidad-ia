from functools import wraps
from flask import Flask, jsonify, request, g, send_from_directory
from flask_cors import CORS
from flask_mysqldb import MySQL
from dotenv import load_dotenv
import os
import datetime
import jwt
import MySQLdb
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename
from email_service import enviar_email
from ml_service import predict_priority, priority_label, risk_score, predict_completion_days
from document_service import analyze_document_urgency, validate_document_type

# =========================
# CONFIGURACIÓN
# =========================

import logging

# Configuración de Logging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

load_dotenv()

SECRET_KEY = os.getenv("SECRET_KEY", "municipalidad_secret_key")
API_HOST = os.getenv("API_HOST", "0.0.0.0")
API_PORT = int(os.getenv("API_PORT", 5000))
UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'subidas')
ALLOWED_EXTENSIONS = {'pdf', 'png', 'jpg', 'jpeg', 'doc', 'docx'}

if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
# CORS robusto para manejar preflights con Authorization y archivos
CORS(app, resources={r"/*": {"origins": "*", "allow_headers": ["Content-Type", "Authorization"], "methods": ["GET", "POST", "PUT", "DELETE", "OPTIONS"]}})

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
    except jwt.PyJWTError:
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
        if request.method == "OPTIONS":
            return f(*args, **kwargs)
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
            if request.method == "OPTIONS":
                return f(*args, **kwargs)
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
    
    archivo_url = row[12] if len(row) > 12 else None
    doc_urgency_score = int(row[13]) if len(row) > 13 and row[13] is not None else 0
    doc_validation_json = row[14] if len(row) > 14 else None

    # Semaforización
    fecha_reg = row[10]
    semaforo = "verde"
    if estado_id not in [3, 4] and fecha_reg: # No Aprobado (3) ni Rechazado (4)
        if isinstance(fecha_reg, str):
            try:
                fecha_reg = datetime.datetime.strptime(fecha_reg, "%Y-%m-%d %H:%M:%S")
            except:
                fecha_reg = None
        
        if fecha_reg:
            dias_transcurridos = (datetime.datetime.now() - fecha_reg).days
            if dias_transcurridos > tiempo_estimado:
                semaforo = "rojo"
            elif dias_transcurridos > (tiempo_estimado * 0.7):
                semaforo = "amarillo"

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
        "dias_esperados_ml": predict_completion_days(tipo_tramite, tiempo_estimado, historial_usuario, doc_urgency_score),
        "observaciones": row[9] or "",
        "fecha_registro": str(row[10]) if row[10] else "",
        "fecha_actualizacion": str(row[11]) if row[11] else "",
        "archivo_url": archivo_url,
        "doc_urgency_score": doc_urgency_score,
        "doc_validation_json": doc_validation_json,
        "riesgo_retraso": risk_score(tipo_tramite, tiempo_estimado, historial_usuario, prioridad_id, doc_urgency_score),
        "semaforo": semaforo
    }


# =========================
# RUTAS PÚBLICAS
# =========================

@app.route("/")
def inicio():
    return jsonify({"mensaje": "API Municipalidad funcionando"})


@app.route("/subidas/<filename>")
def serve_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)


@app.route("/predecir_ia", methods=["POST"])
@token_required
def predecir_ia():
    datos = request.get_json() or {}
    tipo = (datos.get("tipo_tramite") or "").strip()
    tiempo = datos.get("tiempo_estimado")
    
    if not tipo or not tiempo:
        return jsonify({"prioridad": "Media", "riesgo": 0})
    
    try:
        tiempo = int(tiempo)
        # Obtenemos historial promedio para el cálculo
        cursor = get_db_cursor()
        cursor.execute("SELECT AVG(total) FROM (SELECT COUNT(*) as total FROM tramites GROUP BY usuario_id) as sub")
        historial_promedio = int(cursor.fetchone()[0] or 0)
        cursor.close()
        
        prioridad_id = predict_priority(tipo, tiempo, historial_promedio)
        prioridad = priority_label(prioridad_id)
        riesgo = risk_score(tipo, tiempo, historial_promedio, prioridad_id)
        
        return jsonify({
            "prioridad": prioridad,
            "prioridad_id": prioridad_id,
            "riesgo": riesgo,
            "recomendacion": "Prioridad automática sugerida por IA basada en carga histórica."
        })
    except:
        return jsonify({"prioridad": "Media", "riesgo": 0})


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


@app.route("/registrar", methods=["POST"])
def registrar():
    datos = request.get_json() or {}
    nombre = (datos.get("nombre") or "").strip()
    email = (datos.get("email") or "").strip()
    password = datos.get("password") or ""

    if not nombre or not email or not password:
        return jsonify({"mensaje": "Nombre, email y contraseña son obligatorios"}), 400

    if query_user_by_email(email):
        return jsonify({"mensaje": "El email ya está registrado"}), 400

    hashed_pw = generate_password_hash(password)
    
    cursor = get_db_cursor()
    cursor.execute(
        "INSERT INTO usuarios_login (nombre, email, password, rol) VALUES (%s, %s, %s, %s)",
        (nombre, email, hashed_pw, "ciudadano"),
    )
    mysql.connection.commit()
    cursor.close()

    return jsonify({"mensaje": "Usuario registrado correctamente"}), 201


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
            t.fecha_actualizacion,
            t.archivo_url,
            t.doc_urgency_score,
            t.doc_validation_json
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


@app.route("/crear_tramite", methods=["POST", "OPTIONS"])
@token_required
def crear_tramite():
    if request.method == "OPTIONS":
        return jsonify({"success": True}), 200
        
    user = g.user
    
    # Manejar multipart/form-data o JSON
    if request.content_type and 'multipart/form-data' in request.content_type:
        datos = request.form
        archivo = request.files.get('archivo')
    else:
        datos = request.get_json() or {}
        archivo = None

    logger.debug(f"Datos recibidos en crear_tramite: {datos}")

    tipo_tramite = (datos.get("tipo_tramite") or "").strip()
    descripcion = (datos.get("descripcion") or "").strip()
    tiempo_estimado = datos.get("tiempo_estimado")
    observaciones = (datos.get("observaciones") or "").strip()
    acepta_privacidad = datos.get("acepta_privacidad") in [True, "true", "1"]

    if not tipo_tramite:
        return jsonify({"mensaje": "El tipo de trámite es obligatorio"}), 400
    
    if tiempo_estimado is None or tiempo_estimado == "":
        return jsonify({"mensaje": "El tiempo estimado es obligatorio"}), 400

    if not acepta_privacidad:
        return jsonify({"mensaje": "Debe aceptar las políticas de privacidad"}), 400

    try:
        tiempo_estimado = int(tiempo_estimado)
    except (ValueError, TypeError):
        return jsonify({"mensaje": "El tiempo estimado debe ser un número válido"}), 400

    # Manejo de Archivo y Análisis de Documento (IDP)
    archivo_url = None
    doc_urgency_score = 0
    doc_validation_json = None
    
    if archivo and archivo.filename != '':
        filename = secure_filename(f"{datetime.datetime.now().timestamp()}_{archivo.filename}")
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        archivo.save(file_path)
        archivo_url = f"/subidas/{filename}"
        
        # Procesamiento Inteligente de Documentos (IDP)
        analysis = analyze_document_urgency(file_path)
        doc_urgency_score = analysis["score"]
        
        is_valid, matches = validate_document_type(file_path, tipo_tramite)
        
        import json
        doc_validation_json = json.dumps({
            "urgency_analysis": analysis,
            "validation": {
                "is_valid": is_valid,
                "matches": matches
            }
        })

    try:
        cursor = get_db_cursor()
        cursor.execute("SELECT COUNT(*) FROM tramites WHERE usuario_id = %s", (user["id"],))
        historial_usuario = cursor.fetchone()[0] or 0

        # IA toma en cuenta la urgencia detectada en el documento
        prioridad_id = predict_priority(tipo_tramite, tiempo_estimado, historial_usuario, doc_urgency_score)
        prioridad_label_str = priority_label(prioridad_id)
        riesgo = risk_score(tipo_tramite, tiempo_estimado, historial_usuario, prioridad_id, doc_urgency_score)

        cursor.execute(
            """
            INSERT INTO tramites (
                usuario_id,
                tipo_tramite,
                descripcion,
                prioridad_id,
                estado_id,
                tiempo_estimado,
                observaciones,
                archivo_url,
                acepta_privacidad,
                doc_urgency_score,
                doc_validation_json
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                user["id"],
                tipo_tramite,
                descripcion,
                prioridad_id,
                1,
                tiempo_estimado,
                observaciones,
                archivo_url,
                1 if acepta_privacidad else 0,
                doc_urgency_score,
                doc_validation_json
            ),
        )
        mysql.connection.commit()
        tramite_id = cursor.lastrowid
        cursor.close()
    except Exception as db_err:
        logger.error(f"Error en base de datos al crear trámite: {db_err}")
        return jsonify({"mensaje": f"Error interno en el servidor: {db_err}"}), 500

    enviar_email(
        user["email"],
        "Trámite registrado en Municipalidad",
        f"Hola {user['nombre']},\n\nSu trámite '{tipo_tramite}' fue registrado correctamente con prioridad {prioridad_label_str}.\nEstado: Pendiente.\nRiesgo de retraso: {riesgo}%.",
    )

    create_notification(
        user["id"],
        f"Su trámite '{tipo_tramite}' fue registrado correctamente con prioridad {prioridad_label_str}.",
    )

    return jsonify({
        "mensaje": "Trámite registrado correctamente",
        "tramite_id": tramite_id,
        "prioridad": prioridad_label_str,
        "riesgo_retraso": riesgo,
    })


@app.route("/exportar_tramites", methods=["GET"])
@role_required("admin", "operador")
def exportar_tramites():
    cursor = get_db_cursor()
    cursor.execute("""
        SELECT 
            t.id, t.tipo_tramite, u.nombre as ciudadano, t.prioridad_id, 
            t.estado_id, t.tiempo_estimado, t.fecha_registro 
        FROM tramites t 
        LEFT JOIN usuarios_login u ON t.usuario_id = u.id
    """)
    rows = cursor.fetchall()
    cursor.close()

    import csv
    from io import StringIO
    from flask import make_response

    si = StringIO()
    cw = csv.writer(si)
    cw.writerow(["ID", "Tipo", "Ciudadano", "Prioridad", "Estado", "Tiempo Est.", "Fecha"])
    for row in rows:
        cw.writerow(list(row))
    
    output = make_response(si.getvalue())
    output.headers["Content-Disposition"] = "attachment; filename=tramites_municipalidad.csv"
    output.headers["Content-type"] = "text/csv"
    return output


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


@app.route("/tramites/auditoria/<int:tramite_id>", methods=["GET"])
@token_required
def obtener_auditoria(tramite_id):
    cursor = get_db_cursor()
    cursor.execute(
        """
        SELECT 
            a.id, 
            a.estado_anterior, 
            a.estado_nuevo, 
            a.descripcion, 
            a.fecha_cambio, 
            u.nombre as cambiado_por
        FROM tramite_auditoria a
        LEFT JOIN usuarios_login u ON a.cambiado_por_id = u.id
        WHERE a.tramite_id = %s
        ORDER BY a.fecha_cambio ASC
        """,
        (tramite_id,),
    )
    rows = cursor.fetchall()
    cursor.close()

    auditoria = [
        {
            "id": row[0],
            "estado_anterior": row[1],
            "estado_nuevo": row[2],
            "descripcion": row[3],
            "fecha_cambio": str(row[4]),
            "cambiado_por": row[5]
        }
        for row in rows
    ]
    return jsonify(auditoria)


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

    counts = {}
    for estado_id in STATUS_MAP:
        if filtro:
            cursor.execute(
                "SELECT COUNT(*) FROM tramites WHERE estado_id = %s AND usuario_id = %s",
                (estado_id, user["id"]),
            )
        else:
            cursor.execute(
                "SELECT COUNT(*) FROM tramites WHERE estado_id = %s",
                (estado_id,),
            )
        counts[estado_id] = cursor.fetchone()[0] or 0

    # Cuellos de botella: Tiempo promedio por tipo de trámite
    cursor.execute(
        """
        SELECT tipo_tramite, AVG(tiempo_estimado) as promedio 
        FROM tramites 
        GROUP BY tipo_tramite 
        ORDER BY promedio DESC
        """
    )
    cuellos_botella = [
        {"tipo": row[0], "promedio": float(round(row[1], 1))} 
        for row in cursor.fetchall()
    ]

    if filtro:
        cursor.execute("SELECT AVG(tiempo_estimado) FROM tramites WHERE usuario_id = %s", (user["id"],))
    else:
        cursor.execute("SELECT AVG(tiempo_estimado) FROM tramites")
    promedio = cursor.fetchone()[0] or 0

    if filtro:
        cursor.execute(
            "SELECT tipo_tramite, COUNT(*) AS total FROM tramites WHERE usuario_id = %s GROUP BY tipo_tramite ORDER BY total DESC LIMIT 1",
            (user["id"],),
        )
    else:
        cursor.execute(
            "SELECT tipo_tramite, COUNT(*) AS total FROM tramites GROUP BY tipo_tramite ORDER BY total DESC LIMIT 1"
        )
    top = cursor.fetchone()
    # Alertas Críticas (Semaforización Roja)
    cursor.execute(
        """
        SELECT 
            t.id, t.tipo_tramite, t.tiempo_estimado, t.fecha_registro, u.nombre 
        FROM tramites t 
        LEFT JOIN usuarios_login u ON t.usuario_id = u.id
        WHERE t.estado_id NOT IN (3, 4)
        """
    )
    all_active = cursor.fetchall()
    alertas_criticas = []
    now = datetime.datetime.now()
    for row in all_active:
        f_reg = row[3]
        t_est = int(row[2])
        if f_reg:
            dias = (now - f_reg).days
            if dias > t_est:
                alertas_criticas.append({
                    "id": row[0],
                    "tipo": row[1],
                    "dias_retraso": dias - t_est,
                    "usuario": row[4]
                })

    cursor.close()

    return jsonify({
        "total_tramites": int(total_tramites),
        "pendientes": int(counts.get(1, 0)),
        "en_proceso": int(counts.get(2, 0)),
        "aprobados": int(counts.get(3, 0)),
        "rechazados": int(counts.get(4, 0)),
        "promedio_tiempo_atencion": float(round(promedio, 1)),
        "tipo_tramite_mas_frecuente": top[0] if top else None,
        "cuellos_botella": cuellos_botella,
        "alertas_criticas": alertas_criticas[:5] # Top 5 más críticos
    })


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


@app.route("/usuarios", methods=["GET"])
@role_required("admin")
def obtener_usuarios():
    cursor = get_db_cursor()
    cursor.execute("SELECT id, nombre, email, rol FROM usuarios_login")
    rows = cursor.fetchall()
    cursor.close()
    
    usuarios = [
        {"id": row[0], "nombre": row[1], "email": row[2], "rol": row[3]}
        for row in rows
    ]
    return jsonify(usuarios)


if __name__ == "__main__":
    app.run(host=API_HOST, port=API_PORT, debug=True)
