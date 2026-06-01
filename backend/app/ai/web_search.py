from urllib.parse import quote_plus

import httpx


def _fallback_result(query: str) -> list[dict]:
    encoded = quote_plus(query)
    return [{
        "title": f"NVD search for {query}",
        "url": f"https://nvd.nist.gov/vuln/search/results?query={encoded}",
        "snippet": "DuckDuckGo search was unavailable or returned no direct results. Review matching NVD vulnerability records.",
    }]


def _collect_related_topics(topics: list, results: list[dict]) -> None:
    for topic in topics:
        if len(results) >= 5:
            return
        if "Topics" in topic:
            _collect_related_topics(topic.get("Topics") or [], results)
            continue
        text = str(topic.get("Text") or "").strip()
        url = str(topic.get("FirstURL") or "").strip()
        if text and url:
            title = text.split(" - ", 1)[0][:120]
            results.append({"title": title, "url": url, "snippet": text})


async def search_vulnerability(query: str) -> list[dict]:
    cleaned = query.strip()
    if not cleaned:
        return _fallback_result("vulnerability")

    url = f"https://api.duckduckgo.com/?q={quote_plus(cleaned)}&format=json&no_html=1"

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(url)
            response.raise_for_status()
            data = response.json()

        results: list[dict] = []
        abstract = str(data.get("AbstractText") or "").strip()
        abstract_url = str(data.get("AbstractURL") or "").strip()
        heading = str(data.get("Heading") or cleaned).strip()

        if abstract and abstract_url:
            results.append({"title": heading, "url": abstract_url, "snippet": abstract})

        _collect_related_topics(data.get("RelatedTopics") or [], results)

        if results:
            return results[:5]
    except Exception:
        pass

    return _fallback_result(cleaned)


ONION_SEARCH_ENGINES = [
    "http://juhanurmihxlp77nkq76byazcldy2hlmovfu2epvl5ankdibsot4csyd.onion/search/?q=",
]

async def search_dark_web(query: str) -> list[dict]:
    """Search dark web indexes + Tor hidden services for threat intel."""
    from app.config import settings
    results = []
    cleaned = query.strip()
    if not cleaned:
        return results

    # 1. Ahmia .onion search via Tor
    if settings.ai_tor_enabled:
        try:
            from app.ai.research_client import fetch_url
            ahmia_url = f"http://juhanurmihxlp77nkq76byazcldy2hlmovfu2epvl5ankdibsot4csyd.onion/search/?q={quote_plus(cleaned)}"
            result = await fetch_url(ahmia_url)
            if result.get("ok") and result.get("snippet"):
                results.append({
                    "title": f"Ahmia .onion — {cleaned}",
                    "url": ahmia_url,
                    "snippet": result["snippet"][:500],
                    "source": "tor_ahmia"
                })
        except Exception:
            pass

    # 2. DarkSearch clearnet index
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                f"https://darksearch.io/api/search?query={quote_plus(cleaned)}",
                headers={"User-Agent": "VulnRadar-Agent/1.0"}
            )
            if resp.status_code == 200:
                data = resp.json()
                for item in (data.get("data") or [])[:3]:
                    results.append({
                        "title": item.get("title", cleaned),
                        "url": item.get("link", ""),
                        "snippet": item.get("description", "")[:400],
                        "source": "darksearch_index"
                    })
    except Exception:
        pass

    # 3. Fallback to standard NVD/DDG
    if not results:
        results = await search_vulnerability(query)
        for r in results:
            r["source"] = "clearweb_fallback"

    return results[:5]
