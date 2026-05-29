import pytest
from app.agent.risk_scorer import calculate_risk_score, calculate_composite_score
from app.agent.report_generator import generate_remediation
from app.agent.fingerprint import extract_services

def test_risk_score_critical():
    cve = {"cvss_score": 9.8, "severity": "CRITICAL", "actively_exploited": True, "exploit_available": True}
    score = calculate_risk_score(cve)
    assert score == 100.0

def test_risk_score_low():
    cve = {"cvss_score": 2.0, "severity": "LOW", "actively_exploited": False, "exploit_available": False}
    score = calculate_risk_score(cve)
    assert score < 30

def test_composite_score_empty():
    risk, score = calculate_composite_score([])
    assert risk == "NONE"

def test_composite_score_critical():
    findings = [{"risk_score": 95}, {"risk_score": 90}, {"risk_score": 85}]
    risk, score = calculate_composite_score(findings)
    assert risk == "CRITICAL"

def test_remediation_ssl():
    cve = {"cve_id": "CVE-2014-0160", "description": "Heartbleed openssl vulnerability", "cvss_score": 7.5}
    remediation, patch_url = generate_remediation(cve, "openssl")
    assert "OpenSSL" in remediation or "patch" in remediation.lower()
    assert patch_url is not None

def test_fingerprint_extracts_services():
    scan_results = [{
        "scanner": "network",
        "services": [{"port": "80", "service": "http", "version": "Apache 2.4.49"}],
        "open_ports": ["80"]
    }]
    services = extract_services(scan_results)
    assert len(services) > 0
    assert services[0]["name"] == "http"