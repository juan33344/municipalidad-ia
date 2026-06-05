import { useEffect, useState } from "react";
import axios from "axios";
import "./App.css";

const API_URL = import.meta.env.VITE_API_URL ?? "http://127.0.0.1:5000";
const api = axios.create({ baseURL: API_URL });

function App() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [token, setToken] = useState(localStorage.getItem("token") || "");
  const [user, setUser] = useState(() => {
    const stored = localStorage.getItem("user");
    return stored ? JSON.parse(stored) : null;
  });
  const [tramites, setTramites] = useState([]);
  const [stats, setStats] = useState(null);
  const [notifications, setNotifications] = useState([]);
  const [tipoTramite, setTipoTramite] = useState("");
  const [descripcion, setDescripcion] = useState("");
  const [tiempoEstimado, setTiempoEstimado] = useState(1);
  const [observaciones, setObservaciones] = useState("");
  const [message, setMessage] = useState("");

  const setAuthToken = (tokenValue) => {
    if (tokenValue) {
      api.defaults.headers.common.Authorization = `Bearer ${tokenValue}`;
    } else {
      delete api.defaults.headers.common.Authorization;
    }
  };

  useEffect(() => {
    setAuthToken(token);
  }, [token]);

  useEffect(() => {
    if (token && user) {
      loadDashboard();
      loadTramites();
      loadNotifications();
    }
  }, [token, user]);

  useEffect(() => {
    const interceptor = api.interceptors.response.use(
      (response) => response,
      (error) => {
        if (error.response?.status === 401) {
          logout();
        }
        return Promise.reject(error);
      }
    );

    return () => {
      api.interceptors.response.eject(interceptor);
    };
  }, []);

  const login = async () => {
    try {
      const res = await api.post("/login", {
        email,
        password,
      });
      setToken(res.data.token);
      setUser({ id: res.data.user_id, nombre: res.data.usuario, rol: res.data.rol });
      localStorage.setItem("token", res.data.token);
      localStorage.setItem(
        "user",
        JSON.stringify({ id: res.data.user_id, nombre: res.data.usuario, rol: res.data.rol })
      );
      setMessage("Bienvenido, sesión iniciada correctamente.");
    } catch (error) {
      setMessage(
        error.response?.data?.mensaje ||
          "Error al iniciar sesión. Verifica tus credenciales."
      );
    }
  };

  const logout = () => {
    setToken("");
    setUser(null);
    setTramites([]);
    setStats(null);
    localStorage.removeItem("token");
    localStorage.removeItem("user");
  };

  const loadDashboard = async () => {
    try {
      const res = await api.get("/dashboard_stats");
      setStats(res.data);
    } catch (error) {
      setMessage("No se pudo cargar el dashboard.");
    }
  };

  const [trazabilidad, setTrazabilidad] = useState(null);
  const [activeTramite, setActiveTramite] = useState(null);

  const loadTrazabilidad = async (id) => {
    try {
      const res = await api.get(`/tramites/${id}/trazabilidad`);
      setTrazabilidad(res.data);
      setActiveTramite(id);
    } catch (error) {
      setMessage("No se pudo cargar la trazabilidad.");
    }
  };

  const [cuellosBotella, setCuellosBotella] = useState([]);
  const loadCuellosBotella = async () => {
    try {
      const res = await api.get("/analisis/cuellos-botella");
      setCuellosBotella(res.data);
    } catch (error) {
      setMessage("No se pudieron cargar los cuellos de botella.");
    }
  };

  const loadTramites = async () => {
    try {
      const res = await api.get("/tramites");
      setTramites(res.data);
    } catch (error) {
      setMessage("No se pudieron cargar los trámites.");
    }
  };

  const loadNotifications = async () => {
    try {
      const res = await api.get("/notificaciones");
      setNotifications(res.data);
    } catch (error) {
      setMessage("No se pudieron cargar las notificaciones.");
    }
  };

  const crearTramite = async () => {
    try {
      const res = await api.post("/crear_tramite", {
        tipo_tramite: tipoTramite,
        descripcion,
        tiempo_estimado: tiempoEstimado,
        observaciones,
      });
      setMessage(res.data.mensaje || "Trámite creado correctamente.");
      loadNotifications();
      setTipoTramite("");
      setDescripcion("");
      setTiempoEstimado(1);
      setObservaciones("");
      loadTramites();
      loadDashboard();
    } catch (error) {
      setMessage(
        error.response?.data?.mensaje || "Error creando trámite. Revisa los datos."
      );
    }
  };

  const actualizarEstado = async (id, estadoId) => {
    try {
      await api.put(`/actualizar_estado/${id}`, {
        estado_id: estadoId,
        observaciones: "Actualizado desde el dashboard",
      });
      loadTramites();
      loadDashboard();
      loadNotifications();
      setMessage("Estado actualizado correctamente.");
    } catch (error) {
      setMessage("No se pudo actualizar el estado.");
    }
  };

  if (!token || !user) {
    return (
      <div className="page-shell">
        <div className="login-card">
          <h1>Municipalidad Provincial de Yau</h1>
          <p>Accede al sistema con tu correo y contraseña</p>
          <label>
            Email
            <input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="usuario@yau.gob.pe"
            />
          </label>
          <label>
            Contraseña
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="********"
            />
          </label>
          <button className="button primary" onClick={login}>
            Iniciar sesión
          </button>
          {message && <div className="alert">{message}</div>}
        </div>
      </div>
    );
  }

  return (
    <div className="container">
      <header className="topbar">
        <div>
          <p className="badge">ROL: {user.rol.toUpperCase()}</p>
          <h1>Bienvenido, {user.nombre}</h1>
          <p>Sistema municipal inteligente para la Municipalidad Provincial de Yau.</p>
        </div>
        <button className="button secondary" onClick={logout}>
          Cerrar sesión
        </button>
      </header>

      {stats && (
        <section className="card-grid">
          <div className="card">
            <span>Total trámites</span>
            <strong>{stats.total_tramites}</strong>
          </div>
          <div className="card">
            <span>Pendientes</span>
            <strong>{stats.pendientes}</strong>
          </div>
          <div className="card">
            <span>En proceso</span>
            <strong>{stats.en_proceso}</strong>
          </div>
          <div className="card">
            <span>Aprobados</span>
            <strong>{stats.aprobados}</strong>
          </div>
          <div className="card">
            <span>Rechazados</span>
            <strong>{stats.rechazados}</strong>
          </div>
          <div className="card">
            <span>Promedio atención</span>
            <strong>{stats.promedio_tiempo_atencion} días</strong>
          </div>
          <div className="card">
            <span>Eficiencia Resolución</span>
            <strong>{stats.eficiencia_horas || 0} h</strong>
          </div>
          <div className="card card-wide">
            <span>Trámite más frecuente</span>
            <strong>{stats.tipo_tramite_mas_frecuente || "—"}</strong>
          </div>
        </section>
      )}

      {notifications.length > 0 && (
        <section className="panel notifications-panel">
          <div className="panel-header">
            <h2>Notificaciones</h2>
          </div>
          <ul className="notifications-list">
            {notifications.map((n) => (
              <li key={n.id} className={n.leido ? "read" : "unread"}>
                <strong>{n.leido ? "Leída" : "Nueva"}</strong>
                <p>{n.mensaje}</p>
                <small>{n.fecha_envio}</small>
              </li>
            ))}
          </ul>
        </section>
      )}

      {(user.rol === "ciudadano" || user.rol === "admin") && (
        <section className="panel">
          <div className="panel-header">
            <h2>Crear nuevo trámite</h2>
          </div>
          <div className="form-grid">
            <label>
              Tipo de trámite
              <input
                value={tipoTramite}
                onChange={(e) => setTipoTramite(e.target.value)}
                placeholder="Ej. Licencia de Funcionamiento"
              />
            </label>
            <label>
              Descripción
              <input
                value={descripcion}
                onChange={(e) => setDescripcion(e.target.value)}
                placeholder="Descripción del trámite"
              />
            </label>
            <label>
              Tiempo estimado (días)
              <input
                type="number"
                min="1"
                value={tiempoEstimado}
                onChange={(e) => setTiempoEstimado(Number(e.target.value))}
              />
            </label>
            <label>
              Observaciones
              <input
                value={observaciones}
                onChange={(e) => setObservaciones(e.target.value)}
                placeholder="Opcional"
              />
            </label>
          </div>
          <button className="button primary" onClick={crearTramite}>
            Guardar trámite
          </button>
        </section>
      )}

      <section className="panel">
        <div className="panel-header">
          <h2>Trámites</h2>
          <button className="button ghost" onClick={loadTramites}>
            Actualizar lista
          </button>
        </div>

        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>ID</th>
                <th>Usuario</th>
                <th>Trámite</th>
                <th>Prioridad</th>
                <th>Estado</th>
                <th>Tiempo</th>
                <th>Riesgo</th>
                <th>Acciones</th>
              </tr>
            </thead>
            <tbody>
              {tramites.map((t) => (
                <tr key={t.id}>
                  <td>{t.id}</td>
                  <td>{t.usuario_nombre}</td>
                  <td>{t.tipo_tramite}</td>
                  <td>{t.prioridad}</td>
                  <td>{t.estado}</td>
                  <td>
                    {t.tiempo_estimado}d
                    <br/>
                    <small style={{color: "var(--primary)"}}>Predic: {t.dias_esperados_ml}d</small>
                  </td>
                  <td>{t.riesgo_retraso}%</td>
                  <td className="table-actions">
                    <button
                      className="button ghost"
                      onClick={() => loadTrazabilidad(t.id)}
                    >
                      Ver Trazabilidad
                    </button>
                    {(user.rol === "admin" || user.rol === "operador") && (
                      <>
                        <button
                          className="button orange"
                          onClick={() => actualizarEstado(t.id, 2)}
                        >
                          En proceso
                        </button>
                        <button
                          className="button green"
                          onClick={() => actualizarEstado(t.id, 3)}
                        >
                          Aprobado
                        </button>
                        <button
                          className="button red"
                          onClick={() => actualizarEstado(t.id, 4)}
                        >
                          Rechazado
                        </button>
                      </>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {trazabilidad && (
        <section className="panel">
          <div className="panel-header">
            <h2>Trazabilidad del Trámite #{activeTramite} (Transparencia)</h2>
            <button className="button ghost" onClick={() => setTrazabilidad(null)}>Cerrar</button>
          </div>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Fecha</th>
                  <th>Estado Anterior</th>
                  <th>Estado Nuevo</th>
                  <th>Operador</th>
                  <th>Descripción</th>
                </tr>
              </thead>
              <tbody>
                {trazabilidad.map((h, i) => (
                  <tr key={i}>
                    <td>{h.fecha}</td>
                    <td>{h.estado_anterior}</td>
                    <td>{h.estado_nuevo}</td>
                    <td>{h.usuario}</td>
                    <td>{h.descripcion}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {user.rol === "admin" && (
        <section className="panel">
          <div className="panel-header">
            <h2>Análisis de Cuellos de Botella (Inteligencia de Datos)</h2>
            <button className="button secondary" onClick={loadCuellosBotella}>Cargar Análisis</button>
          </div>
          {cuellosBotella.length > 0 && (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Tipo de Trámite</th>
                    <th>Estado de Atascamiento</th>
                    <th>Tiempo Promedio (Horas)</th>
                  </tr>
                </thead>
                <tbody>
                  {cuellosBotella.map((c, i) => (
                    <tr key={i}>
                      <td>{c.tipo_tramite}</td>
                      <td>{c.estado}</td>
                      <td>{c.horas_promedio} h</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      )}

      {message && <div className="alert">{message}</div>}
    </div>
  );
}

export default App;
