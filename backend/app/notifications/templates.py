"""Fixed, escaped HTML and text templates; no user HTML, logs or target URLs."""
import json
from html import escape
from urllib.parse import urlencode
from app.notifications.service import token_for, aware

TITLES = {
    "service_down": ("Critical service downtime", "#ef6674"),
    "service_recovered": ("Service recovered", "#32d399"),
    "high_latency": ("High response time", "#f6bd4b"),
    "incident_created": ("Incident created", "#ef6674"),
    "incident_resolved": ("Incident resolved", "#32d399"),
    "deployment_failed": ("Deployment failed", "#ef6674"),
    "performance_regression": ("Possible release performance regression", "#f6bd4b"),
    "verification": ("Verify your notification address", "#a78bfa"),
    "test": ("Notification test", "#a78bfa"),
}


def render_email(event, recipient):
    context = json.loads(event.context_json)
    title, color = TITLES[event.event_type]
    stamp = aware(event.created_at).isoformat()
    base = context["dashboard_url"]
    dashboard = base
    unsubscribe = base + "#" + urlencode({"notification_action":"unsubscribe", "recipient":recipient.id,
                                           "token":token_for(recipient, "unsubscribe")})
    if event.event_type == "verification":
        dashboard = base + "#" + urlencode({"notification_action":"verify", "recipient":recipient.id,
                                             "token":token_for(recipient, "verify")})
        message = "Confirm this address within 30 minutes. Sign in to your DevPilot account, then confirm. If you did not request this, ignore this message."
        action = "Verify recipient"
    elif event.event_type == "performance_regression":
        message = "Health changes coincided with a release. Correlation does not prove that the release caused the issue."
        action = "Open DevPilot"
    else:
        message = "A monitored state transition was recorded. Open your workspace for the latest observation."
        action = "Open DevPilot"
    name = context["service_name"]
    reference = context["incident_ref"] or "Not applicable"
    status = context["status"] or event.event_type
    text = f"DevPilot ? {title}\n{name}\nStatus: {status}\nIncident: {reference}\nRecorded: {stamp}\n{message}\n{action}: {dashboard}\nDisable notifications: {unsubscribe}\nMonitoring and delivery may pause while free hosting sleeps."
    html = f"""<!doctype html><html><head><meta name="viewport" content="width=device-width, initial-scale=1"></head>
    <body style="margin:0;background:#080b12;color:#eef1f8;font-family:Arial,sans-serif">
    <table role="presentation" style="width:100%;padding:20px"><tr><td align="center">
    <table role="presentation" style="width:100%;max-width:560px;background:#111925;border-radius:12px"><tr><td style="padding:28px">
    <p style="color:#a78bfa;font-weight:bold;letter-spacing:2px">DEVPILOT</p>
    <h1 style="font-size:24px;color:{color}">{escape(title)}</h1><h2 style="font-size:18px">{escape(name)}</h2>
    <p>Status: {escape(status)}<br>Incident: {escape(reference)}<br>Recorded: {escape(stamp)}</p>
    <p style="line-height:1.6">{escape(message)}</p>
    <p><a href="{escape(dashboard, quote=True)}" style="display:inline-block;padding:12px 18px;background:#7c3aed;color:white;border-radius:7px">{escape(action)}</a></p>
    <p style="font-size:12px;color:#aab5c7">Monitoring and delivery may pause while free hosting sleeps.</p>
    <p><a href="{escape(unsubscribe, quote=True)}" style="font-size:12px;color:#aab5c7">Disable notifications</a></p>
    </td></tr></table></td></tr></table></body></html>"""
    return {"subject": f"DevPilot: {title}", "text": text, "html": html}
