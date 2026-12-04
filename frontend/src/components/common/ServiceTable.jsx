import { Activity, Globe, Moon, RefreshCw, Terminal, Trash2 } from "lucide-react";
import EmptyState from "./EmptyState";

const statusColor = (status) => {
  if (status === "up") return "green";
  if (status === "degraded") return "amber";
  if (status === "down") return "red";
  return "muted";
};

export default function ServiceTable({
  services,
  onCheck,
  onLogs,
  onRemove,
  onToggle,
  onSelect,
}) {
  if (!services.length) {
    return (
      <EmptyState
        title="No services registered"
        text="Add a service endpoint to start monitoring."
      />
    );
  }

  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Service</th>
            <th>Type</th>
            <th>Status</th>
            <th>Response</th>
            <th>Last checked</th>
            <th>Actions</th>
          </tr>
        </thead>
        <tbody>
          {services.map((service) => (
            <tr key={service.id}>
              <td>
                <button className="service-name" onClick={() => onSelect(service)}>
                  <span className={`service-icon ${statusColor(service.status)}`}>
                    <Globe size={15} />
                  </span>
                  <span>
                    <b>{service.name}</b>
                    <small>{service.url}</small>
                  </span>
                </button>
              </td>
              <td><span className="type-tag">{service.service_type}</span></td>
              <td>
                <span className={`status-pill ${statusColor(service.status)}`}>
                  <i />{service.simulated ? `Simulated ${service.status}` : service.stale ? `Stale (${service.status})` : service.status}
                </span>
              </td>
              <td>
                {service.response_ms == null
                  ? "—"
                  : `${Math.round(service.response_ms)} ms`}
              </td>
              <td>
                {service.last_checked_at
                  ? new Date(service.last_checked_at).toLocaleString()
                  : "Waiting"}
              </td>
              <td>
                <div className="row-actions">
                  <button disabled={service.read_only} className="icon-btn" title="Run health check" onClick={() => onCheck(service.id)}>
                    <RefreshCw size={15} />
                  </button>
                  <button
                    disabled={service.read_only}
                    className="icon-btn"
                    title={service.enabled ? "Pause monitoring" : "Resume monitoring"}
                    onClick={() => onToggle(service)}
                  >
                    {service.enabled ? <Moon size={15} /> : <Activity size={15} />}
                  </button>
                  <button disabled={service.read_only} className="icon-btn" title="View logs" onClick={() => onLogs(service)}>
                    <Terminal size={15} />
                  </button>
                  <button disabled={service.read_only} className="icon-btn danger-hover" title="Remove service" onClick={() => onRemove(service.id)}>
                    <Trash2 size={15} />
                  </button>
                </div>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
