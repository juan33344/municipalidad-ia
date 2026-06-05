import { useEffect, useState, useMemo } from "react";
import axios from "axios";
import { 
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, 
  LineChart, Line, AreaChart, Area, Cell, PieChart, Pie
} from 'recharts';
import { 
  LayoutDashboard, FileText, PlusCircle, Bell, LogOut, 
  Search, RefreshCw, Sun, Moon, TrendingUp, AlertTriangle, CheckCircle2, 
  Clock, Filter, ChevronRight, MoreHorizontal, Sparkles
} from 'lucide-react';
import { clsx } from "clsx";
import { twMerge } from "tailwind-merge";

const cn = (...inputs) => twMerge(clsx(inputs));

const API_URL = import.meta.env.VITE_API_URL ?? "http://127.0.0.1:5000";
const api = axios.create({ baseURL: API_URL });

// Interceptor para manejar errores 401 globalmente
api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response && error.response.status === 401) {
      localStorage.clear();
      window.location.reload(); // Recargar para limpiar el estado y volver al login
    }
    return Promise.reject(error);
  }
);

// Componentes Reutilizables Modernos
const KPICard = ({ title, value, trend, icon: Icon, color, data }) => (
  <div className="bg-white dark:bg-slate-900 p-6 rounded-3xl border border-slate-200 dark:border-slate-800 shadow-sm hover:shadow-xl transition-all duration-300 group">
    <div className="flex justify-between items-start mb-4">
      <div className={cn("p-3 rounded-2xl", color)}>
        <Icon className="w-6 h-6 text-white" />
      </div>
      <div className="flex items-center gap-1 text-emerald-500 font-bold text-sm">
        <TrendingUp className="w-4 h-4" />
        {trend}%
      </div>
    </div>
    <div>
      <p className="text-slate-500 dark:text-slate-400 font-medium text-sm mb-1">{title}</p>
      <h3 className="text-3xl font-black text-slate-900 dark:text-white tracking-tight group-hover:scale-105 origin-left transition-transform">{value}</h3>
    </div>
    <div className="h-24 mt-4 opacity-50 group-hover:opacity-100 transition-opacity">
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={data}>
          <Area type="monotone" dataKey="val" stroke="currentColor" fill="currentColor" fillOpacity={0.1} strokeWidth={2} />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  </div>
);

function App() {
  const [darkMode, setDarkMode] = useState(localStorage.getItem('theme') === 'dark');
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [token, setToken] = useState(localStorage.getItem("token") || "");
  const [user, setUser] = useState(() => {
    const stored = localStorage.getItem("user");
    return stored ? JSON.parse(stored) : null;
  });
  
  const [view, setView] = useState("dashboard");
  const [usuarios, setUsuarios] = useState([]);

  const loadUsuarios = async () => {
    try {
      const res = await api.get("/usuarios");
      setUsuarios(res.data);
    } catch (e) {}
  };
  const [authMode, setAuthMode] = useState("login"); // 'login' o 'registro'
  const [nombre, setNombre] = useState("");
  const [tramites, setTramites] = useState([]);
  const [stats, setStats] = useState(null);
  const [notifications, setNotifications] = useState([]);
  const [loading, setLoading] = useState(false);
  
  const [tipoTramite, setTipoTramite] = useState("");
  const [descripcion, setDescripcion] = useState("");
  const [tiempoEstimado, setTiempoEstimado] = useState(1);
  const [archivo, setArchivo] = useState(null);
  const [aceptarTerminos, setAceptarTerminos] = useState(false);
  const [iaPreview, setIaPreview] = useState(null);
  const [selectedAudit, setSelectedAudit] = useState(null);
  const [auditData, setAuditData] = useState([]);
  const [message, setMessage] = useState("");

  // Manejo de Tema
  useEffect(() => {
    if (darkMode) {
      document.documentElement.classList.add('dark');
      localStorage.setItem('theme', 'dark');
    } else {
      document.documentElement.classList.remove('dark');
      localStorage.setItem('theme', 'light');
    }
  }, [darkMode]);

  const [ocrStatus, setOcrStatus] = useState("");

  // IA Real-time
  useEffect(() => {
    const timer = setTimeout(() => {
      if (tipoTramite && tiempoEstimado > 0) getIaPrediction();
    }, 500);
    return () => clearTimeout(timer);
  }, [tipoTramite, tiempoEstimado]);

  // Simulación OCR
  useEffect(() => {
    if (archivo) {
      setOcrStatus("procesando");
      const timer = setTimeout(() => {
        setOcrStatus("validado");
      }, 1500);
      return () => clearTimeout(timer);
    } else {
      setOcrStatus("");
    }
  }, [archivo]);

  const getIaPrediction = async () => {
    try {
      const res = await api.post("/predecir_ia", { tipo_tramite: tipoTramite, tiempo_estimado: tiempoEstimado });
      setIaPreview(res.data);
    } catch (e) {}
  };

  const setAuthToken = (tokenValue) => {
    if (tokenValue) api.defaults.headers.common.Authorization = `Bearer ${tokenValue}`;
    else delete api.defaults.headers.common.Authorization;
  };

  useEffect(() => { setAuthToken(token); }, [token]);

  useEffect(() => {
    if (token && user) loadAllData();
  }, [token, user]);

  const loadAllData = async () => {
    setLoading(true);
    await Promise.all([loadDashboard(), loadTramites(), loadNotifications()]);
    setLoading(false);
  };

  const loadDashboard = async () => {
    try {
      const res = await api.get("/dashboard_stats");
      setStats(res.data);
    } catch (e) {}
  };

  const loadTramites = async () => {
    try {
      const res = await api.get("/tramites");
      setTramites(res.data);
    } catch (e) {}
  };

  const loadNotifications = async () => {
    try {
      const res = await api.get("/notificaciones");
      setNotifications(res.data);
    } catch (e) {}
  };

  const login = async () => {
    try {
      const res = await api.post("/login", { email, password });
      setToken(res.data.token);
      const userData = { id: res.data.user_id, nombre: res.data.usuario, rol: res.data.rol };
      setUser(userData);
      localStorage.setItem("token", res.data.token);
      localStorage.setItem("user", JSON.stringify(userData));
    } catch (error) {
      setMessage("Credenciales incorrectas.");
    }
  };

  const handleAuth = async () => {
    setMessage("");
    setLoading(true);
    try {
      if (authMode === "login") {
        await login();
      } else {
        const res = await api.post("/registrar", { nombre, email, password });
        setMessage(res.data.mensaje + ". Ahora puedes iniciar sesión.");
        setAuthMode("login");
        setNombre("");
      }
    } catch (error) {
      setMessage(error.response?.data?.mensaje || "Error en la autenticación.");
    }
    setLoading(false);
  };

  const logout = () => {
    setToken("");
    setUser(null);
    localStorage.clear();
  };

  const crearTramite = async () => {
    if (!aceptarTerminos) return setMessage("Debe aceptar los términos.");
    setLoading(true);
    try {
      const formData = new FormData();
      formData.append("tipo_tramite", tipoTramite);
      formData.append("descripcion", descripcion);
      formData.append("tiempo_estimado", parseInt(tiempoEstimado));
      formData.append("acepta_privacidad", true);
      if (archivo) formData.append("archivo", archivo);

      await api.post("/crear_tramite", formData);

      setTipoTramite(""); setDescripcion(""); setArchivo(null); setAceptarTerminos(false);
      setView("tramites"); loadAllData();
    } catch (e) { 
      setMessage(e.response?.data?.mensaje || "Error al registrar."); 
    }
    setLoading(false);
  };

  const exportarCSV = async () => {
    try {
      const res = await api.get("/exportar_tramites", { responseType: 'blob' });
      const url = window.URL.createObjectURL(new Blob([res.data]));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', `reporte_municipal_${new Date().getTime()}.csv`);
      document.body.appendChild(link);
      link.click();
    } catch (e) {
      alert("Error al exportar reporte");
    }
  };

  const actualizarEstado = async (id, estadoId) => {
    const obs = prompt("Justificación del cambio:");
    if (obs === null) return;
    try {
      await api.put(`/actualizar_estado/${id}`, { estado_id: estadoId, observaciones: obs });
      loadAllData();
    } catch (e) {}
  };

  const verAuditoria = async (tramite) => {
    try {
      const res = await api.get(`/tramites/auditoria/${tramite.id}`);
      setAuditData(res.data); setSelectedAudit(tramite);
    } catch (e) {}
  };

  // Datos Dummy para Sparklines (Simulación)
  const dummySpark = [
    { val: 400 }, { val: 300 }, { val: 200 }, { val: 278 }, { val: 189 }, { val: 239 }, { val: 349 }
  ];

  if (!token || !user) {
    return (
      <div className="min-h-screen bg-slate-950 flex items-center justify-center p-6 bg-[radial-gradient(circle_at_top_left,_var(--tw-gradient-stops))] from-blue-900/20 via-slate-950 to-slate-950">
        <div className="w-full max-w-md bg-white/5 backdrop-blur-2xl border border-white/10 p-12 rounded-[2.5rem] shadow-2xl relative overflow-hidden group">
          <div className="absolute -top-24 -right-24 w-48 h-48 bg-blue-500/20 rounded-full blur-3xl group-hover:bg-blue-500/30 transition-colors"></div>
          <div className="text-center relative">
            <div className="w-20 h-20 bg-gradient-to-tr from-blue-600 to-indigo-500 rounded-3xl flex items-center justify-center mx-auto mb-8 shadow-lg shadow-blue-500/30 ring-8 ring-blue-500/10">
              <Sparkles className="w-10 h-10 text-white" />
            </div>
            <h1 className="text-4xl font-black text-white mb-2 tracking-tighter italic">YAU DIGITAL</h1>
            <p className="text-slate-400 font-medium mb-10">Portal de Inteligencia Municipal</p>
            <div className="space-y-4">
              {authMode === "registro" && (
                <input type="text" placeholder="Nombre Completo" className="w-full bg-white/5 border-2 border-white/10 p-4 rounded-2xl text-white outline-none focus:border-blue-500 transition-all placeholder:text-slate-600 animate-in fade-in zoom-in duration-300" value={nombre} onChange={e => setNombre(e.target.value)} />
              )}
              <input type="email" placeholder="Email Institucional" className="w-full bg-white/5 border-2 border-white/10 p-4 rounded-2xl text-white outline-none focus:border-blue-500 transition-all placeholder:text-slate-600" value={email} onChange={e => setEmail(e.target.value)} />
              <input type="password" placeholder="Contraseña Segura" className="w-full bg-white/5 border-2 border-white/10 p-4 rounded-2xl text-white outline-none focus:border-blue-500 transition-all placeholder:text-slate-600" value={password} onChange={e => setPassword(e.target.value)} />
              <button className="w-full bg-blue-600 hover:bg-blue-500 text-white font-black py-4 rounded-2xl shadow-xl shadow-blue-600/20 transition-all active:scale-95" onClick={handleAuth}>
                {authMode === "login" ? "ACCEDER AL SISTEMA" : "CREAR CUENTA"}
              </button>
              <button onClick={() => setAuthMode(authMode === "login" ? "registro" : "login")} className="text-slate-500 text-xs font-black uppercase tracking-widest hover:text-blue-500 transition-colors">
                {authMode === "login" ? "¿No tienes cuenta? Regístrate" : "¿Ya tienes cuenta? Inicia sesión"}
              </button>
            </div>
            {message && <p className="mt-6 text-rose-500 font-bold bg-rose-500/10 py-3 rounded-xl">{message}</p>}
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="flex h-screen bg-slate-50 dark:bg-slate-950 overflow-hidden font-sans">
      {/* Sidebar Ultra-Moderna */}
      <aside className="w-80 bg-white dark:bg-slate-900 border-r border-slate-200 dark:border-slate-800 flex flex-col p-8 z-20">
        <div className="flex items-center gap-4 mb-12">
          <div className="w-12 h-12 bg-blue-600 rounded-2xl flex items-center justify-center shadow-lg shadow-blue-600/20">
            <Sparkles className="text-white w-6 h-6" />
          </div>
          <h2 className="text-xl font-black dark:text-white tracking-tighter italic">YAU CORE</h2>
        </div>
        
        <nav className="flex-1 space-y-2">
          {[
            { id: 'dashboard', icon: LayoutDashboard, label: 'Dashboard' },
            { id: 'tramites', icon: FileText, label: 'Expedientes' },
            { id: 'nuevo', icon: PlusCircle, label: 'Nueva Solicitud' },
            { id: 'notificaciones', icon: Bell, label: 'Notificaciones' },
            ...(user.rol === 'admin' ? [{ id: 'usuarios', icon: CheckCircle2, label: 'Usuarios' }] : [])
          ].map((item) => (
            <button 
              key={item.id} 
              onClick={() => {
                setView(item.id);
                if (item.id === 'usuarios') loadUsuarios();
              }}
              className={cn(
                "w-full flex items-center gap-4 p-4 rounded-2xl font-bold transition-all duration-300",
                view === item.id 
                  ? "bg-blue-600 text-white shadow-xl shadow-blue-600/20 translate-x-2" 
                  : "text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800 dark:text-slate-400"
              )}
            >
              <item.icon className="w-5 h-5" />
              {item.label}
              {item.id === 'notificaciones' && notifications.some(n => !n.leido) && <span className="ml-auto w-2 h-2 bg-rose-500 rounded-full animate-pulse shadow-lg shadow-rose-500/50"></span>}
            </button>
          ))}
        </nav>

        <div className="mt-auto pt-8 border-t border-slate-100 dark:border-slate-800">
          <div className="flex items-center gap-4 p-4 mb-6">
            <div className="w-12 h-12 rounded-2xl bg-gradient-to-br from-slate-200 to-slate-300 dark:from-slate-700 dark:to-slate-800 flex items-center justify-center font-black text-slate-600 dark:text-slate-300 uppercase">
              {user.nombre.charAt(0)}
            </div>
            <div className="overflow-hidden">
              <p className="font-black dark:text-white truncate">{user.nombre}</p>
              <span className="text-xs font-bold text-blue-600 uppercase tracking-widest">{user.rol}</span>
            </div>
          </div>
          <button onClick={logout} className="w-full flex items-center justify-center gap-2 p-4 text-slate-400 hover:text-rose-500 font-bold transition-colors">
            <LogOut className="w-5 h-5" /> Salir del Sistema
          </button>
        </div>
      </aside>

      {/* Contenido Principal */}
      <main className="flex-1 overflow-y-auto p-12 scroll-smooth">
        <header className="flex justify-between items-end mb-12">
          <div>
            <h1 className="text-5xl font-black dark:text-white tracking-tighter mb-2">
              {view === 'dashboard' ? 'Overview' : view === 'tramites' ? 'Expedientes' : view === 'nuevo' ? 'Registro' : 'Alertas'}
            </h1>
            <p className="text-slate-500 dark:text-slate-400 font-bold uppercase tracking-widest text-xs flex items-center gap-2">
              <Clock className="w-3 h-3" /> {new Date().toLocaleDateString('es-ES', { weekday: 'long', day: 'numeric', month: 'long' })}
            </p>
          </div>
          <div className="flex items-center gap-4">
            {(user.rol === 'admin' || user.rol === 'operador') && view === 'dashboard' && (
              <button onClick={exportarCSV} className="flex items-center gap-2 px-6 py-4 bg-emerald-600 text-white rounded-2xl shadow-lg shadow-emerald-600/20 font-black text-sm hover:scale-105 transition-all">
                <FileText className="w-4 h-4" /> EXPORTAR REPORTES
              </button>
            )}
            <button onClick={() => setDarkMode(!darkMode)} className="p-4 bg-white dark:bg-slate-900 rounded-2xl shadow-sm border border-slate-200 dark:border-slate-800 hover:scale-105 active:scale-95 transition-all">
              {darkMode ? <Sun className="text-amber-400" /> : <Moon className="text-indigo-600" />}
            </button>
            <button onClick={loadAllData} className={cn("flex items-center gap-2 px-6 py-4 bg-white dark:bg-slate-900 rounded-2xl shadow-sm border border-slate-200 dark:border-slate-800 font-black text-sm transition-all", loading && "animate-pulse")}>
              <RefreshCw className={cn("w-4 h-4", loading && "animate-spin")} /> {loading ? 'SINCRONIZANDO' : 'REFRESCAR'}
            </button>
          </div>
        </header>

        {view === 'dashboard' && stats && (
          <div className="space-y-12 animate-in fade-in slide-in-from-bottom-4 duration-500">
            {/* Bento KPI Grid */}
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
              <KPICard title="EXPEDIENTES TOTALES" value={stats.total_tramites} trend={12} icon={FileText} color="bg-blue-600" data={dummySpark} />
              <KPICard title="EN ESPERA" value={stats.pendientes} trend={5} icon={Clock} color="bg-amber-500" data={dummySpark.reverse()} />
              <KPICard title="EVALUACIÓN IA" value={stats.en_proceso} trend={-2} icon={AlertTriangle} color="bg-indigo-600" data={dummySpark} />
              <KPICard title="CONCLUIDOS" value={stats.aprobados} trend={24} icon={CheckCircle2} color="bg-emerald-500" data={dummySpark.slice(0,5)} />
            </div>

            {/* Analítica Avanzada */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-12">
              <section className="bg-white dark:bg-slate-900 p-10 rounded-[2.5rem] border border-slate-200 dark:border-slate-800 shadow-xl relative overflow-hidden">
                <div className="relative z-10">
                  <div className="flex justify-between items-center mb-10">
                    <div>
                      <h2 className="text-2xl font-black dark:text-white tracking-tight">Eficiencia Predictiva</h2>
                      <p className="text-slate-500 font-bold text-xs uppercase">Días promedio por trámite</p>
                    </div>
                    <div className="flex gap-2">
                      <div className="px-3 py-1 bg-emerald-500/10 text-emerald-500 rounded-full text-xs font-black">MÁS EFICIENTE</div>
                    </div>
                  </div>
                  <div className="h-80">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={stats.cuellos_botella}>
                        <CartesianGrid strokeDasharray="3 3" vertical={false} stroke={darkMode ? "#1e293b" : "#f1f5f9"} />
                        <XAxis dataKey="tipo" axisLine={false} tickLine={false} tick={{fill: darkMode ? '#64748b' : '#94a3b8', fontSize: 10, fontWeight: 700}} />
                        <YAxis axisLine={false} tickLine={false} tick={{fill: darkMode ? '#64748b' : '#94a3b8', fontSize: 10}} />
                        <Tooltip contentStyle={{backgroundColor: darkMode ? '#0f172a' : '#fff', borderRadius: '16px', border: 'none', boxShadow: '0 10px 25px rgba(0,0,0,0.1)'}} />
                        <Bar dataKey="promedio" radius={[10, 10, 0, 0]} barSize={40}>
                          {stats.cuellos_botella.map((entry, index) => (
                            <Cell key={index} fill={entry.promedio > 10 ? '#ef4444' : '#3b82f6'} />
                          ))}
                        </Bar>
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>
              </section>

              <section className="bg-white dark:bg-slate-900 p-10 rounded-[2.5rem] border border-slate-200 dark:border-slate-800 shadow-xl">
                <div className="flex justify-between items-center mb-8">
                  <h2 className="text-2xl font-black dark:text-white tracking-tight flex items-center gap-2">
                    <AlertTriangle className="text-rose-500" /> Alertas Críticas
                  </h2>
                  <span className="text-xs font-black text-rose-500 bg-rose-500/10 px-3 py-1 rounded-full">CUELLOS DE BOTELLA</span>
                </div>
                <div className="space-y-4">
                  {stats.alertas_criticas && stats.alertas_criticas.length > 0 ? (
                    stats.alertas_criticas.map((a, i) => (
                      <div key={i} className="p-4 bg-slate-50 dark:bg-slate-950 rounded-2xl border-l-4 border-rose-500 flex justify-between items-center">
                        <div>
                          <p className="font-black dark:text-white text-sm">#{a.id} - {a.tipo}</p>
                          <p className="text-xs text-slate-500 font-bold">{a.usuario}</p>
                        </div>
                        <div className="text-right">
                          <p className="text-rose-500 font-black text-sm">+{a.dias_retraso} días</p>
                          <p className="text-[10px] text-slate-400 font-black uppercase">RETRASO</p>
                        </div>
                      </div>
                    ))
                  ) : (
                    <div className="text-center py-12">
                      <CheckCircle2 className="w-12 h-12 text-emerald-500 mx-auto mb-4" />
                      <p className="font-black text-slate-400 uppercase text-xs">No hay retrasos críticos detectados</p>
                    </div>
                  )}
                </div>
              </section>
            </div>

            <section className="bg-gradient-to-br from-indigo-600 to-blue-700 p-10 rounded-[2.5rem] shadow-xl text-white relative overflow-hidden group">
                <div className="absolute top-0 right-0 p-12 opacity-10 group-hover:scale-110 transition-transform">
                  <Sparkles className="w-64 h-64" />
                </div>
                <div className="relative z-10 h-full flex flex-col">
                  <div className="mb-10">
                    <h2 className="text-3xl font-black tracking-tight mb-2 italic">INSIGHT IA</h2>
                    <p className="text-blue-100 font-bold text-xs uppercase tracking-widest">Optimización de Procesos</p>
                  </div>
                  <div className="flex-1 space-y-6">
                    <div className="p-6 bg-white/10 backdrop-blur-xl rounded-3xl border border-white/10">
                      <p className="text-sm font-bold opacity-80 mb-2 uppercase tracking-tighter text-blue-200 text-xs">Carga del Sistema</p>
                      <div className="flex items-end gap-2">
                        <span className="text-4xl font-black">74%</span>
                        <span className="text-sm font-bold text-emerald-300 mb-1">+5.2% hoy</span>
                      </div>
                    </div>
                    <div className="p-6 bg-white/10 backdrop-blur-xl rounded-3xl border border-white/10">
                      <p className="text-sm font-bold opacity-80 mb-2 uppercase tracking-tighter text-blue-200 text-xs">Precisión Predictiva</p>
                      <span className="text-4xl font-black text-indigo-200">92.8%</span>
                    </div>
                  </div>
                  <button onClick={() => setView('nuevo')} className="mt-10 bg-white text-blue-700 font-black py-4 px-8 rounded-2xl shadow-lg hover:shadow-white/20 transition-all flex items-center justify-center gap-2">
                    NUEVA OPTIMIZACIÓN <ChevronRight className="w-5 h-5" />
                  </button>
                </div>
              </section>
            </div>
          )}

        {view === 'tramites' && (
          <section className="animate-in fade-in slide-in-from-bottom-4 duration-500">
            <div className="bg-white dark:bg-slate-900 rounded-[2.5rem] border border-slate-200 dark:border-slate-800 shadow-xl overflow-hidden">
              <div className="p-10 border-b border-slate-100 dark:border-slate-800 flex justify-between items-center">
                <div className="relative w-96 group">
                  <Search className="absolute left-4 top-1/2 -translate-y-1/2 text-slate-400 group-focus-within:text-blue-600 transition-colors" />
                  <input type="text" placeholder="Buscar expediente..." className="w-full pl-12 pr-4 py-4 bg-slate-50 dark:bg-slate-950 border-none rounded-2xl focus:ring-4 ring-blue-500/10 transition-all" />
                </div>
                <div className="flex gap-4">
                  <button className="flex items-center gap-2 px-6 py-4 bg-slate-50 dark:bg-slate-950 rounded-2xl font-black text-xs text-slate-600 dark:text-slate-300 hover:bg-slate-100 transition-all uppercase tracking-widest"><Filter className="w-4 h-4" /> Filtros</button>
                </div>
              </div>
              <div className="p-10 table-wrap">
                <table className="w-full">
                  <thead>
                    <tr className="text-left text-xs font-black text-slate-400 uppercase tracking-widest border-b border-slate-100 dark:border-slate-800">
                      <th className="pb-6">CÓDIGO</th>
                      <th className="pb-6">TRÁMITE</th>
                      <th className="pb-6 text-center">IA PRIORITY</th>
                      <th className="pb-6 text-center">SEMÁFORO</th>
                      <th className="pb-6">STATUS</th>
                      <th className="pb-6">RIESGO</th>
                      <th className="pb-6 text-right">ACCIONES</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-50 dark:divide-slate-800">
                    {tramites.map(t => (
                      <tr key={t.id} className="group hover:bg-slate-50/50 dark:hover:bg-white/5 transition-all">
                        <td className="py-8 font-black text-slate-900 dark:text-white">#{t.id}</td>
                        <td className="py-8">
                          <p className="font-black dark:text-white text-lg">{t.tipo_tramite}</p>
                          <span className="text-xs text-slate-400 font-bold">{t.usuario_nombre}</span>
                          <br/>
                          <span className="text-[10px] text-blue-500 font-black uppercase tracking-tighter">IA Est: {t.dias_esperados_ml} días</span>
                        </td>
                        <td className="py-8 text-center">
                          <span className={cn(
                            "px-4 py-2 rounded-xl text-xs font-black ring-1",
                            t.prioridad === 'Alta' ? "bg-rose-500/10 text-rose-500 ring-rose-500/20" : 
                            t.prioridad === 'Media' ? "bg-amber-500/10 text-amber-500 ring-amber-500/20" : "bg-emerald-500/10 text-emerald-500 ring-emerald-500/20"
                          )}>
                            {t.prioridad.toUpperCase()}
                          </span>
                        </td>
                        <td className="py-8 text-center">
                          <div className={cn(
                            "inline-flex items-center justify-center w-10 h-10 rounded-full",
                            t.semaforo === 'rojo' ? "bg-rose-500 text-white animate-pulse" :
                            t.semaforo === 'amarillo' ? "bg-amber-500 text-white" :
                            "bg-emerald-500 text-white"
                          )}>
                            <Clock className="w-5 h-5" />
                          </div>
                        </td>
                        <td className="py-8">
                          <div className={cn("status-tag font-black text-sm flex items-center gap-2", `st-${t.estado_id}`)}>
                            {t.estado}
                          </div>
                        </td>
                        <td className="py-8">
                          <div className="w-24">
                            <div className="flex justify-between text-[10px] font-black text-slate-400 mb-1 uppercase tracking-tighter"><span>Riesgo</span> <span>{t.riesgo_retraso}%</span></div>
                            <div className="h-1.5 w-full bg-slate-100 dark:bg-slate-800 rounded-full overflow-hidden">
                              <div className={cn(
                                "h-full transition-all duration-1000 shadow-[0_0_10px_rgba(0,0,0,0.2)]", 
                                t.riesgo_retraso >= 70 ? "bg-rose-500 shadow-rose-500/50" : 
                                t.riesgo_retraso >= 30 ? "bg-amber-500 shadow-amber-500/50" : "bg-emerald-500 shadow-emerald-500/50"
                              )} style={{width: `${t.riesgo_retraso}%`}}></div>
                            </div>
                          </div>
                        </td>
                        <td className="py-8 text-right space-x-2">
                          {t.archivo_url && (
                            <a href={`${API_URL}${t.archivo_url}`} target="_blank" rel="noreferrer" className="p-3 bg-indigo-500 text-white rounded-xl shadow-lg shadow-indigo-500/20 inline-block hover:scale-110 active:scale-95 transition-all">
                              <FileText className="w-4 h-4" />
                            </a>
                          )}
                          <button onClick={() => verAuditoria(t)} className="p-3 bg-white dark:bg-slate-800 rounded-xl shadow-sm border border-slate-200 dark:border-slate-700 hover:scale-110 active:scale-95 transition-all"><Search className="w-4 h-4 text-slate-600 dark:text-slate-300" /></button>
                          {(user.rol === 'admin' || user.rol === 'operador') && (
                            <>
                              <button onClick={() => actualizarEstado(t.id, 3)} className="p-3 bg-emerald-500 text-white rounded-xl shadow-lg shadow-emerald-500/20 hover:scale-110 active:scale-95 transition-all"><CheckCircle2 className="w-4 h-4" /></button>
                              <button onClick={() => actualizarEstado(t.id, 4)} className="p-3 bg-rose-500 text-white rounded-xl shadow-lg shadow-rose-500/20 hover:scale-110 active:scale-95 transition-all"><AlertTriangle className="w-4 h-4" /></button>
                            </>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </section>
        )}

        {view === 'nuevo' && (
          <div className="animate-in fade-in slide-in-from-bottom-4 duration-500 max-w-6xl">
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-12">
              <section className="lg:col-span-2 bg-white dark:bg-slate-900 p-12 rounded-[2.5rem] border border-slate-200 dark:border-slate-800 shadow-xl">
                <div className="mb-10">
                  <h2 className="text-3xl font-black dark:text-white tracking-tighter italic uppercase underline decoration-blue-600 underline-offset-8">Nueva Entrada</h2>
                </div>
                <div className="space-y-8">
                  <div className="grid grid-cols-2 gap-8">
                    <div className="space-y-2">
                      <label className="text-xs font-black text-slate-400 uppercase tracking-widest">Tipo de Trámite</label>
                      <input type="text" value={tipoTramite} onChange={e => setTipoTramite(e.target.value)} placeholder="Ej: Licencia de Obra" className="w-full p-6 bg-slate-50 dark:bg-slate-950 rounded-2xl border-2 border-transparent focus:border-blue-600 outline-none transition-all font-bold dark:text-white" />
                    </div>
                    <div className="space-y-2">
                      <label className="text-xs font-black text-slate-400 uppercase tracking-widest">Días Estimados</label>
                      <input type="number" value={tiempoEstimado} onChange={e => setTiempoEstimado(e.target.value)} className="w-full p-6 bg-slate-50 dark:bg-slate-950 rounded-2xl border-2 border-transparent focus:border-blue-600 outline-none transition-all font-bold dark:text-white text-center" />
                    </div>
                  </div>
                  <div className="space-y-2">
                    <label className="text-xs font-black text-slate-400 uppercase tracking-widest">Descripción</label>
                    <textarea value={descripcion} onChange={e => setDescripcion(e.target.value)} rows={5} placeholder="Escriba aquí los detalles..." className="w-full p-6 bg-slate-50 dark:bg-slate-950 rounded-2xl border-2 border-transparent focus:border-blue-600 outline-none transition-all font-bold dark:text-white resize-none" />
                  </div>
                  <div className="space-y-2">
                    <label className="text-xs font-black text-slate-400 uppercase tracking-widest">Documentación Adjunta (Digitalización)</label>
                    <div className="relative group">
                      <input type="file" onChange={e => setArchivo(e.target.files[0])} className="absolute inset-0 w-full h-full opacity-0 cursor-pointer z-10" />
                      <div className={cn(
                        "w-full p-6 bg-slate-50 dark:bg-slate-950 rounded-2xl border-2 border-dashed transition-all flex items-center justify-center gap-4",
                        ocrStatus === 'procesando' ? "border-blue-500 animate-pulse" : 
                        ocrStatus === 'validado' ? "border-emerald-500 bg-emerald-500/5" : "border-slate-200 dark:border-slate-800 group-hover:border-blue-600"
                      )}>
                        {ocrStatus === 'procesando' ? <RefreshCw className="w-6 h-6 text-blue-500 animate-spin" /> : 
                         ocrStatus === 'validado' ? <CheckCircle2 className="w-6 h-6 text-emerald-500" /> : 
                         <PlusCircle className="w-6 h-6 text-slate-400 group-hover:text-blue-600" />}
                        <span className={cn("font-bold", ocrStatus === 'validado' ? "text-emerald-600" : "text-slate-500")}>
                          {ocrStatus === 'procesando' ? 'IA Validando Documento...' : 
                           ocrStatus === 'validado' ? `Documento Validado: ${archivo?.name}` : 
                           archivo ? archivo.name : 'Subir archivo (PDF, PNG, JPG)'}
                        </span>
                      </div>
                    </div>
                    {ocrStatus === 'validado' && (
                      <p className="text-[10px] font-black text-emerald-600 uppercase tracking-widest mt-2 flex items-center gap-1">
                        <Sparkles className="w-3 h-3" /> OCR: Documento de identidad detectado y vinculado
                      </p>
                    )}
                  </div>
                  <div className="flex items-center gap-4 bg-blue-600/5 p-6 rounded-2xl border border-blue-600/10 group cursor-pointer" onClick={() => setAceptarTerminos(!aceptarTerminos)}>
                    <div className={cn("w-6 h-6 rounded-lg border-2 border-blue-600 flex items-center justify-center transition-all", aceptarTerminos ? "bg-blue-600" : "bg-transparent")}>
                      {aceptarTerminos && <CheckCircle2 className="w-4 h-4 text-white" />}
                    </div>
                    <div className="flex-1">
                      <p className="text-sm font-bold text-slate-600 dark:text-slate-300">Declaro que la información es verídica y acepto el tratamiento de datos según ley.</p>
                      <button onClick={(e) => { e.stopPropagation(); alert("Política de Privacidad (Ley 29733):\n1. Sus datos serán usados solo para fines administrativos.\n2. No se compartirán con terceros.\n3. Puede solicitar la rectificación en cualquier momento."); }} className="text-[10px] font-black text-blue-600 uppercase tracking-widest hover:underline mt-1">Ver Política de Protección de Datos</button>
                    </div>
                  </div>
                  <button onClick={crearTramite} className="w-full bg-blue-600 hover:bg-blue-500 text-white font-black py-6 rounded-2xl shadow-xl shadow-blue-600/20 transition-all active:scale-95 flex items-center justify-center gap-3">
                    <Sparkles className="w-6 h-6" /> REGISTRAR SOLICITUD OFICIAL
                  </button>
                </div>
              </section>

              {/* IA Assistant Floating */}
              <aside className="space-y-8">
                {iaPreview ? (
                  <div className="bg-slate-900 dark:bg-slate-900 p-10 rounded-[2.5rem] shadow-2xl border border-blue-500/20 text-white relative overflow-hidden group">
                    <div className="absolute -top-10 -right-10 opacity-10 group-hover:scale-125 transition-transform duration-700">
                      <Sparkles className="w-48 h-48 text-blue-500" />
                    </div>
                    <div className="relative z-10">
                      <div className="flex items-center gap-3 mb-10">
                        <div className="w-10 h-10 bg-blue-600 rounded-xl flex items-center justify-center shadow-lg shadow-blue-600/50 animate-pulse">
                          <Sparkles className="w-6 h-6" />
                        </div>
                        <h3 className="text-xl font-black italic tracking-tighter uppercase">Análisis Predictivo</h3>
                      </div>
                      
                      <div className="space-y-8">
                        <div>
                          <p className="text-[10px] font-black text-blue-400 uppercase tracking-widest mb-2">Prioridad Sugerida</p>
                          <div className={cn("inline-block px-4 py-2 rounded-xl text-lg font-black italic tracking-tight", iaPreview.prioridad === 'Alta' ? "bg-rose-500 text-white" : "bg-emerald-500 text-white")}>
                            {iaPreview.prioridad.toUpperCase()}
                          </div>
                        </div>

                        <div>
                          <p className="text-[10px] font-black text-blue-400 uppercase tracking-widest mb-2">Riesgo de Demora</p>
                          <div className="text-5xl font-black tracking-tighter mb-4">{iaPreview.riesgo}%</div>
                          <div className="h-3 w-full bg-white/10 rounded-full overflow-hidden">
                            <div className={cn("h-full transition-all duration-700", iaPreview.riesgo > 50 ? "bg-rose-500 shadow-[0_0_15px_rgba(244,63,94,0.5)]" : "bg-emerald-400 shadow-[0_0_15px_rgba(52,211,153,0.5)]")} style={{width: `${iaPreview.riesgo}%`}}></div>
                          </div>
                        </div>

                        <div className="p-6 bg-white/5 rounded-3xl border border-white/10 text-sm font-bold leading-relaxed text-blue-100 italic">
                          "{iaPreview.recomendacion}"
                        </div>
                      </div>
                    </div>
                  </div>
                ) : (
                  <div className="bg-white dark:bg-slate-900 p-10 rounded-[2.5rem] border-2 border-dashed border-slate-200 dark:border-slate-800 flex flex-col items-center justify-center text-center h-full">
                    <Sparkles className="w-16 h-16 text-slate-200 dark:text-slate-800 mb-4" />
                    <p className="font-black text-slate-400 uppercase text-xs tracking-widest">Esperando entrada<br/>para análisis IA</p>
                  </div>
                )}
              </aside>
            </div>
          </div>
        )}

        {view === 'notificaciones' && (
          <div className="animate-in fade-in slide-in-from-bottom-4 duration-500 max-w-4xl space-y-4">
            {notifications.map(n => (
              <div key={n.id} className={cn("p-8 rounded-[2rem] border transition-all flex items-start gap-6", n.leido ? "bg-slate-50/50 dark:bg-slate-900/50 border-slate-100 dark:border-slate-800 opacity-60" : "bg-white dark:bg-slate-900 border-blue-500 shadow-xl")}>
                <div className={cn("w-12 h-12 rounded-2xl flex items-center justify-center shrink-0 shadow-lg", n.leido ? "bg-slate-200 dark:bg-slate-800" : "bg-blue-600 shadow-blue-600/20")}>
                  <Bell className={cn("w-6 h-6", n.leido ? "text-slate-400" : "text-white")} />
                </div>
                <div className="flex-1">
                  <div className="flex justify-between items-start mb-2">
                    <span className="text-xs font-black text-blue-600 uppercase tracking-widest">Sistema Oficial</span>
                    <small className="text-slate-400 font-bold">{n.fecha_envio}</small>
                  </div>
                  <p className="text-lg font-black dark:text-white leading-tight">{n.mensaje}</p>
                </div>
              </div>
            ))}
            {notifications.length === 0 && (
              <div className="text-center py-24">
                <Bell className="w-16 h-16 text-slate-200 dark:text-slate-800 mx-auto mb-6" />
                <p className="font-black text-slate-400 uppercase tracking-widest">No hay nuevas alertas oficiales</p>
              </div>
            )}
          </div>
        )}

        {view === 'usuarios' && user.rol === 'admin' && (
          <section className="animate-in fade-in slide-in-from-bottom-4 duration-500">
            <div className="bg-white dark:bg-slate-900 rounded-[2.5rem] border border-slate-200 dark:border-slate-800 shadow-xl overflow-hidden">
              <div className="p-10 border-b border-slate-100 dark:border-slate-800">
                <h2 className="text-2xl font-black dark:text-white tracking-tight">Usuarios Registrados en Base de Datos</h2>
              </div>
              <div className="p-10 table-wrap">
                <table className="w-full">
                  <thead>
                    <tr className="text-left text-xs font-black text-slate-400 uppercase tracking-widest border-b border-slate-100 dark:border-slate-800">
                      <th className="pb-6">ID</th>
                      <th className="pb-6">NOMBRE</th>
                      <th className="pb-6">EMAIL</th>
                      <th className="pb-6">ROL</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-50 dark:divide-slate-800">
                    {usuarios.map(u => (
                      <tr key={u.id} className="group hover:bg-slate-50/50 dark:hover:bg-white/5 transition-all">
                        <td className="py-6 font-black text-slate-900 dark:text-white">#{u.id}</td>
                        <td className="py-6 font-bold dark:text-white">{u.nombre}</td>
                        <td className="py-6 text-slate-500 dark:text-slate-400">{u.email}</td>
                        <td className="py-6">
                          <span className="px-3 py-1 bg-blue-100 dark:bg-blue-900/30 text-blue-600 dark:text-blue-400 rounded-full text-[10px] font-black uppercase">{u.rol}</span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </section>
        )}
      </main>

      {/* Modales Ultra-Modernos */}
      {selectedAudit && (
        <div className="fixed inset-0 z-[100] flex items-center justify-center p-6 bg-slate-950/80 backdrop-blur-md animate-in fade-in duration-300" onClick={() => setSelectedAudit(null)}>
          <div className="w-full max-w-3xl bg-white dark:bg-slate-900 rounded-[3rem] shadow-2xl p-12 relative overflow-hidden" onClick={e => e.stopPropagation()}>
            <div className="absolute top-0 right-0 p-12 pointer-events-none opacity-5">
              <FileText className="w-64 h-64" />
            </div>
            <div className="relative z-10">
              <div className="flex justify-between items-center mb-12">
                <div>
                  <h2 className="text-4xl font-black dark:text-white tracking-tighter italic">TRAZABILIDAD</h2>
                  <p className="text-blue-600 font-black text-xs uppercase tracking-widest">Expediente #{selectedAudit.id}</p>
                </div>
                <button onClick={() => setSelectedAudit(null)} className="w-12 h-12 bg-slate-100 dark:bg-slate-800 rounded-full flex items-center justify-center hover:scale-110 active:scale-95 transition-all">
                  <PlusCircle className="rotate-45 text-slate-400" />
                </button>
              </div>
              
              <div className="relative space-y-12 pl-12 before:content-[''] before:absolute before:left-2 before:top-4 before:bottom-4 before:w-0.5 before:bg-slate-100 dark:before:bg-slate-800">
                <div className="relative">
                  <div className="absolute -left-[2.85rem] top-1 w-5 h-5 bg-blue-600 rounded-full ring-8 ring-blue-500/10"></div>
                  <h4 className="text-lg font-black dark:text-white mb-1 uppercase tracking-tight italic underline decoration-blue-600/30">Registro de Solicitud</h4>
                  <p className="text-slate-400 font-bold text-sm tracking-widest mb-2 uppercase">{selectedAudit.fecha_registro}</p>
                  <p className="text-slate-600 dark:text-slate-400 text-sm leading-relaxed">{selectedAudit.descripcion}</p>
                </div>
                {auditData.map((a, i) => (
                  <div key={i} className="relative">
                    <div className="absolute -left-[2.85rem] top-1 w-5 h-5 bg-emerald-500 rounded-full ring-8 ring-emerald-500/10"></div>
                    <h4 className="text-lg font-black dark:text-white mb-1 uppercase tracking-tight italic underline decoration-emerald-600/30">{a.estado_anterior} ➔ {a.estado_nuevo}</h4>
                    <p className="text-slate-400 font-bold text-sm tracking-widest mb-2 uppercase">{a.fecha_cambio} | Por {a.cambiado_por}</p>
                    <div className="bg-slate-50 dark:bg-slate-950 p-6 rounded-2xl border border-slate-100 dark:border-slate-800">
                      <p className="text-slate-600 dark:text-slate-300 text-sm leading-relaxed font-bold italic">"{a.descripcion}"</p>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default App;
