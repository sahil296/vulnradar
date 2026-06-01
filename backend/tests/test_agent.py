import pytest
from httpx import ASGITransport, AsyncClient
from unittest.mock import AsyncMock, patch

from app.agent import cve_lookup, risk_scorer
from app.agent.risk_scorer import calculate_risk_score, calculate_composite_score
from app.agent.report_generator import generate_remediation
from app.agent.fingerprint import extract_services
from app.main import _rate_limits, app
from app.models.scan import Scan, ScanStatus
from app.services.scan_service import run_scan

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


def test_risk_score_never_exceeds_100():
    score, _ = risk_scorer.compute(cvss=10.0, exploited=True, exploit_available=True, severity="CRITICAL", kev_listed=True)
    assert score <= 100


def test_risk_score_never_below_zero():
    score, _ = risk_scorer.compute(cvss=0.0, exploited=False, exploit_available=False, severity="LOW")
    assert score >= 0


def test_score_explanation_returned():
    score, explanation = risk_scorer.compute(cvss=9.8, exploited=True)
    assert score > 0
    assert isinstance(explanation, str) and len(explanation) > 0


@pytest.mark.asyncio
async def test_cve_cache_hit_on_second_call(monkeypatch):
    cve_lookup._cache.clear()
    calls = {"count": 0}

    class FakeResponse:
        status_code = 200

        def json(self):
            return {
                "vulnerabilities": [{
                    "cve": {
                        "id": "CVE-2024-0001",
                        "descriptions": [{"lang": "en", "value": "test vulnerability"}],
                        "metrics": {"cvssMetricV31": [{"cvssData": {"baseScore": 7.5, "baseSeverity": "HIGH"}}]},
                    }
                }]
            }

    class FakeClient:
        def __init__(self, timeout):
            self.timeout = timeout

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        async def get(self, *args, **kwargs):
            calls["count"] += 1
            return FakeResponse()

    monkeypatch.setattr(cve_lookup.httpx, "AsyncClient", FakeClient)

    first = await cve_lookup.lookup_cves("CVE-2024-0001")
    second = await cve_lookup.lookup_cves("CVE-2024-0001")

    assert first == second
    assert calls["count"] == 1


@pytest.mark.asyncio
async def test_scan_timeout_sets_failed(monkeypatch):
    import asyncio
    import uuid

    scan = Scan(id=uuid.uuid4(), target="scanme.nmap.org", mode="safe", tools='["network"]', status=ScanStatus.pending)
    db = AsyncMock()
    db.get = AsyncMock(return_value=scan)
    db.commit = AsyncMock()
    db.add = AsyncMock()

    async def slow_scan(self):
        await asyncio.sleep(1)
        return {"scanner": "network", "open_ports": [], "services": []}

    monkeypatch.setattr("app.services.scan_service.settings.max_scan_timeout", 0.01)
    monkeypatch.setattr("app.services.scan_service.NetworkScanner.scan", slow_scan)
    monkeypatch.setattr("app.services.scan_service.manager.broadcast", AsyncMock())

    await run_scan(scan.id, scan.target, "safe", ["network"], db)

    assert scan.status == ScanStatus.failed


@pytest.mark.asyncio
async def test_rate_limit_returns_429():
    _rate_limits.clear()
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            responses = [await client.get("/health") for _ in range(70)]
        assert responses[60].status_code == 429
        assert responses[-1].status_code == 429
    finally:
        _rate_limits.clear()
