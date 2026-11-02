import { useState } from "react";
import { CheckCircle2, Eye, EyeOff, Github, Link2, Loader2, Settings2, Unplug } from "lucide-react";

export default function ProviderCard({ provider, connected, accountLabel, onConnect, onDisconnect, busy }) {
  const [token, setToken] = useState("");
  const [showToken, setShowToken] = useState(false);
  const [managing, setManaging] = useState(false);
  const names = { github: "GitHub", vercel: "Vercel", render: "Render" };
  const descriptions = { github: "Source control", vercel: "Deployment platform", render: "Cloud hosting" };
  const hints = {
    github: "Use a fine-grained token with Repository metadata: Read. Add Contents: Read to enrich commit messages and authors.",
    vercel: "Use a Vercel access token with read access to projects and deployments.",
    render: "Use a Render API key with read access to your services."
  };

  async function submit(event) {
    event.preventDefault();
    if (!token.trim()) return;
    if (await onConnect(provider, token.trim())) {
      setToken("");
      setShowToken(false);
      setManaging(false);
    }
  }

  return (
    <article className="card integration-card phase2-provider">
      <div className="provider-heading">
        <div className={`provider-logo provider-logo-${provider}`}>
          {provider === "github" ? <Github size={22} /> : provider === "vercel" ? <span className="vercel-mark">▲</span> : <svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M18.263.007c-3.121-.147-5.744 2.109-6.192 5.082-.018.138-.045.272-.067.405-.696 3.703-3.936 6.507-7.827 6.507-1.388 0-2.691-.356-3.825-.979a.2024.2024 0 0 0-.302.178V24H12v-8.999c0-1.656 1.338-3 2.987-3h2.988c3.382 0 6.103-2.817 5.97-6.244-.12-3.084-2.61-5.603-5.682-5.75" /></svg>}
        </div>
        <div className="provider-title"><h3>{names[provider]}</h3><p className="muted">{descriptions[provider]}</p></div>
        <span className={`status-pill phase2-status ${connected ? "green" : ""}`}>
          <i />{connected ? "Connected" : "Not connected"}
        </span>
      </div>
      {connected ? (
        <div className="phase2-connected-content">
          <div className="phase2-account"><span className="phase2-account-dot" /><span><small>Connected account</small><strong>{accountLabel || "Account connected"}</strong></span></div>
          <div className="provider-actions">
            <button className="btn secondary phase2-manage-button" onClick={() => setManaging(value => !value)} disabled={busy}>
              <Settings2 size={15} /> {managing ? "Cancel" : "Manage connection"}
            </button>
            <button className="btn secondary" onClick={() => onConnect(provider, null)} disabled={busy}>
              {busy ? <Loader2 size={15} /> : <Link2 size={15} />} Browse resources
            </button>
            <button className="btn danger" onClick={() => onDisconnect(provider)} disabled={busy}>
              <Unplug size={15} /> Disconnect
            </button>
          </div>
          {managing && (
            <form className="provider-connect-form phase2-manage-form" onSubmit={submit}>
              <label>Replace access token
                <span className="phase2-token-field">
                  <input type={showToken ? "text" : "password"} value={token} onChange={e => setToken(e.target.value)} placeholder={`Enter ${names[provider]} token`} autoComplete="off" minLength={8} maxLength={4096} required />
                  <button type="button" className="phase2-token-toggle" aria-label={showToken ? "Hide access token" : "Show access token"} onClick={() => setShowToken(value => !value)}>
                    {showToken ? <EyeOff size={16} /> : <Eye size={16} />}
                  </button>
                </span>
              </label>
              <button className="btn primary" type="submit" disabled={busy || !token.trim()}>
                {busy ? <Loader2 size={15} /> : <CheckCircle2 size={15} />} Update token
              </button>
            </form>
          )}
        </div>
      ) : (
        <form className="provider-connect-form" onSubmit={submit}>
          <p className="muted">{hints[provider]}</p>
          <label>Access token
            <span className="phase2-token-field">
              <input type={showToken ? "text" : "password"} value={token} onChange={e => setToken(e.target.value)} placeholder={`Enter ${names[provider]} token`} autoComplete="off" minLength={8} maxLength={4096} required />
              <button type="button" className="phase2-token-toggle" aria-label={showToken ? "Hide access token" : "Show access token"} onClick={() => setShowToken(value => !value)}>
                {showToken ? <EyeOff size={16} /> : <Eye size={16} />}
              </button>
            </span>
          </label>
          <button className="btn primary" type="submit" disabled={busy || !token.trim()}>
            {busy ? <Loader2 size={15} /> : <CheckCircle2 size={15} />} {busy ? "Connecting..." : "Connect"}
          </button>
        </form>
      )}
    </article>
  );
}
