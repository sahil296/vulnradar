import asyncio

from app.ai.attack_chains import detect_chains
from app.ai.commentary import get_commentary


def test_attack_chain_ssh_takeover():
    findings = [{"service": "ssh", "port": "22", "cvss_score": 7.5, "description": "openssh"}]
    scan_results = [{"open_ports": ["22"]}]
    chains = detect_chains(findings, scan_results)
    assert any(c["name"] == "Remote Takeover" for c in chains)


def test_attack_chain_database_breach():
    findings = [{"description": "sql injection found", "service": "http"}]
    scan_results = [{"open_ports": ["3306"]}]
    chains = detect_chains(findings, scan_results)
    assert any(c["name"] == "Database Breach" for c in chains)


def test_attack_chain_empty():
    chains = detect_chains([], [])
    assert chains == []


def test_risk_boost_increases_score():
    chain = detect_chains(
        [{"service": "ssh", "port": "22", "cvss_score": 8.0, "description": "openssh cve"}],
        [{"open_ports": ["22"]}]
    )
    if chain:
        assert chain[0]["risk_boost"] > 0


def test_commentary_tool_start_nmap():
    result = asyncio.run(get_commentary("tool_start", {"tool": "nmap"}))
    assert len(result) > 10
    assert "nmap" in result.lower() or "network" in result.lower()


def test_commentary_cve_found():
    result = asyncio.run(get_commentary("cve_found", {"cve": "CVE-2021-41773", "cvss": 9.8}))
    assert "CVE-2021-41773" in result
