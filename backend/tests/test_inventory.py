import pytest
from httpx import AsyncClient

@pytest.mark.asyncio
async def test_create_category(client: AsyncClient, admin_token: str):
    response = await client.post("/api/categories/", headers={"Authorization": f"Bearer {admin_token}"}, json={
        "name": "Beverages",
        "description": "Cold drinks",
        "is_active": True
    })
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "Beverages"
    category_id = data["id"]
    return category_id

@pytest.mark.asyncio
async def test_create_product(client: AsyncClient, admin_token: str):
    # First create a category
    cat_res = await client.post("/api/categories/", headers={"Authorization": f"Bearer {admin_token}"}, json={
        "name": "Snacks",
        "description": "Tasty snacks"
    })
    cat_id = cat_res.json()["id"]

    response = await client.post("/api/products/", headers={"Authorization": f"Bearer {admin_token}"}, json={
        "name": "Potato Chips",
        "sku": "CHIPS001",
        "barcode": "123456789012",
        "category_id": cat_id,
        "base_price": 2.50,
        "tax_rate": 0.05,
        "has_variants": False,
        "is_active": True
    })
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "Potato Chips"
    assert data["sku"] == "CHIPS001"

@pytest.mark.asyncio
async def test_list_products(client: AsyncClient, admin_token: str):
    response = await client.get("/api/products/", headers={"Authorization": f"Bearer {admin_token}"})
    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    assert isinstance(data["items"], list)
