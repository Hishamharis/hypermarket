import pytest
from httpx import AsyncClient

@pytest.mark.asyncio
async def test_create_customer(client: AsyncClient, admin_token: str):
    response = await client.post("/api/pos/customers", headers={"Authorization": f"Bearer {admin_token}"}, json={
        "name": "Walk-in Customer",
        "phone": "555-1234",
        "email": "walkin@example.com"
    })
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "Walk-in Customer"

@pytest.mark.asyncio
async def test_create_pos_session(client: AsyncClient, admin_token: str):
    response = await client.post("/api/pos/sessions/start", headers={"Authorization": f"Bearer {admin_token}"}, json={
        "opening_balance": 100.0,
        "notes": "Morning shift"
    })
    assert response.status_code == 201
    data = response.json()
    assert data["status"] == "OPEN"
    assert "id" in data
