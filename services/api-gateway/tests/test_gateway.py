import pytest
from httpx import AsyncClient, Response, ASGITransport
from unittest.mock import AsyncMock, patch
from src.main import app

@pytest.mark.asyncio
@patch("src.main.client.request")
async def test_gateway_public_route(mock_request):
    # Setup mock response from downstream
    mock_request.return_value = Response(
        status_code=200,
        content=b'{"success": true, "data": {"status": "healthy"}}'
    )
    
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        response = await ac.post("/api/v1/auth/login", json={"email": "a@b.com", "password": "12"})
        
    assert response.status_code == 200
    mock_request.assert_called_once()
    assert b"healthy" in response.content

@pytest.mark.asyncio
async def test_gateway_protected_route_missing_auth():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        response = await ac.get("/api/v1/auth/profile")
        
    assert response.status_code == 401
    assert "Authorization credentials" in response.json()["error"]
