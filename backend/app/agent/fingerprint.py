import re
from typing import List, Dict

def extract_services(scan_results: List[Dict]) -> List[Dict]:
    services = []

    for result in scan_results:
        scanner = result.get("scanner", "")

        if scanner == "network":
            for svc in result.get("services", []):
                name = svc.get("service", "").strip()
                version = svc.get("version", "").strip()
                if name:
                    services.append({
                        "name": name,
                        "version": version,
                        "port": svc.get("port"),
                        "source": "nmap",
                        "search_term": f"{name} {version}".strip()
                    })

        elif scanner == "web":
            for finding in result.get("findings", []):
                detail = finding.get("detail", "")
                version_match = re.search(r"(Apache|nginx|IIS|PHP|WordPress|Drupal|jQuery)[/ ]?([\d.]+)?", detail, re.IGNORECASE)
                if version_match:
                    name = version_match.group(1)
                    version = version_match.group(2) or ""
                    services.append({
                        "name": name,
                        "version": version,
                        "port": "80/443",
                        "source": "nikto",
                        "search_term": f"{name} {version}".strip()
                    })

        elif scanner == "ssl":
            for issue in result.get("issues", []):
                if issue.get("severity") in ["CRITICAL", "HIGH"]:
                    services.append({
                        "name": "SSL/TLS",
                        "version": issue.get("detail", ""),
                        "port": "443",
                        "source": "sslscan",
                        "search_term": issue.get("detail", "ssl vulnerability")
                    })

    return services