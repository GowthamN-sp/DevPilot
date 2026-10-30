import { useEffect, useState } from "react";
import { AlertCircle, Github, RefreshCw } from "lucide-react";
import ProviderCard from "./ProviderCard";
import ResourceImportModal from "./ResourceImportModal";
import { connectProvider, disconnectProvider, fetchIntegrations, fetchProviderResources, importResource } from "./integrationService";
import "./integrations.css";

const PROVIDERS = ["github", "vercel", "render"];

export default function IntegrationsPage({ projects, onImported }) {
  const [integrations, setIntegrations] = useState([]);
  const [resources, setResources] = useState([]);
  const [activeProvider, setActiveProvider] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  async function refresh() {
    const data = await fetchIntegrations();
    setIntegrations(data);
  }

  useEffect(() => { refresh().catch(err => setError(err.response?.data?.detail || "Could not load integrations.")); }, []);

  async function handleConnect(provider, token) {
    setBusy(true); setError(""); setMessage("");
    try {
      if (token === null) {
        const rows = await fetchProviderResources(provider);
        setResources(rows);
        setActiveProvider(provider);
      } else {
        const result = await connectProvider(provider, token);
        setMessage(`${provider} connected as ${result.account_label}.`);
        await refresh();
      }
      return true;
    } catch (err) {
      setError(err.response?.data?.detail || err.message || "Provider request failed.");
      return false;
    }
    finally { setBusy(false); }
  }

  async function handleDisconnect(provider) {
    if (!window.confirm(`Disconnect ${provider}? The saved encrypted token will be deleted.`)) return;
    setBusy(true); setError("");
    try { await disconnectProvider(provider); await refresh(); setMessage(`${provider} disconnected.`); }
    catch (err) { setError(err.response?.data?.detail || "Could not disconnect provider."); }
    finally { setBusy(false); }
  }

  async function handleImport(payload) {
    setBusy(true); setError("");
    try {
      await importResource(activeProvider, payload);
      setActiveProvider(""); setResources([]); setMessage("Application URL imported. Health monitoring will pick it up automatically.");
      onImported?.();
    } catch (err) { setError(err.response?.data?.detail || "Could not import this URL."); }
    finally { setBusy(false); }
  }

  return (
    <section className="phase2-integrations">
      <div className="panel-head">
        <div><h2>Connect your development stack</h2><p className="muted">Link repositories and hosting providers, then import public URLs into health monitoring.</p></div>
        <button className="btn secondary" onClick={() => refresh().catch(() => setError("Refresh failed."))}><RefreshCw size={15} /> Refresh</button>
      </div>
      {error && <div className="error-banner"><AlertCircle size={16} />{error}</div>}
      {message && <div className="notice phase2-message">{message}</div>}
      <div className="integration-grid phase2-grid">
        {PROVIDERS.map(provider => {
          const item = integrations.find(x => x.provider === provider);
          return <ProviderCard key={provider} provider={provider} connected={Boolean(item?.connected)} accountLabel={item?.account_label} onConnect={handleConnect} onDisconnect={handleDisconnect} busy={busy} />;
        })}
      </div>
      <div className="notice phase2-security"><Github size={16} /> Credentials are sent directly to the DevPilot API, encrypted before storage, and never saved in browser storage. Use read-only provider tokens. Disconnect removes the saved token.</div>
      {activeProvider && <ResourceImportModal provider={activeProvider} resources={resources} projects={projects} onClose={() => setActiveProvider("")} onImport={handleImport} busy={busy} />}
    </section>
  );
}
