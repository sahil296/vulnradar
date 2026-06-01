from urllib.parse import urlparse

import httpx
from bs4 import BeautifulSoup

from app.config import settings
from app.services.agent_policy import redact_sensitive

MAX_RESEARCH_BYTES = 120000


def _route_for_url(url: str) -> str:
    host = urlparse(url).hostname or ""
    if host.endswith(".onion"):
        return "tor"
    return "direct"


def _text_from_html(content: bytes) -> str:
    soup = BeautifulSoup(content, "html.parser")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    return " ".join(soup.get_text(" ").split())


async def fetch_url(url: str) -> dict:
    if not settings.ai_research_enabled:
        return {"url": url, "route": "disabled", "ok": False, "snippet": "Research is disabled."}

    route = _route_for_url(url)
    if route == "tor" and not settings.ai_tor_enabled:
        return {"url": url, "route": "tor", "ok": False, "snippet": "Tor research is disabled."}

    proxies = settings.tor_socks_proxy if route == "tor" else None
    try:
        async with httpx.AsyncClient(proxy=proxies, timeout=15.0, follow_redirects=True) as client:
            response = await client.get(url, headers={"User-Agent": "VulnRadar-Agent/1.0"})
            content = response.content[:MAX_RESEARCH_BYTES]
            content_type = response.headers.get("content-type", "")
    except Exception as exc:
        return {"url": url, "route": route, "ok": False, "snippet": f"Fetch failed: {exc}"}

    if "text/html" in content_type:
        snippet = _text_from_html(content)
    else:
        snippet = content.decode("utf-8", errors="ignore")

    return {
        "url": str(response.url),
        "route": route,
        "ok": response.is_success,
        "status_code": response.status_code,
        "content_type": content_type,
        "snippet": redact_sensitive(snippet, max_bytes=4000),
    }


async def tor_status() -> str:
    if not settings.ai_tor_enabled:
        return "disabled"
    try:
        async with httpx.AsyncClient(proxy=settings.tor_socks_proxy, timeout=5.0) as client:
            response = await client.get("https://check.torproject.org/api/ip")
            return "ready" if response.status_code == 200 else "unavailable"
    except Exception:
        return "unavailable"
