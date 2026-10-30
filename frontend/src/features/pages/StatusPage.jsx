import { Activity, AlertTriangle, Clock3, Moon } from "lucide-react";
import MetricCard from "../../components/common/MetricCard";
import ServiceTable from "../../components/common/ServiceTable";

export default function StatusPage({ services, ...actions }) {
  return (
    <section className="card panel">
      <div className="panel-head"><div><h2>Workspace status</h2><p className="muted">Current health summary for your selected application</p></div></div>
      <div className="metrics-grid">
        <MetricCard label="Healthy" value={services.filter((item) => item.status === "up").length} description="Responding services" Icon={Activity} color="green" />
        <MetricCard label="Degraded" value={services.filter((item) => item.status === "degraded").length} description="Non-ideal responses" Icon={Clock3} color="blue" />
        <MetricCard label="Down" value={services.filter((item) => item.status === "down").length} description="Unavailable services" Icon={AlertTriangle} color="red" />
        <MetricCard label="Monitoring paused" value={services.filter((item) => !item.enabled).length} description="Disabled checks" Icon={Moon} color="purple" />
      </div>
      <ServiceTable services={services} {...actions} />
    </section>
  );
}
