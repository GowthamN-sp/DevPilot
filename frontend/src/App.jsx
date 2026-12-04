import IntegrationsPage from "./features/integrations/IntegrationsPage";
import OverviewPage from "./features/pages/OverviewPage";
import ApplicationsPage from "./features/pages/ApplicationsPage";
import MonitoringPage from "./features/pages/MonitoringPage";
import IncidentsPage from "./features/pages/IncidentsPage";
import ServiceMapPage from "./features/pages/ServiceMapPage";
import AIInvestigationPage from "./features/pages/AIInvestigationPage";
import DeploymentsPage from "./features/deployments/pages/DeploymentsPage";
import RecoveryPage from "./features/pages/RecoveryPage";
import LogsPage from "./features/pages/LogsPage";
import StatusPage from "./features/pages/StatusPage";
import AuditLogPage from "./features/pages/AuditLogPage";
import SettingsPage from "./features/pages/SettingsPage";
import { useEffect, useState } from "react";
import { Activity, AppWindow, Boxes, ChevronDown, CircleHelp, Code2, Database, GitBranch, Globe, LayoutDashboard, Link2, LogOut, Menu, Plus, RefreshCw, Search, Settings, ShieldCheck, Siren, Sparkles, Terminal, Wrench, X, Zap } from "lucide-react";
import api from "./api";
import { notificationLink, UnsubscribePage } from "./features/notifications/NotificationSettings";

const nav = [
  ["Overview",LayoutDashboard],["Applications",AppWindow],["Monitoring",Activity],
  ["Incidents",Siren],["AI Investigation",Sparkles],["Service Map",Boxes],
  ["Deployments",GitBranch],["Integrations",Link2],["Logs & Traces",Terminal],
  ["Recovery Center",Wrench],["Status Pages",Globe],["Audit Log",ShieldCheck],["Settings",Settings]
];
function Auth({onLogin, config}) {
  async function enterDemo(){setBusy(true);setError("");try{const {data}=await api.post("/api/auth/demo");localStorage.setItem("devpilot_token",data.access_token);onLogin(data.user);}catch(e){setError(e.response?.data?.detail||"Demo is waking up. Please retry shortly.");}finally{setBusy(false);}}
  const [mode,setMode]=useState("login"), [email,setEmail]=useState(""), [password,setPassword]=useState(""), [name,setName]=useState(""), [error,setError]=useState(""), [busy,setBusy]=useState(false);
  async function submit(e){e.preventDefault();setError("");setBusy(true);try{
    const {data}=await api.post(`/api/auth/${mode}`,mode==="login"?{email,password}:{email,password,full_name:name});
    localStorage.setItem("devpilot_token",data.access_token);onLogin(data.user);
  }catch(err){setError(err.response?.data?.detail || "Unable to authenticate. Check that the API is running.");}finally{setBusy(false);}}
  return <div className="auth-screen"><div className="auth-card"><Brand/><p className="eyebrow">FREELANCER WORKSPACE</p><h1>{mode==="login"?"Welcome back":"Create your workspace"}</h1><p className="muted">Monitor, debug and recover your client applications.</p>{config.public_demo ? <button className="btn primary full" disabled={busy} onClick={enterDemo}>{busy?"Opening demo...":"Explore the public demo"}</button> : <form onSubmit={submit}>
    {mode==="register"&&<label>Full name<input value={name} onChange={e=>setName(e.target.value)} required minLength="1" placeholder="Your name"/></label>}
    <label>Email address<input type="email" value={email} onChange={e=>setEmail(e.target.value)} required placeholder="you@example.com"/></label>
    <label>Password<input type="password" value={password} onChange={e=>setPassword(e.target.value)} required minLength={mode==="register"?10:1} placeholder={mode==="register"?"At least 10 characters":"Your password"}/></label>
    {error&&<div className="error-banner">{error}</div>}<button className="btn primary full" disabled={busy}>{busy?"Please wait…":mode==="login"?"Sign in":"Create account"}</button>
  </form>}{config.public_demo&&error&&<div role="alert" className="error-banner">{error}</div>}{!config.public_demo&&<p className="switch-auth">{mode==="login"?"New to DevPilot?":"Already have an account?"} <button className="link-btn" onClick={()=>{setMode(mode==="login"?"register":"login");setError("");}}>{mode==="login"?"Create account":"Sign in"}</button></p>}</div></div>
}
function Brand(){return <div className="brand"><div className="brand-mark"><Zap size={22}/></div><div><b>DevPilot</b><small>Monitor · Debug · Recover</small></div></div>}
function Modal({title,onClose,children}){return <div className="modal-backdrop" onMouseDown={e=>{if(e.target===e.currentTarget)onClose();}}><div className="modal"><div className="modal-head"><h3>{title}</h3><button className="icon-btn" onClick={onClose}><X size={18}/></button></div>{children}</div></div>}
function App(){
  const [notificationAction]=useState(()=>notificationLink().action);
  const [config,setConfig]=useState({}),[loadError,setLoadError]=useState("");
  useEffect(()=>{api.get("/api/config").then(r=>setConfig(r.data)).catch(()=>setLoadError("API unavailable. The free service may be waking up; refresh to retry."));},[]);
  const [user,setUser]=useState(null),[checking,setChecking]=useState(true),[page,setPage]=useState(notificationLink().action==="verify"?"Settings":"Overview"),[projects,setProjects]=useState([]),[projectId,setProjectId]=useState(""),[services,setServices]=useState([]),[dashboard,setDashboard]=useState({}),[incidents,setIncidents]=useState([]),[modal,setModal]=useState(""),[toast,setToast]=useState(""),[busy,setBusy]=useState(false),[selected,setSelected]=useState(null),[logs,setLogs]=useState(""),[search,setSearch]=useState("");
  const [projectForm,setProjectForm]=useState({name:"",description:""}),[serviceForm,setServiceForm]=useState({name:"",service_type:"api",url:"http://127.0.0.1:8001/health",dependency:""});
  const activeProject=projects.find(p=>String(p.id)===String(projectId));
  const notify=m=>{setToast(m);setTimeout(()=>setToast(""),3200)};
  async function loadBase(){const [p,d,i]=await Promise.all([api.get("/api/projects"),api.get("/api/dashboard"),api.get("/api/incidents")]);setLoadError("");setProjects(p.data);setDashboard(d.data);setIncidents(i.data);if(p.data.length&&!projectId)setProjectId(String(p.data[0].id));}
  async function loadServices(id=projectId){if(!id){setServices([]);return;}const r=await api.get(`/api/projects/${id}/services`);setServices(r.data);}
  useEffect(()=>{api.get("/api/auth/me").then(r=>setUser(r.data)).catch(()=>setUser(null)).finally(()=>setChecking(false));},[]);
  useEffect(()=>{if(!user)return;loadBase().catch(()=>setLoadError("Could not load the workspace. Please retry."));},[user]);
  useEffect(()=>{if(!user||!projectId)return;loadServices().catch(()=>setLoadError("Could not refresh services. Previously loaded data may be stale."));},[user,projectId]);
  useEffect(()=>{if(!user)return;const t=setInterval(()=>{loadBase().catch(()=>setLoadError("Could not refresh the workspace. Previously loaded data may be stale."));if(projectId)loadServices().catch(()=>setLoadError("Could not refresh services. Previously loaded data may be stale."));},15000);return()=>clearInterval(t);},[user,projectId]);
  async function createProject(e){e.preventDefault();setBusy(true);try{const r=await api.post("/api/projects",projectForm);setProjects(v=>[r.data,...v]);setProjectId(String(r.data.id));setProjectForm({name:"",description:""});setModal("");notify("Application workspace created");}catch(e){notify(e.response?.data?.detail||"Could not create project");}finally{setBusy(false);}}
  async function createService(e){e.preventDefault();try{const r=await api.post(`/api/projects/${projectId}/services`,serviceForm);setServices(v=>[r.data,...v]);setModal("");setServiceForm({name:"",service_type:"api",url:"http://127.0.0.1:8001/health",dependency:""});notify("Service added and monitoring started");}catch(e){notify(e.response?.data?.detail||"Could not add service");}}
  async function checkService(id){try{await api.post(`/api/services/${id}/check`);await loadServices();await loadBase();notify("Health check completed");}catch(e){notify(e.response?.data?.detail||"Check failed");}}
  async function toggleService(s){try{await api.patch(`/api/services/${s.id}/enabled?enabled=${!s.enabled}`);await loadServices();notify(s.enabled?"Monitoring paused":"Monitoring resumed");}catch(e){notify(e.response?.data?.detail||"Could not update service");}}
  async function deleteProject(p){if(!confirm(`Delete ${p.name} and its monitoring history?`))return;try{await api.delete(`/api/projects/${p.id}`);const remaining=projects.filter(x=>x.id!==p.id);setProjects(remaining);setProjectId(remaining.length?String(remaining[0].id):"");setServices([]);await loadBase();notify("Application deleted");}catch(e){notify(e.response?.data?.detail||"Could not delete application");}}
  async function removeService(id){if(config.public_demo){notify("Public demo is read-only");return;}if(!confirm("Remove this monitored service? Its monitoring history will also be deleted."))return;try{await api.delete(`/api/services/${id}`);await loadServices();notify("Service removed");}catch(e){notify(e.response?.data?.detail||"Could not remove service");}}
  async function resolve(id){try{await api.post(`/api/incidents/${id}/resolve`);await loadBase();notify("Incident marked resolved");}catch(e){notify(e.response?.data?.detail||"Could not resolve incident");}}
  async function showLogs(s){setSelected(s);try{const r=await api.get(`/api/services/${s.id}/logs`);setLogs(r.data.logs||"No logs returned.");setModal("logs");}catch(e){notify(e.response?.data?.detail||"Logs are only available for the local demo service.");}}
  async function restart(){if(!confirm("Restart the bundled local demo container? This action is limited to the DevPilot demo service."))return;try{await api.post("/api/recovery/demo/restart");notify("Demo restart requested");setTimeout(()=>{loadServices();loadBase();},2500);}catch(e){notify(e.response?.data?.detail||"Restart failed. Is Docker running?");}}
  async function logout(){localStorage.removeItem("devpilot_token");setUser(null);setProjects([]);setServices([]);}
  const filtered=services.filter(s=>(s.name+" "+s.url+" "+s.service_type).toLowerCase().includes(search.toLowerCase()));
  if(notificationAction==="unsubscribe")return <UnsubscribePage/>;
  if(checking)return <div className="loading-screen"><Brand/><span className="spinner"/></div>;
  if(!user)return <><Auth onLogin={setUser} config={config}/>{loadError&&<div className="toast">{loadError}</div>}</>;
  return <div className="shell">
    <aside className="sidebar"><div className="side-top"><Brand/><div className="workspace-select"><div className="workspace-icon"><Code2 size={17}/></div><div><b>{activeProject?.name||"Your workspace"}</b><small>Freelancer workspace</small></div><ChevronDown size={15}/></div></div>
      <div className="nav-label">WORKSPACE</div><nav>{nav.map(([label,Icon])=><button key={label} className={`nav-item ${page===label?"active":""}`} onClick={()=>setPage(label)}><Icon size={17}/><span>{label}</span>{label==="Incidents"&&dashboard.open_incidents>0&&<i>{dashboard.open_incidents}</i>}</button>)}</nav>
      <div className="sidebar-bottom"><div className="plan-card"><ShieldCheck size={17}/><div><b>{config.public_demo?"Public demo":"DevPilot workspace"}</b><small>{config.public_demo?"Read-only sample data":"Monitoring while API is awake"}</small></div></div><div className="profile"><div className="avatar">{user.full_name?.[0]?.toUpperCase()||"D"}</div><div className="profile-info"><b>{user.full_name}</b><small>{user.email}</small></div><button className="icon-btn" title="Sign out" onClick={logout}><LogOut size={16}/></button></div></div>
    </aside>
    <main className="main"><header className="topbar"><button className="icon-btn mobile-menu" onClick={()=>setPage("Overview")}><Menu/></button><div className="global-search"><Search size={17}/><input placeholder="Search services, incidents…" value={search} onChange={e=>setSearch(e.target.value)}/><kbd>CTRL K</kbd></div><div className="top-actions"><span className="live-dot"/> <span className="muted small">{config.public_demo?"Simulated dataset":"Check timestamps for freshness"}</span><button className="icon-btn" title="Refresh data" onClick={()=>{loadBase();loadServices();notify("Dashboard refreshed");}}><RefreshCw size={17}/></button><button className="icon-btn" title="Help" onClick={()=>notify("DevPilot local MVP · API docs at 127.0.0.1:8000/docs")}><CircleHelp size={18}/></button><div className="avatar">{user.full_name?.[0]?.toUpperCase()||"D"}</div></div></header>
      <div className="content">{config.public_demo&&<div className="notice">Public demo ? Read-only fictional applications, incidents and releases. Sample response history is simulated. Optional live checks are labeled separately. Free hosting sleeps; timestamps show the last recorded check.</div>}{loadError&&<div role="alert" className="error-banner">{loadError}</div>}
        <div className="page-heading"><div><p className="eyebrow">DEV PILOT / WORKSPACE</p><h1>{page}</h1><p className="muted">{page==="Overview"?"Your applications, services and incidents at a glance.":`Manage and inspect your ${page.toLowerCase()} in one place.`}</p></div><div className="heading-actions"><button className="btn secondary" onClick={()=>{loadBase();loadServices();}}><RefreshCw size={15}/> Refresh</button><button disabled={config.public_demo} className="btn primary" onClick={()=>setModal(page==="Applications"||!projects.length?"project":"service")}><Plus size={16}/>{page==="Applications"||!projects.length?"Add application":"Add service"}</button></div></div>
        {page === "Overview" && (
          <OverviewPage
            dashboard={dashboard}
            projects={projects}
            projectId={projectId}
            setProjectId={setProjectId}
            services={services}
            filtered={filtered}
            incidents={incidents}
            setModal={setModal}
            setPage={setPage}
            checkService={checkService}
            showLogs={showLogs}
            removeService={removeService}
            toggleService={toggleService}
            setSelected={setSelected}
          />
        )}
        {page === "Applications" && (
          <ApplicationsPage
            projects={projects}
            setProjectId={setProjectId}
            setPage={setPage}
            setModal={setModal}
            deleteProject={deleteProject}
          />
        )}
        {page === "Monitoring" && (
          <MonitoringPage
            services={filtered}
            projectId={projectId}
            setModal={setModal}
            onCheck={checkService}
            onLogs={showLogs}
            onRemove={removeService}
            onToggle={toggleService}
            onSelect={(service) => { setSelected(service); setPage("Service Map"); }}
          />
        )}
        {page === "Incidents" && <IncidentsPage incidents={incidents} onResolve={resolve} />}
        {page === "Service Map" && (
          <ServiceMapPage
            activeProject={activeProject}
            services={services}
            selected={selected}
            setSelected={setSelected}
            checkService={checkService}
          />
        )}
        {page === "AI Investigation" && <AIInvestigationPage />}
        {page === "Deployments" && <DeploymentsPage readOnly={config.public_demo} />}
        {page === "Integrations" && (
          config.public_demo?<div className="notice">Provider connections are disabled in the public demo. GitHub, Vercel and Render integrations are available in a private workspace.</div>:<IntegrationsPage projects={projects} onImported={() => { loadServices(); loadBase(); }} />
        )}
        {page === "Recovery Center" && (config.public_demo?<div className="notice">Docker recovery is available only in local development. Public demo recovery actions are disabled.</div>:<RecoveryPage onRestart={restart} />)}
        {page === "Logs & Traces" && (
          <LogsPage
            services={services}
            onCheck={checkService}
            onLogs={showLogs}
            onRemove={removeService}
            onToggle={toggleService}
            onSelect={showLogs}
          />
        )}
        {page === "Status Pages" && (
          <StatusPage
            services={services}
            onCheck={checkService}
            onLogs={showLogs}
            onRemove={removeService}
            onToggle={toggleService}
            onSelect={setSelected}
          />
        )}
        {page === "Audit Log" && <AuditLogPage />}
        {page === "Settings" && <SettingsPage user={user} onLogout={logout} />}
      </div>
    </main>
    {toast&&<div className="toast">{toast}</div>}
    {modal==="project"&&<Modal title="Create application workspace" onClose={()=>setModal("")}><form className="modal-form" onSubmit={createProject}><label>Application name<input required maxLength="120" value={projectForm.name} onChange={e=>setProjectForm({...projectForm,name:e.target.value})} placeholder="e.g. DailyDairy"/></label><label>Description<textarea value={projectForm.description} onChange={e=>setProjectForm({...projectForm,description:e.target.value})} placeholder="What does this application do?"/></label><div className="modal-actions"><button type="button" className="btn secondary" onClick={()=>setModal("")}>Cancel</button><button className="btn primary" disabled={busy}>Create workspace</button></div></form></Modal>}
    {modal==="service"&&<Modal title="Add monitored service" onClose={()=>setModal("")}><form className="modal-form" onSubmit={createService}><label>Service name<input required value={serviceForm.name} onChange={e=>setServiceForm({...serviceForm,name:e.target.value})} placeholder="Backend API"/></label><label>Service type<select value={serviceForm.service_type} onChange={e=>setServiceForm({...serviceForm,service_type:e.target.value})}><option value="frontend">Frontend</option><option value="api">Backend API</option><option value="database">Database</option><option value="worker">Worker</option><option value="external">External API</option></select></label><label>Health-check URL<input required type="url" value={serviceForm.url} onChange={e=>setServiceForm({...serviceForm,url:e.target.value})} placeholder="https://api.example.com/health"/></label><label>Depends on (optional)<input value={serviceForm.dependency} onChange={e=>setServiceForm({...serviceForm,dependency:e.target.value})} placeholder="e.g. Frontend"/></label><div className="notice">Only add endpoints you own or are authorized to monitor. Targets must be approved by the server operator.</div><div className="modal-actions"><button type="button" className="btn secondary" onClick={()=>setModal("")}>Cancel</button><button className="btn primary">Add service</button></div></form></Modal>}
    {modal==="logs"&&<Modal title={`Logs · ${selected?.name||"Service"}`} onClose={()=>setModal("")}><pre className="log-view">{logs||"No logs available."}</pre><div className="modal-actions"><button className="btn secondary" onClick={()=>setModal("")}>Close</button><button className="btn primary" onClick={()=>showLogs(selected)}>Refresh logs</button></div></Modal>}
  </div>
}
export default App;
