import { useCallback, useEffect, useState } from "react";
import { Bell, Mail, RefreshCw } from "lucide-react";
import api from "../../api";
import "./notifications.css";

const labels = {service_down:"Service downtime", service_recovered:"Service recovery", high_latency:"High response time", incident_created:"Incident creation", incident_resolved:"Incident resolution", deployment_failed:"Deployment failure", performance_regression:"Release performance regression"};
const errorText = (e) => typeof e.response?.data?.detail === "string" ? e.response.data.detail : "Could not complete the notification request. Please retry.";

export function notificationLink() {
  const values = new URLSearchParams(window.location.hash.slice(1));
  return { action:values.get("notification_action"), recipient_id:Number(values.get("recipient")), token:values.get("token") };
}

export function UnsubscribePage() {
  const [busy,setBusy]=useState(false), [message,setMessage]=useState(""), [error,setError]=useState("");
  async function disable(){
    setBusy(true);setError("");
    try { const {recipient_id,token}=notificationLink(); await api.post("/api/notifications/unsubscribe",{recipient_id,token});setMessage("This address has been unsubscribed. Pending notifications to it will be skipped.");window.history.replaceState(null,"",window.location.pathname); }
    catch(e){setError(errorText(e));}finally{setBusy(false);}
  }
  return <div className="auth-screen"><section className="auth-card"><h1>DevPilot notifications</h1><p>Confirm that you want to stop notifications to this address.</p>{error&&<div role="alert" className="error-banner">{error}</div>}{message?<p role="status">{message}</p>:<button className="btn primary" disabled={busy} onClick={disable}>{busy?"Unsubscribing...":"Unsubscribe this address"}</button>}<p><a href="/">Return to DevPilot</a></p></section></div>;
}

export default function NotificationSettings(){
  const [prefs,setPrefs]=useState(null),[recipients,setRecipients]=useState([]),[history,setHistory]=useState({items:[],total:0}),[page,setPage]=useState(1),[email,setEmail]=useState(""),[loading,setLoading]=useState(true),[busy,setBusy]=useState(false),[error,setError]=useState(""),[success,setSuccess]=useState("");
  const [verifyLink,setVerifyLink]=useState(()=>notificationLink().action==="verify"?notificationLink():null);
  const refresh = useCallback(async()=>{
    setLoading(true);
    try {const [p,r,h]=await Promise.all([api.get("/api/notifications/preferences"),api.get("/api/notifications/recipients"),api.get(`/api/notifications/history?page=${page}`)]);setPrefs(p.data);setRecipients(r.data);setHistory(h.data);setError("");}
    catch(e){setError(errorText(e));}finally{setLoading(false);}
  },[page]);
  useEffect(()=>{refresh();},[refresh]);
  async function act(operation,message){
    setBusy(true);setError("");setSuccess("");
    try {await operation();setSuccess(message);await refresh();}catch(e){setError(errorText(e));}finally{setBusy(false);}
  }
  async function save(e){e.preventDefault();await act(()=>api.put("/api/notifications/preferences",{enabled:prefs.enabled,event_types:prefs.event_types,response_time_threshold_ms:Number(prefs.response_time_threshold_ms),cooldown_minutes:Number(prefs.cooldown_minutes)}),"Notification preferences saved.");}
  function toggle(kind){setPrefs(p=>({...p,event_types:p.event_types.includes(kind)?p.event_types.filter(x=>x!==kind):[...p.event_types,kind]}));}
  async function verify(){await act(async()=>{await api.post("/api/notifications/verify",{recipient_id:verifyLink.recipient_id,token:verifyLink.token});setVerifyLink(null);window.history.replaceState(null,"",window.location.pathname);},"Recipient verified. Normal notifications can now be sent to this address.");}
  return <section className="card panel notification-settings" aria-labelledby="notification-heading">
    <div className="notification-heading"><div><h2 id="notification-heading"><Bell size={19}/> Email notifications</h2><p className="muted">Choose the transitions that matter. Delivery runs in a durable background queue.</p></div><button className="btn secondary" disabled={loading||busy} onClick={refresh}><RefreshCw size={14}/>Refresh</button></div>
    {error&&<div role="alert" className="error-banner">{error}</div>}{success&&<div role="status" className="notice">{success}</div>}
    {loading&&!prefs?<p role="status">Loading notification settings...</p>:!prefs?<button className="btn secondary" onClick={refresh}>Retry loading</button>:<>
      {prefs.public_demo&&<div className="notice">Read-only preview. The public demo never queues or sends email, requests verification or changes notification settings. No email provider account is required.</div>}
      {!prefs.available&&!prefs.public_demo&&<div className="notice">{prefs.availability_message}. You can prepare preferences; verification and test delivery require operator configuration.</div>}
      {verifyLink&&!prefs.public_demo&&<div className="notice"><p>A recipient verification link is ready. Confirm while signed into the account that requested it.</p><button className="btn primary" disabled={busy} onClick={verify}>Confirm recipient verification</button></div>}
      <form onSubmit={save}><fieldset disabled={busy||prefs.public_demo}>
        <label className="notification-switch"><input type="checkbox" checked={prefs.enabled} onChange={e=>setPrefs({...prefs,enabled:e.target.checked})}/><span>Enable email notifications for my account</span></label>
        <div className="notification-event-grid">{prefs.event_options.map(kind=><label className="notification-switch" key={kind}><input type="checkbox" checked={prefs.event_types.includes(kind)} onChange={()=>toggle(kind)}/><span>{labels[kind]}</span></label>)}</div>
        <div className="notification-input-grid"><label>Response-time threshold (ms)<input type="number" required min="100" max="120000" value={prefs.response_time_threshold_ms} onChange={e=>setPrefs({...prefs,response_time_threshold_ms:e.target.value})}/></label><label>Per-event cooldown (minutes)<input type="number" required min="0" max="1440" value={prefs.cooldown_minutes} onChange={e=>setPrefs({...prefs,cooldown_minutes:e.target.value})}/></label></div>
        <p className="muted">Downtime and its incident share one alert. Automatic recovery and its resolution also share one alert. The first enabled matching event switch is used.</p>
        <div className="notification-actions"><button className="btn primary" type="submit">Save preferences</button><button className="btn secondary" type="button" onClick={()=>act(()=>api.post("/api/notifications/disable"),"Notifications disabled. Pending normal alerts will be skipped.")}>Disable notifications</button><button className="btn secondary" type="button" disabled={!prefs.available||!prefs.enabled||!recipients.some(r=>r.verified)} onClick={()=>act(()=>api.post("/api/notifications/test"),"Test notification queued. Refresh history to see delivery progress.")}>Queue test email</button></div>
      </fieldset></form>
      <div className="notification-subsection"><h3><Mail size={16}/> Recipients</h3><p className="muted">Up to five addresses. Only verified recipients receive normal alerts. Verification links expire after 30 minutes.</p>
        <form className="notification-add" onSubmit={e=>{e.preventDefault();act(async()=>{await api.post("/api/notifications/recipients",{email});setEmail("");},"Recipient added. Request verification to confirm this address.");}}><label>Email address<input type="email" required maxLength="255" value={email} onChange={e=>setEmail(e.target.value)} disabled={busy||prefs.public_demo} placeholder="alerts@your-domain.com"/></label><button className="btn secondary" disabled={busy||prefs.public_demo||recipients.length>=5}>Add recipient</button></form>
        {!recipients.length?<p className="muted">{prefs.public_demo?"Demo preview: recipients are disabled.":"No recipients yet. Add an address to get started."}</p>:<ul className="notification-recipients">{recipients.map(r=><li key={r.id}><div><strong>{r.email}</strong><span className={`pill ${r.verified?"success":""}`}>{r.verified?"Verified":"Unverified"}</span>{!r.verified&&r.verification_expires_at&&<small>Last verification link expires {new Date(r.verification_expires_at).toLocaleString()}</small>}</div><div className="notification-actions">{!r.verified&&<button className="btn secondary" disabled={busy||!prefs.available||prefs.public_demo} onClick={()=>act(()=>api.post(`/api/notifications/recipients/${r.id}/verify`),"Verification queued. Check the recipient inbox and notification history.")}>Send verification</button>}<button className="btn secondary" disabled={busy||prefs.public_demo} onClick={()=>act(()=>api.delete(`/api/notifications/recipients/${r.id}`),"Recipient removed; pending delivery will be skipped.")}>Remove</button></div></li>)}</ul>}
      </div>
      <div className="notification-subsection"><h3>Delivery history</h3><p className="muted">Sent means accepted by the email provider; it does not prove inbox delivery. Free hosting sleep can delay monitoring and email.</p>
        {!history.items.length?<p className="muted">No notification deliveries yet.</p>:<div className="table-wrap"><table><thead><tr><th>Event / time</th><th>Recipient</th><th>Status</th><th>Attempts</th><th>Details</th></tr></thead><tbody>{history.items.map(item=><tr key={item.id}><td>{labels[item.event_type]||item.event_type}<small className="notification-date">{new Date(item.created_at).toLocaleString()}</small></td><td>{item.recipient}</td><td><span className={`pill ${item.state==="sent"?"success":""}`}>{item.state}</span></td><td>{item.attempts}</td><td>{item.failure_reason||"?"}{item.next_retry_at&&<small className="notification-date">Next attempt {new Date(item.next_retry_at).toLocaleString()}</small>}{item.history.length>0&&<details><summary>Attempt history</summary>{item.history.map((a,i)=><p key={i}>#{a.attempt}: {a.state} {a.reason} ? {new Date(a.at).toLocaleString()}</p>)}</details>}</td></tr>)}</tbody></table></div>}
        <div className="notification-actions"><button className="btn secondary" disabled={page===1||loading} onClick={()=>setPage(p=>p-1)}>Previous</button><span>Page {page} ? {history.total} deliveries</span><button className="btn secondary" disabled={page*20>=history.total||loading} onClick={()=>setPage(p=>p+1)}>Next</button></div>
      </div>
    </>}
  </section>;
}
