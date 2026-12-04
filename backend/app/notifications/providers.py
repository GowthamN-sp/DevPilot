"""HTTPS-only provider adapter with stable idempotency and safe errors."""
from typing import Protocol
import asyncio
import httpx
from app.core.config import settings


class DeliveryError(Exception):
    def __init__(self, reason, *, permanent=False, retry_after=0):
        super().__init__(reason)
        self.permanent = permanent
        self.retry_after = retry_after


class EmailProvider(Protocol):
    async def send(self, *, sender, reply_to, recipient, content, idempotency_key) -> str: ...


class ResendProvider:
    async def send(self, *, sender, reply_to, recipient, content, idempotency_key):
        payload = {"from": f"DevPilot <{sender}>", "to": [recipient], **content}
        if reply_to:
            payload["reply_to"] = reply_to
        try:
            async with httpx.AsyncClient(timeout=settings.notification_provider_timeout_seconds,
                                         trust_env=False, follow_redirects=False) as client:
                async with asyncio.timeout(settings.notification_provider_timeout_seconds):
                    response = await client.post("https://api.resend.com/emails", json=payload,
                        headers={"Authorization": f"Bearer {settings.resend_api_key}",
                                 "Idempotency-Key": idempotency_key})
        except (httpx.RequestError, TimeoutError):
            raise DeliveryError("Email provider timeout or connection failure") from None
        if response.status_code >= 300:
            retry_after = 0
            try:
                retry_after = min(3600, max(0, int(response.headers.get("retry-after", "0"))))
            except ValueError:
                pass
            # Only inspect the fixed error code for idempotency classification.
            name = ""
            if response.status_code == 409:
                try: name = response.json().get("name", "")
                except Exception: pass
            transient = response.status_code in {408, 425, 429} or response.status_code >= 500 or (response.status_code == 409 and name == "concurrent_idempotent_requests")
            raise DeliveryError(f"Email provider rejected request (HTTP {response.status_code})",
                                permanent=not transient, retry_after=retry_after)
        try:
            identifier = response.json()["id"]
            if not isinstance(identifier, str) or len(identifier) > 100:
                raise ValueError()
            return identifier
        except Exception:
            raise DeliveryError("Email provider returned an invalid response") from None


def get_provider() -> EmailProvider:
    if settings.email_provider != "resend":
        raise DeliveryError("Unsupported email provider", permanent=True)
    return ResendProvider()
