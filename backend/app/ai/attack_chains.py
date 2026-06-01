from typing import Any


def _value(item: Any, key: str, default: Any = None) -> Any:
    if isinstance(item, dict):
        return item.get(key, default)
    return getattr(item, key, default)


def _text(item: Any, key: str) -> str:
    value = _value(item, key, "")
    return str(value or "")


def _float(item: Any, key: str) -> float:
    try:
        return float(_value(item, key, 0) or 0)
    except (TypeError, ValueError):
        return 0.0


def _collect_open_ports(findings: list, scan_results: list) -> set[str]:
    ports: set[str] = set()
    for result in scan_results:
        for port in _value(result, "open_ports", []) or []:
            if isinstance(port, dict):
                port = port.get("port")
            if port is not None:
                ports.add(str(port))
        for service in _value(result, "services", []) or []:
            port = _value(service, "port")
            if port is not None:
                ports.add(str(port))
    for finding in findings:
        port = _value(finding, "port")
        if port is not None:
            ports.add(str(port))
    return ports


def _chain(name: str, description: str, severity: str, risk_boost: int, components: list[str]) -> dict:
    return {
        "name": name,
        "description": description,
        "severity": severity,
        "risk_boost": risk_boost,
        "components": components,
    }


def detect_chains(findings: list, scan_results: list) -> list[dict]:
    if not findings and not scan_results:
        return []

    chains: list[dict] = []
    open_ports = _collect_open_ports(findings, scan_results)

    ssh_cve = any(
        "ssh" in _text(finding, "service").lower()
        and _float(finding, "cvss_score") > 5
        for finding in findings
    )
    if "22" in open_ports and ssh_cve:
        chains.append(_chain(
            "Remote Takeover",
            "Exposed SSH with a known vulnerability can allow remote server takeover.",
            "CRITICAL",
            25,
            ["open port 22", "ssh service CVE"],
        ))

    sql_finding = any("sql" in _text(finding, "description").lower() for finding in findings)
    database_ports = {"3306", "5432", "1433"}
    if sql_finding and open_ports.intersection(database_ports):
        chains.append(_chain(
            "Database Breach",
            "SQL injection combined with an exposed database port increases data breach likelihood.",
            "CRITICAL",
            30,
            ["SQL injection", "database port exposed"],
        ))

    weak_ssl = any(
        "ssl" in _text(finding, "service").lower()
        and _text(finding, "severity").upper() in {"CRITICAL", "HIGH"}
        for finding in findings
    )
    login_or_auth = any(
        "login" in _text(finding, "description").lower()
        or "auth" in _text(finding, "description").lower()
        for finding in findings
    )
    if weak_ssl and login_or_auth:
        chains.append(_chain(
            "Credential Theft",
            "Login or authentication workflows exposed over weak encryption can leak credentials.",
            "HIGH",
            20,
            ["weak SSL/TLS", "login or authentication surface"],
        ))

    rce = any(
        "rce" in _text(finding, "description").lower()
        or "remote code" in _text(finding, "description").lower()
        for finding in findings
    )
    admin = any("admin" in _text(finding, "description").lower() for finding in findings)
    if rce and admin:
        chains.append(_chain(
            "Full Compromise",
            "Remote code execution with admin access can lead to full system compromise.",
            "CRITICAL",
            35,
            ["remote code execution", "admin panel"],
        ))

    traversal = any(
        "traversal" in _text(finding, "description").lower()
        or "directory listing" in _text(finding, "description").lower()
        for finding in findings
    )
    if traversal:
        chains.append(_chain(
            "Data Exfiltration",
            "Path traversal or directory listing issues can expose sensitive files.",
            "HIGH",
            20,
            ["directory traversal", "sensitive file exposure"],
        ))

    return chains
