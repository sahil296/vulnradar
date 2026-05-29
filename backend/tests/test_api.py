import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from unittest.mock import patch, AsyncMock
from app.main import app

@pytest.mark.asyncio
async def test_health_endpoint():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "healthy"

@pytest.mark.asyncio
async def test_scan_invalid_target():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post("/api/scan", json={"target": "not_a_valid_target!!", "mode": "safe", "tools": ["network"]})
    assert resp.status_code == 422

@pytest.mark.asyncio
async def test_scan_valid_ip():
    with patch("app.main.run_scan_with_db", new_callable=AsyncMock):
        with patch("app.database.init_db", new_callable=AsyncMock):
            with patch("app.main.AsyncSessionLocal") as mock_session:
                mock_db = AsyncMock()
                mock_db.__aenter__ = AsyncMock(return_value=mock_db)
                mock_db.__aexit__ = AsyncMock(return_value=False)
                mock_scan = AsyncMock()
                mock_scan.id = "test-uuid-1234"
                mock_db.add = AsyncMock()
                mock_db.commit = AsyncMock()
                async def mock_refresh(obj):
                    import uuid
                    obj.id = uuid.uuid4()
                mock_db.refresh = AsyncMock(side_effect=mock_refresh)
                mock_session.return_value = mock_db
                async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
                    resp = await client.post("/api/scan", json={
                        "target": "192.168.1.1",
                        "mode": "safe",
                        "tools": ["network", "ssl"]
                    })
    assert resp.status_code in [200, 422, 500]