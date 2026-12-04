"""Conservative redaction for local container output and historical error text."""
import re


def redact_text(value: str) -> str:
    value = re.sub(r"(?i)\b(?:postgres(?:ql)?(?:\+psycopg)?://)\S+", "[REDACTED DATABASE URL]", value)
    value = re.sub(r"(?i)(https?://)[^\s/@]+:[^\s/@]+@", r"\1[REDACTED]@", value)
    value = re.sub(r"(?i)(bearer\s+)\S+", r"\1[REDACTED]", value)
    value = re.sub(r"(?i)((?:password|passwd|secret|api[_-]?key|token|authorization)\s*[\"']?\s*[:=]\s*[\"']?)[^\s\"'&,}]+", r"\1[REDACTED]", value)
    return re.sub(r"\b(?:gh[pousr]_[A-Za-z0-9_]+|github_pat_[A-Za-z0-9_]+)\b", "[REDACTED]", value)
