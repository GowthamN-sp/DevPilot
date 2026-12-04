import { useCallback, useEffect, useState } from "react";
import { Activity, ArrowUpRight, GitBranch, RefreshCw, Rocket, Search } from "lucide-react";
import { getDeployment, getDeployments, syncDeployments } from "../deploymentService";
import DeploymentDetailsPage from "./DeploymentDetailsPage";
import "./deployments.css";

function dateLabel(value) {
  return value ? new Date(value).toLocaleString() : "Date unavailable";
}

export default function DeploymentsPage({readOnly = false}) {
  const [items, setItems] = useState([]);
  const [selected, setSelected] = useState(null);
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [filter, setFilter] = useState("");

  const refresh = useCallback(async () => {
    setLoading(true);
    try { setItems(await getDeployments()); setError(""); }
    catch (err) { setError(err.response?.data?.detail || "Could not load deployment history."); }
    finally { setLoading(false); }
  }, []);

  useEffect(() => { refresh(); }, [refresh]);

  async function sync() {
    setBusy(true); setError(""); setNotice("");
    try {
      const result = await syncDeployments();
      setNotice(`Sync complete: ${result.created} new, ${result.updated} updated across ${result.projects_scanned} Vercel projects.`);
      await refresh();
    } catch (err) {
      setError(err.response?.data?.detail || "Deployment sync failed. Check your Vercel integration.");
    } finally { setBusy(false); }
  }

  async function openDetails(id) {
    setBusy(true);
    try { setSelected(await getDeployment(id)); }
    catch (err) { setError(err.response?.data?.detail || "Could not load deployment details."); }
    finally { setBusy(false); }
  }

  if (selected) return <DeploymentDetailsPage deployment={selected} onBack={() => setSelected(null)} />;

  const visible = items.filter(item => `${item.provider_project_name} ${item.repository} ${item.branch} ${item.state}`.toLowerCase().includes(filter.toLowerCase()));

  return (
    <section className="deployment-page">
      <div className="deployment-toolbar">
        <div><h2>Deployment intelligence</h2><p className="muted">Vercel releases, source commits and post-release service health.</p></div>
        <div className="deployment-actions">
          <button className="btn secondary" onClick={refresh} disabled={loading}><RefreshCw size={15}/> Refresh</button>
          <button className="btn primary" onClick={sync} disabled={busy || readOnly}><Rocket size={15}/>{busy ? "Working…" : "Sync Vercel deployments"}</button>
        </div>
      </div>
      <div className="deployment-info"><Activity size={17}/><span>Sync uses your connected Vercel account. GitHub commit enrichment is added when a matching GitHub connection and repository metadata are available.</span></div>
      {error && <div className="error-banner">{error}</div>}
      {notice && <div className="notice">{notice}</div>}
      <div className="deployment-list-head">
        <div><h3>Release history</h3><p className="muted">{items.length} deployments stored in your workspace</p></div>
        <label className="deployment-search"><Search size={15}/><input value={filter} onChange={e => setFilter(e.target.value)} placeholder="Filter projects, repos, branches…"/></label>
      </div>
      {loading ? <div className="card deployment-empty">Loading deployment history…</div> :
        visible.length ? <div className="deployment-list">{visible.map(item => (
          <button className="card deployment-row" key={item.id} onClick={() => openDetails(item.id)}>
            <div className="deployment-icon"><Rocket size={18}/></div>
            <div className="deployment-main">
              <div className="deployment-row-title"><strong>{item.provider_project_name}</strong><span className={`deployment-state state-${item.state}`}>{item.state}</span></div>
              <p>{item.repository || "Repository not matched"} {item.branch ? <><span>·</span> <GitBranch size={13}/> {item.branch}</> : null}</p>
              <small>{item.commit_message || "Commit message unavailable"}</small>
            </div>
            <div className="deployment-meta"><span>{dateLabel(item.created_at)}</span><span className={`assessment-pill assessment-${item.release_assessment}`}>{item.release_assessment.replaceAll("_", " ")}</span></div>
            <ArrowUpRight size={17}/>
          </button>
        ))}</div> : <div className="card deployment-empty"><Rocket size={28}/><h3>{items.length ? "No matching deployments" : "No deployment history yet"}</h3><p className="muted">{items.length ? "Try another search term." : "Connect Vercel in Integrations, then sync to discover deployment history."}</p></div>
      }
    </section>
  );
}
