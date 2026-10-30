import { AlertTriangle } from "lucide-react";
import EmptyState from "./EmptyState";

export default function IncidentList({ items, onResolve, detailed = false }) {
  if (!items.length) {
    return <EmptyState title="All clear" text="No incidents have been recorded." />;
  }

  return (
    <div className="incident-list">
      {items.map((incident) => (
        <div className="incident-item" key={incident.id}>
          <div className={`incident-icon ${incident.severity === "critical" ? "red" : "amber"}`}>
            <AlertTriangle size={16} />
          </div>
          <div className="incident-copy">
            <b>{incident.title}</b>
            <small>{incident.details || "Service health check failed"}</small>
            <small>{new Date(incident.created_at).toLocaleString()}</small>
          </div>
          <span className={`status-pill ${incident.status === "open" ? "red" : "green"}`}>
            {incident.status}
          </span>
          {detailed && incident.status === "open" && (
            <button className="btn secondary compact" onClick={() => onResolve(incident.id)}>
              Resolve
            </button>
          )}
        </div>
      ))}
    </div>
  );
}
