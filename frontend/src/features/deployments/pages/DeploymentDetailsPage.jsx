import { ArrowLeft, ExternalLink, GitBranch, GitCommit, Clock3, ShieldAlert } from "lucide-react";

function formatDate(value) {
  if (!value) return "—";
  return new Date(value).toLocaleString();
}

export default function DeploymentDetailsPage({ deployment, onBack }) {
  return (
    <section className="deployment-page">
      <button className="btn secondary" onClick={onBack}><ArrowLeft size={15} /> Back to deployments</button>
      <div className="card deployment-detail-card">
        <div className="deployment-title-row">
          <div><p className="eyebrow">VERCEL DEPLOYMENT</p><h2>{deployment.provider_project_name}</h2><p className="muted">{deployment.deployment_url || "No deployment URL returned"}</p></div>
          <span className={`deployment-state state-${deployment.state}`}>{deployment.state}</span>
        </div>
        <div className="deployment-facts">
          <div><small>Repository</small><strong>{deployment.repository || "Repository not identified by provider"}</strong></div>
          <div><small>Branch</small><strong><GitBranch size={14} /> {deployment.branch || "—"}</strong></div>
          <div><small>Commit</small><strong><GitCommit size={14} /> {deployment.commit_sha ? deployment.commit_sha.slice(0, 12) : "—"}</strong></div>
          <div><small>Author</small><strong>{deployment.commit_author || "—"}</strong></div>
          <div><small>Created</small><strong><Clock3 size={14} /> {formatDate(deployment.created_at)}</strong></div>
          <div><small>Ready</small><strong>{formatDate(deployment.ready_at)}</strong></div>
        </div>
        <div className="deployment-commit"><small>Commit message</small><p>{deployment.commit_message || "Commit message not available from linked provider metadata."}</p></div>
        <div className="release-assessment">
          <div><ShieldAlert size={18}/><strong>Release health assessment</strong><span className={`assessment-pill assessment-${deployment.release_assessment}`}>{deployment.release_assessment.replaceAll("_", " ")}</span></div>
          <p>{deployment.release_summary || "Health correlation has not been assessed yet."}</p>
          <small>Time-based correlation is an investigation signal, not proof of causation.</small>
        </div>
        {deployment.deployment_url && <a className="text-btn" href={deployment.deployment_url} target="_blank" rel="noreferrer">Open deployment <ExternalLink size={14}/></a>}
      </div>
    </section>
  );
}
