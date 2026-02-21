import pytest
from httpx import AsyncClient

@pytest.mark.asyncio
async def test_login_success(client: AsyncClient, test_admin_user):
    response = await client.post("/api/auth/login", json={
        "username": "admin_test",
        "password": "password123"
    })
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"

@pytest.mark.asyncio
async def test_login_failure(client: AsyncClient, test_admin_user):
    response = await client.post("/api/auth/login", json={
        "username": "admin_test",
        "password": "wrongpassword"
    })
    assert response.status_code == 401

@pytest.mark.asyncio
async def test_get_me(client: AsyncClient, admin_token: str):
    response = await client.get("/api/auth/me", headers={"Authorization": f"Bearer {admin_token}"})
    assert response.status_code == 200
    data = response.json()
    assert data["username"] == "admin_test"
    assert data["role"] == "SUPERADMIN"

@pytest.mark.asyncio
async def test_create_user(client: AsyncClient, admin_token: str, test_branch):
    response = await client.post("/api/auth/users", headers={"Authorization": f"Bearer {admin_token}"}, json={
        "username": "new_user",
        "email": "new_user@example.com",
        "password": "newpassword123",
        "full_name": "New User",
        "role": "CASHIER",
        "branch_id": str(test_branch.id)
    })
    print("CREATE USER RESPONSE:", response.text)
    assert response.status_code == 201
    data = response.json()
    assert data["username"] == "new_user"

@pytest.mark.asyncio
async def test_list_users(client: AsyncClient, admin_token: str):
    response = await client.get("/api/auth/users", headers={"Authorization": f"Bearer {admin_token}"})
    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    assert isinstance(data["items"], list)
    assert len(data["items"]) >= 1
