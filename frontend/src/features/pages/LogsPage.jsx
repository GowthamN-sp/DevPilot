import ServiceTable from "../../components/common/ServiceTable";

export default function LogsPage({ services, ...actions }) {
  return (
    <section className="card panel">
      <div className="panel-head"><div><h2>Application logs</h2><p className="muted">Select the bundled demo service to inspect Docker logs.</p></div></div>
      <ServiceTable services={services} {...actions} />
    </section>
  );
}
