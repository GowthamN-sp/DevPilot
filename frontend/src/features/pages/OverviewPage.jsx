import { Activity, AlertTriangle, AppWindow, Clock3, ExternalLink, Plus, Sparkles } from "lucide-react";
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import EmptyState from "../../components/common/EmptyState";
import IncidentList from "../../components/common/IncidentList";
import ServiceTable from "../../components/common/ServiceTable";
import MetricCard from "../../components/common/MetricCard";

export default function OverviewPage({
  dashboard, projects, projectId, setProjectId, services, filtered,
  incidents, setModal, setPage, checkService, showLogs, removeService,
  toggleService, setSelected,
}) {
  const chartData = services.map((service) => ({
    name: service.name.length > 12 ? `${service.name.slice(0, 12)}…` : service.name,
    ms: service.response_ms || 0,
  }));

  return (
    <>
      {!projects.length && (
        <div className="welcome card">
          <div className="welcome-icon"><Sparkles /></div>
          <div>
            <h2>Welcome to DevPilot</h2>
            <p className="muted">Create your first application workspace, then add the services you want to monitor.</p>
          </div>
          <button className="btn primary" onClick={() => setModal("project")}>Create application <Plus size={15} /></button>
        </div>
      )}

      <div className="metrics-grid">
        <MetricCard label="Applications" value={dashboard.projects || 0} description="Client workspaces" Icon={AppWindow} color="purple" />
        <MetricCard label="Monitored services" value={dashboard.services || 0} description={`${dashboard.up || 0} healthy`} Icon={Activity} color="green" />
        <MetricCard label="Average response" value={`${dashboard.avg_response_ms || 0} ms`} description="Across checked services" Icon={Clock3} color="blue" />
        <MetricCard label="Open incidents" value={dashboard.open_incidents || 0} description={`${dashboard.down || 0} services down`} Icon={AlertTriangle} color="red" />
      </div>

      <div className="grid-main">
        <section className="card panel">
          <div className="panel-head">
            <div><h2>Service health</h2><p className="muted">Live status across the selected application</p></div>
            <button className="text-btn" onClick={() => setPage("Monitoring")}>View monitoring <ExternalLink size={14} /></button>
          </div>
          <div className="project-filter">
            <select value={projectId} onChange={(event) => setProjectId(event.target.value)}>
              <option value="">Select application</option>
              {projects.map((project) => <option key={project.id} value={project.id}>{project.name}</option>)}
            </select>
            <span className="muted small">{services.length} services</span>
          </div>
          <ServiceTable services={filtered.slice(0, 7)} onCheck={checkService} onLogs={showLogs} onRemove={removeService} onToggle={toggleService} onSelect={(service) => { setSelected(service); setPage("Service Map"); }} />
        </section>
        <section className="card panel">
          <div className="panel-head">
            <div><h2>Recent incidents</h2><p className="muted">Issues that need attention</p></div>
            <button className="text-btn" onClick={() => setPage("Incidents")}>View all <ExternalLink size={14} /></button>
          </div>
          <IncidentList items={incidents.slice(0, 6)} />
        </section>
      </div>

      <div className="grid-bottom">
        <section className="card panel chart-panel">
          <div className="panel-head">
            <div><h2>Response time by service</h2><p className="muted">Most recent health-check measurements</p></div>
            <span className="chart-legend"><i /> Response time</span>
          </div>
          <div className="chart-wrap">
            {chartData.length ? (
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={chartData}>
                  <defs><linearGradient id="latency" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#8b5cf6" stopOpacity={0.35} /><stop offset="100%" stopColor="#8b5cf6" stopOpacity={0} /></linearGradient></defs>
                  <CartesianGrid stroke="#252b39" strokeDasharray="3 3" />
                  <XAxis dataKey="name" stroke="#7f899d" tick={{ fontSize: 11 }} />
                  <YAxis stroke="#7f899d" tick={{ fontSize: 11 }} />
                  <Tooltip contentStyle={{ background: "#111722", border: "1px solid #30394a", borderRadius: 10 }} />
                  <Area type="monotone" dataKey="ms" stroke="#9b7bff" fill="url(#latency)" strokeWidth={2} />
                </AreaChart>
              </ResponsiveContainer>
            ) : <EmptyState title="No monitoring data yet" text="Add a service to begin collecting response times." />}
          </div>
        </section>
        <section className="card panel quick-panel">
          <div className="panel-head"><div><h2>Quick actions</h2><p className="muted">Common workspace tasks</p></div></div>
          <button className="quick-action" onClick={() => setModal("project")}><AppWindow /><span><b>Create application</b><small>Start a new client workspace</small></span><Plus /></button>
          <button className="quick-action" onClick={() => setModal("service")} disabled={!projectId}><Activity /><span><b>Add monitored service</b><small>Register a URL or API endpoint</small></span><Plus /></button>
        </section>
      </div>
    </>
  );
}
