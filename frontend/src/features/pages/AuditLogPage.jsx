import { useEffect, useState } from "react";
import api from "../../api";
import EmptyState from "../../components/common/EmptyState";

export default function AuditLogPage() {
  const [items, setItems] = useState([]);
  const [error, setError] = useState("");

  useEffect(() => {
    api.get("/api/audit")
      .then((response) => setItems(response.data))
      .catch((requestError) => setError(requestError.response?.data?.detail || "Unable to load audit events"));
  }, []);

  return (
    <section className="card panel">
      <div className="panel-head"><div><h2>Audit history</h2><p className="muted">Recorded account and recovery actions</p></div></div>
      {error ? <div className="error-banner">{error}</div> : items.length ? items.map((item) => (
        <div className="settings-row" key={item.id}>
          <div><b>{item.action}</b><small>{item.target} · {item.details}</small></div>
          <small>{new Date(item.created_at).toLocaleString()}</small>
        </div>
      )) : <EmptyState title="No audit events" text="Your actions will be recorded here." />}
    </section>
  );
}
