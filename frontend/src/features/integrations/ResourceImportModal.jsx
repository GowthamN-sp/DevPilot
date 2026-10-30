import { useState } from "react";
import { X, Download, ExternalLink } from "lucide-react";

export default function ResourceImportModal({ provider, resources, projects, onClose, onImport, busy }) {
  const [projectId, setProjectId] = useState(projects[0]?.id ? String(projects[0].id) : "");
  const [selected, setSelected] = useState(null);
  const [monitorUrl, setMonitorUrl] = useState("");
  const [serviceName, setServiceName] = useState("");

  function choose(resource) {
    setSelected(resource);
    setServiceName(resource.name || "Imported service");
    const firstDomain = resource.domains?.[0];
    const suggestedUrl = resource.monitor_url || (firstDomain ? `https://${firstDomain}` : "");
    setMonitorUrl(suggestedUrl);
  }

  return (
    <div className="modal-backdrop" onMouseDown={e => e.target === e.currentTarget && onClose()}>
      <section className="modal phase2-resource-modal">
        <header className="modal-head"><h3>Import from {provider}</h3><button className="icon-btn" onClick={onClose}><X size={18} /></button></header>
        {!selected ? (
          <div className="resource-list">
            {resources.length === 0 && <p className="muted">No resources were returned by this provider.</p>}
            {resources.map(resource => (
              <button className="resource-row" key={resource.id} onClick={() => choose(resource)}>
                <span>
                  <b>{resource.name}</b>
                  <small>{resource.description || resource.kind}</small>
                  {resource.repository_url && <small>Repository: {resource.repository_url}</small>}
                </span>
                <ExternalLink size={15} />
              </button>
            ))}
          </div>
        ) : (
          <form className="modal-form" onSubmit={e => { e.preventDefault(); onImport({ project_id: Number(projectId), name: serviceName, url: monitorUrl, service_type: "external" }); }}>
            <p className="muted">Selected: {selected.name}. This creates a monitored service in the chosen DevPilot project.</p>
            <label>DevPilot project<select value={projectId} onChange={e => setProjectId(e.target.value)} required>{projects.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
            <label>Service name<input value={serviceName} onChange={e => setServiceName(e.target.value)} required maxLength={120} /></label>
            <label>
              Public application URL
              <input
                type="url"
                value={monitorUrl}
                onChange={(event) => setMonitorUrl(event.target.value)}
                placeholder="https://your-app.example.com/health"
                required
              />
            </label>
            <div className="notice">GitHub repositories do not expose a live website URL automatically. Enter the deployed URL yourself. Vercel and Render URLs may also need to be entered if the provider does not return a production domain.</div>
            <div className="modal-actions"><button type="button" className="btn secondary" onClick={() => setSelected(null)}>Back</button><button className="btn primary" disabled={busy || !projectId || !monitorUrl.trim()}><Download size={15} /> Import and monitor</button></div>
          </form>
        )}
      </section>
    </div>
  );
}
