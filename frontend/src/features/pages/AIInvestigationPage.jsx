import { Sparkles } from "lucide-react";

export default function AIInvestigationPage() {
  return (
    <section className="card panel ai-panel">
      <div className="ai-orb"><Sparkles size={28} /></div>
      <h2>AI investigation is an upcoming integration</h2>
      <p className="muted">DevPilot currently presents incident evidence without sending logs or secrets to an AI provider. An external AI provider can be added in a later phase.</p>
      <div className="ai-evidence">
        <b>Available evidence today</b>
        <span>✓ Health-check history</span>
        <span>✓ HTTP status and response time</span>
        <span>✓ Incident details and timestamps</span>
        <span>✓ Local demo container logs</span>
      </div>
    </section>
  );
}
