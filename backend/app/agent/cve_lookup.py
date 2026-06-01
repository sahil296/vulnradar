import asyncio
import logging
import time
from typing import Dict, List

import httpx

from app.config import settings

logger = logging.getLogger("vulnradar.cve")
_cache: dict[str, dict] = {}


def _cache_key(search_term: str, limit: int) -> str:
    return f"{search_term.lower().strip()}:{limit}"


def _get_cached(key: str):
    entry = _cache.get(key)
    if not entry:
        return None
    if entry["expires"] < time.time():
        _cache.pop(key, None)
        return None
    return entry["data"]


def _set_cached(key: str, data: list[dict]) -> None:
    if len(_cache) >= settings.cve_cache_max:
        oldest_key = min(_cache, key=lambda item: _cache[item]["expires"])
        _cache.pop(oldest_key, None)
    _cache[key] = {
        "data": data,
        "expires": time.time() + settings.cve_cache_ttl,
    }


def _parse_cves(data: dict) -> list[dict]:
    cves = []
    for vuln in data.get("vulnerabilities", []):
        cve = vuln.get("cve", {})
        cve_id = cve.get("id", "")
        descriptions = cve.get("descriptions", [])
        description = next((d["value"] for d in descriptions if d.get("lang") == "en"), "No description")

        metrics = cve.get("metrics", {})
        cvss_score = None
        severity = "UNKNOWN"

        for metric_key in ["cvssMetricV31", "cvssMetricV30", "cvssMetricV2"]:
            if metric_key in metrics and metrics[metric_key]:
                metric = metrics[metric_key][0]
                cvss_data = metric.get("cvssData", {})
                cvss_score = cvss_data.get("baseScore")
                severity = cvss_data.get("baseSeverity", metric.get("baseSeverity", "UNKNOWN"))
                break

        cves.append({
            "cve_id": cve_id,
            "cvss_score": cvss_score,
            "severity": str(severity).upper(),
            "description": description[:500],
        })
    return cves


async def lookup_cves(search_term: str, limit: int = 5) -> List[Dict]:
    if not search_term or len(search_term) < 3:
        return []

    key = _cache_key(search_term, limit)
    cached = _get_cached(key)
    if cached is not None:
        logger.info("CVE lookup cache hit: %s", search_term)
        return cached

    logger.info("CVE lookup cache miss: %s", search_term)

    for attempt in range(2):
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.get(
                    settings.nvd_api_base,
                    params={"keywordSearch": search_term, "resultsPerPage": limit}
                )
                if resp.status_code == 429:
                    logger.warning("NVD rate limited lookup for %s with status 429", search_term)
                    if attempt == 0:
                        await asyncio.sleep(6)
                        continue
                    return []
                if resp.status_code != 200:
                    logger.warning("NVD lookup failed for %s with status %s", search_term, resp.status_code)
                    return []

                cves = _parse_cves(resp.json())
                _set_cached(key, cves)
                return cves
        except Exception as exc:
            logger.warning("NVD lookup error for %s: %s", search_term, exc)
            return []

    return []
