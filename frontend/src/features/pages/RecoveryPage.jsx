import { RefreshCw, ShieldCheck } from "lucide-react";

export default function RecoveryPage({ onRestart }) {
  return (
    <section className="card panel">
      <div className="panel-head">
        <div><h2>Controlled recovery</h2><p className="muted">Only the bundled local demo service can be restarted in this release.</p></div>
        <ShieldCheck color="#35cf91" />
      </div>
      <div className="recovery-row">
        <div className="recovery-icon"><RefreshCw /></div>
        <div><b>Restart DevPilot demo container</b><p className="muted">Runs a fixed Docker Compose restart command for demo-app only.</p></div>
        <button className="btn primary" onClick={onRestart}>Approve &amp; restart</button>
      </div>
      <div className="notice">Production recovery is intentionally disabled. It requires provider-specific permissions, explicit approvals and audit review.</div>
    </section>
  );
}
