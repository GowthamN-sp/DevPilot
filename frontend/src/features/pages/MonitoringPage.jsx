import { Plus } from "lucide-react";
import ServiceTable from "../../components/common/ServiceTable";

export default function MonitoringPage({ services, setModal, projectId, ...actions }) {
  return (
    <section className="card panel">
      <div className="panel-head">
        <div><h2>Monitored services</h2><p className="muted">Checks run automatically every 30 seconds</p></div>
        <button className="btn primary" onClick={() => setModal("service")} disabled={!projectId}><Plus size={15} /> Add service</button>
      </div>
      <ServiceTable services={services} {...actions} />
    </section>
  );
}
