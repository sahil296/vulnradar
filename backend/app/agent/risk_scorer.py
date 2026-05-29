from typing import Dict

def calculate_risk_score(cve: Dict) -> float:
    score = 0.0

    cvss = cve.get("cvss_score") or 0
    score += cvss * 7

    if cve.get("actively_exploited"):
        score += 20

    if cve.get("exploit_available"):
        score += 10

    severity = cve.get("severity", "")
    severity_bonus = {"CRITICAL": 10, "HIGH": 7, "MEDIUM": 3, "LOW": 0}
    score += severity_bonus.get(severity, 0)

    return round(min(score, 100), 2)

def calculate_composite_score(findings: list) -> tuple:
    if not findings:
        return "NONE", "0"

    scores = [f.get("risk_score", 0) for f in findings if f.get("risk_score")]
    if not scores:
        return "NONE", "0"

    avg = sum(scores) / len(scores)
    max_score = max(scores)
    composite = round((avg * 0.4) + (max_score * 0.6), 1)

    if composite >= 80:
        risk_level = "CRITICAL"
    elif composite >= 60:
        risk_level = "HIGH"
    elif composite >= 40:
        risk_level = "MEDIUM"
    elif composite > 0:
        risk_level = "LOW"
    else:
        risk_level = "NONE"

    return risk_level, str(composite)