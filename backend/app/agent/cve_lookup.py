import httpx
from typing import List, Dict
from app.config import settings

async def lookup_cves(search_term: str, limit: int = 5) -> List[Dict]:
    if not search_term or len(search_term) < 3:
        return []

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(
                settings.nvd_api_base,
                params={"keywordSearch": search_term, "resultsPerPage": limit}
            )
            if resp.status_code != 200:
                return []

            data = resp.json()
            cves = []

            for vuln in data.get("vulnerabilities", []):
                cve = vuln.get("cve", {})
                cve_id = cve.get("id", "")
                descriptions = cve.get("descriptions", [])
                description = next((d["value"] for d in descriptions if d["lang"] == "en"), "No description")

                metrics = cve.get("metrics", {})
                cvss_score = None
                severity = "UNKNOWN"

                for metric_key in ["cvssMetricV31", "cvssMetricV30", "cvssMetricV2"]:
                    if metric_key in metrics and metrics[metric_key]:
                        m = metrics[metric_key][0]
                        cvss_data = m.get("cvssData", {})
                        cvss_score = cvss_data.get("baseScore")
                        severity = cvss_data.get("baseSeverity", m.get("baseSeverity", "UNKNOWN"))
                        break

                cves.append({
                    "cve_id": cve_id,
                    "cvss_score": cvss_score,
                    "severity": severity.upper(),
                    "description": description[:500]
                })

            return cves

    except Exception:
        return []