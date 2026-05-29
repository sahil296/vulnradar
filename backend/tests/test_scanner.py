import pytest
from unittest.mock import AsyncMock, patch
from app.scanners.network import NetworkScanner
from app.scanners.ssl import SSLScanner

@pytest.mark.asyncio
async def test_network_scanner_safe_mode():
    scanner = NetworkScanner("192.168.1.1", "safe")
    mock_output = "Host: 192.168.1.1 Ports: 80/open/tcp//http//Apache 2.4.49/"
    with patch.object(scanner, "run_command", new_callable=AsyncMock, return_value=mock_output):
        result = await scanner.scan()
    assert result["scanner"] == "network"
    assert "80" in result["open_ports"]

@pytest.mark.asyncio
async def test_ssl_scanner_detects_sslv2():
    scanner = SSLScanner("example.com", "safe")
    mock_output = "SSLv2 enabled\nSSLv3 enabled\nTLSv1.0 enabled\n"
    with patch.object(scanner, "run_command", new_callable=AsyncMock, return_value=mock_output):
        result = await scanner.scan()
    severities = [i["severity"] for i in result["issues"]]
    assert "CRITICAL" in severities

@pytest.mark.asyncio
async def test_network_scanner_parses_services():
    scanner = NetworkScanner("10.0.0.1", "safe")
    mock_output = "80/open/tcp//http//nginx 1.18.0/\n443/open/tcp//https//nginx 1.18.0/"
    with patch.object(scanner, "run_command", new_callable=AsyncMock, return_value=mock_output):
        result = await scanner.scan()
    assert len(result["services"]) == 2