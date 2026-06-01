from typing import List, Dict
from app.agent.fingerprint import extract_services
from app.agent.cve_lookup import lookup_cves
from app.agent.exploit_check import check_exploits
from app.agent.risk_scorer import calculate_composite_score, compute
from app.agent.report_generator import generate_remediation

async def run_agent(scan_results: List[Dict]) -> tuple:
    services = extract_services(scan_results)
    all_findings = []

    for service in services:
        search_term = service.get("search_term", "")
        cves = await lookup_cves(search_term)
        enriched_cves = await check_exploits(cves)

        for cve in enriched_cves:
            risk_score, score_explanation = compute(
                cvss=cve.get("cvss_score") or 0,
                exploited=bool(cve.get("actively_exploited")),
                exploit_available=bool(cve.get("exploit_available")),
                severity=cve.get("severity", ""),
                kev_listed=bool(cve.get("kev_listed")),
            )
            remediation, patch_url = generate_remediation(cve, service.get("name", ""))

            all_findings.append({
                "service": f"{service['name']} {service['version']}".strip(),
                "port": service.get("port"),
                "cve_id": cve.get("cve_id"),
                "cvss_score": cve.get("cvss_score"),
                "severity": cve.get("severity"),
                "description": cve.get("description"),
                "actively_exploited": cve.get("actively_exploited", False),
                "exploit_available": cve.get("exploit_available", False),
                "exploit_url": cve.get("exploit_url"),
                "risk_score": risk_score,
                "score_explanation": score_explanation,
                "remediation": remediation,
                "patch_url": patch_url,
                "scanner_source": service.get("source")
            })

        for result in scan_results:
            scanner = result.get("scanner", "")
            raw_findings = result.get("findings", []) + result.get("issues", [])
            for finding in raw_findings:
                if finding.get("severity") in ["CRITICAL", "HIGH"]:
                    all_findings.append({
                        "service": finding.get("type", scanner),
                        "port": None,
                        "cve_id": None,
                        "cvss_score": None,
                        "severity": finding.get("severity"),
                        "description": finding.get("detail"),
                        "actively_exploited": False,
                        "exploit_available": False,
                        "exploit_url": None,
                        "risk_score": 70.0 if finding["severity"] == "HIGH" else 90.0,
                        "score_explanation": f"Scanner severity {finding.get('severity')} | Total: {70 if finding['severity'] == 'HIGH' else 90}/100",
                        "remediation": finding.get("detail"),
                        "patch_url": None,
                        "scanner_source": scanner
                    })

    overall_risk, composite_score = calculate_composite_score(all_findings)
    return all_findings, overall_risk, composite_score
