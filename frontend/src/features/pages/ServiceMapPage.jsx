import { AppWindow, Globe } from "lucide-react";

const statusColor = (status) => status === "up" ? "green" : status === "degraded" ? "amber" : status === "down" ? "red" : "muted";

export default function ServiceMapPage({ activeProject, services, selected, setSelected, checkService }) {
  return (
    <section className="card panel">
      <div className="panel-head">
        <div><h2>{activeProject?.name || "Application"} architecture</h2><p className="muted">Registered services and declared dependencies</p></div>
        <span className="pill">Dependency view</span>
      </div>
      <div className="service-map">
        <div className="map-node user-node"><Globe />Users</div>
        <div className="map-line" />
        <div className="map-node"><AppWindow /><b>Frontend / Entry point</b><small>Requests enter your application here</small></div>
        <div className="map-line" />
        <div className="map-children">
          {services.map((service) => (
            <button key={service.id} className={`map-node ${statusColor(service.status)}`} onClick={() => setSelected(service)}>
              <span className="status-dot" /><b>{service.name}</b><small>{service.service_type} · {service.status}</small>
            </button>
          ))}
        </div>
        {selected && (
          <div className="selected-service">
            <b>{selected.name}</b><span>{selected.url}</span>
            <span className={`status-text ${statusColor(selected.status)}`}>{selected.status}</span>
            <button className="btn secondary" onClick={() => checkService(selected.id)}>Run check</button>
          </div>
        )}
      </div>
    </section>
  );
}
