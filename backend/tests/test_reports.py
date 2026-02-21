import pytest
from httpx import AsyncClient

@pytest.mark.asyncio
async def test_get_dashboard_reports(client: AsyncClient, admin_token: str):
    response = await client.get("/api/reports/dashboard", headers={"Authorization": f"Bearer {admin_token}"})
    assert response.status_code == 200
    data = response.json()
    assert "today_revenue" in data
    assert "hourly_trend" in data

@pytest.mark.asyncio
async def test_get_sales_report(client: AsyncClient, admin_token: str):
    response = await client.get("/api/reports/revenue?period=daily", headers={"Authorization": f"Bearer {admin_token}"})
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
