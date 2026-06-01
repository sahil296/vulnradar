from typing import Dict


def _clamp(score: float) -> int:
    return int(round(max(0, min(100, score))))


def compute(
    cvss: float = 0.0,
    exploited: bool = False,
    exploit_available: bool = False,
    severity: str = "",
    kev_listed: bool = False,
) -> tuple[int, str]:
    score = 0.0
    parts: list[str] = []

    cvss_value = float(cvss or 0)
    cvss_points = cvss_value * 5.1
    score += cvss_points
    parts.append(f"CVSS {cvss_value:g} (+{int(round(cvss_points))}pts)")

    if exploited:
        score += 30
        parts.append("Active exploit (+30pts)")

    if kev_listed:
        score += 15
        parts.append("KEV listed (+15pts)")

    if exploit_available:
        score += 10
        parts.append("Public exploit (+10pts)")

    severity_bonus = {"CRITICAL": 10, "HIGH": 7, "MEDIUM": 3, "LOW": 0}
    bonus = severity_bonus.get(str(severity or "").upper(), 0)
    if bonus:
        score += bonus
        parts.append(f"{str(severity).upper()} severity (+{bonus}pts)")

    final_score = _clamp(score)
    parts.append(f"Total: {final_score}/100")
    return final_score, " | ".join(parts)

def calculate_risk_score(cve: Dict) -> float:
    score, _ = compute(
        cvss=cve.get("cvss_score") or 0,
        exploited=bool(cve.get("actively_exploited")),
        exploit_available=bool(cve.get("exploit_available")),
        severity=cve.get("severity", ""),
        kev_listed=bool(cve.get("kev_listed")),
    )
    return float(score)

def calculate_composite_score(findings: list) -> tuple:
    if not findings:
        return "NONE", "0"

    scores = [f.get("risk_score", 0) for f in findings if f.get("risk_score")]
    if not scores:
        return "NONE", "0"

    avg = sum(scores) / len(scores)
    max_score = max(scores)
    composite = max(0, min(100, round((avg * 0.4) + (max_score * 0.6), 1)))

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
