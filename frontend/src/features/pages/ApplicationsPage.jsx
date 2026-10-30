import { Code2, Plus } from "lucide-react";
import EmptyState from "../../components/common/EmptyState";

export default function ApplicationsPage({ projects, setProjectId, setPage, setModal, deleteProject }) {
  return (
    <section className="card panel">
      <div className="panel-head">
        <div><h2>Your applications</h2><p className="muted">Separate workspaces for each client project</p></div>
        <button className="btn primary" onClick={() => setModal("project")}><Plus size={15} /> Add application</button>
      </div>
      <div className="app-grid">
        {projects.map((project) => (
          <button className="app-card" key={project.id} onClick={() => { setProjectId(String(project.id)); setPage("Overview"); }}>
            <div className="app-card-icon"><Code2 /></div>
            <b>{project.name}</b>
            <small>{project.description || "No description added"}</small>
            <span>Open workspace →</span>
            <span className="app-delete" onClick={(event) => { event.stopPropagation(); deleteProject(project); }}>Delete application</span>
          </button>
        ))}
      </div>
      {!projects.length && <EmptyState title="No applications yet" text="Create an application workspace to get started." />}
    </section>
  );
}
