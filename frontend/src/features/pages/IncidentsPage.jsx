import IncidentList from "../../components/common/IncidentList";

export default function IncidentsPage({ incidents, onResolve }) {
  return (
    <section className="card panel">
      <div className="panel-head">
        <div><h2>Incident inbox</h2><p className="muted">Automatically detected service failures</p></div>
        <span className="pill">{incidents.filter((item) => item.status === "open").length} open</span>
      </div>
      <IncidentList items={incidents} onResolve={onResolve} detailed />
    </section>
  );
}
