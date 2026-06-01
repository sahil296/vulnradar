import fnmatch
import ipaddress
import re
from dataclasses import dataclass
from urllib.parse import urlparse

@dataclass(frozen=True)
class PolicyDecision:
    allowed: bool
    reason: str
    route: str = "direct"

    def as_dict(self) -> dict:
        return {"allowed": self.allowed, "reason": self.reason, "route": self.route}

def extract_host(value: str | None) -> str:
    if not value:
        return ""
    text = value.strip()
    parsed = urlparse(text if "://" in text else f"//{text}", scheme="http")
    host = parsed.hostname or text.split("/", 1)[0].split(":", 1)[0]
    return host.strip().lower().rstrip(".")

def target_allowed(target: str | None, in_scope: list[str], exclusions: list[str]) -> PolicyDecision:
    host = extract_host(target)
    if not host:
        return PolicyDecision(True, "No network target detected.")

    for pattern in exclusions or []:
        if _host_matches(host, pattern):
            return PolicyDecision(False, f"Target '{host}' is excluded and out-of-scope.")

    if not in_scope:
        return PolicyDecision(False, "No active scope policy allows this network target.")

    for pattern in in_scope:
        if _host_matches(host, pattern):
            return PolicyDecision(True, "Target is in approved scope.")

    return PolicyDecision(False, f"Target '{host}' is out-of-scope.")

def command_is_safe(command: str) -> PolicyDecision:
    lowered = command.lower()
    blocked_patterns = [
        r"/etc/shadow\b",
        r"/etc/passwd\b",
        r"\b\.ssh\b",
        r"\baws_access_key_id\b",
        r"\bcredential(s)?\b",
        r"\bpassword\b",
        r"\brm\s+-rf\s+/",
        r"\bmkfs\b",
        r"\bdd\s+if=",
        r"\bnc\s+.*-e\b",
        r"\bbash\s+-i\b",
        r"/dev/tcp/",
        r"\bpowershell\b.*encodedcommand",
    ]
    if any(re.search(pattern, lowered) for pattern in blocked_patterns):
        return PolicyDecision(False, "Command is blocked by the safety policy.")
    return PolicyDecision(True, "Command passed safety policy checks.")

def install_command_is_safe(command: str) -> PolicyDecision:
    lowered = command.lower()
    if "|" in command or re.search(r"\b(curl|wget)\b.*\b(sh|bash|python|perl|ruby)\b", lowered):
        return PolicyDecision(False, "Piped or remote script installers are blocked.")
    allowed_prefixes = (
        "apt-get update && apt-get install -y --no-install-recommends ",
        "apt-get install -y --no-install-recommends ",
        "apt install -y ",
        "pip install ",
        "python -m pip install ",
    )
    if lowered.startswith(allowed_prefixes):
        return PolicyDecision(True, "Install command is restricted to approved package managers.")
    return PolicyDecision(False, "Install command is not on the approved allowlist.")

def redact_sensitive(text: str | None, max_bytes: int = 20000) -> str:
    if not text:
        return ""
    redacted = text[:max_bytes]
    redacted = re.sub(r"(?i)(authorization:\s*bearer\s+)[^\s]+", r"\1[REDACTED]", redacted)
    redacted = re.sub(r"(?i)(password\s*[=:]\s*)[^\s]+", r"\1[REDACTED]", redacted)
    redacted = re.sub(r"(?i)(api[_-]?key\s*[=:]\s*)[^\s]+", r"\1[REDACTED]", redacted)
    redacted = re.sub(r"(?i)(token\s*[=:]\s*)[^\s]+", r"\1[REDACTED]", redacted)
    return redacted


def _host_matches(host: str, pattern: str) -> bool:
    candidate = (pattern or "").strip().lower()
    if not candidate:
        return False

    if "://" in candidate:
        candidate = extract_host(candidate)

    try:
        if "/" in candidate:
            return ipaddress.ip_address(host) in ipaddress.ip_network(candidate, strict=False)
        ipaddress.ip_address(candidate)
        return host == candidate
    except ValueError:
        pass

    if candidate.startswith("*."):
        suffix = candidate[1:]
        return host.endswith(suffix) and host != candidate[2:]
    return host == candidate or fnmatch.fnmatch(host, candidate)
