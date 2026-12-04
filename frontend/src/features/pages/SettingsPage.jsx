import NotificationSettings from "../notifications/NotificationSettings";
import { LogOut } from "lucide-react";

export default function SettingsPage({ user, onLogout }) {
  return (
    <><section className="card panel">
      <h2>Account settings</h2>
      <p className="muted">Signed in as {user.email}</p>
      <div className="settings-row"><div><b>Authentication</b><small>JWT bearer session · password hashed with bcrypt</small></div><span className="pill success">Enabled</span></div>
      <div className="settings-row"><div><b>Monitoring interval</b><small>Configured by backend environment (default 30 seconds)</small></div><span className="pill">30 seconds</span></div>
      <button className="btn danger" onClick={onLogout}><LogOut size={15} /> Sign out</button>
    </section><NotificationSettings/></>
  );
}
