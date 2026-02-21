import asyncio
from typing import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.database import Base, get_db
from app.core.security import hash_password
from app.models.auth import User, UserRole, Branch
from app.models.inventory import Category, Supplier, Product, Inventory, ProductUnit
from app.models.sales import Customer
from main import app

from sqlalchemy.pool import NullPool

# Use the hypermarket_test database
TEST_DATABASE_URL = "postgresql+asyncpg://hypermarket_admin:HyperSecure2024@db:5432/hypermarket_test"

engine = create_async_engine(TEST_DATABASE_URL, echo=False, poolclass=NullPool)
TestingSessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


@pytest_asyncio.fixture(scope="function", autouse=True)
async def setup_database():
    """Create tables, run tests, and drop tables."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)

@pytest_asyncio.fixture
async def db() -> AsyncGenerator[AsyncSession, None]:
    """Yield a database session and rollback after test."""
    async with TestingSessionLocal() as session:
        yield session
        await session.rollback()

@pytest_asyncio.fixture
async def client(db: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    """Override get_db dependency and return an AsyncClient."""
    async def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    
    # Needs absolute URL for httpx
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c

    app.dependency_overrides.clear()

# --- Shared Fixtures ---

@pytest_asyncio.fixture
async def test_branch(db: AsyncSession) -> Branch:
    branch = Branch(name="Main Branch", address="Downtown", phone="1234567890")
    db.add(branch)
    await db.flush()
    await db.refresh(branch)
    return branch

@pytest_asyncio.fixture
async def test_admin_user(db: AsyncSession, test_branch: Branch) -> User:
    user = User(
        username="admin_test",
        email="admin_test@example.com",
        hashed_password=hash_password("password123"),
        full_name="Admin User",
        role=UserRole.SUPERADMIN,
        branch_id=test_branch.id,
        is_active=True
    )
    db.add(user)
    await db.flush()
    await db.refresh(user)
    return user

@pytest_asyncio.fixture
async def admin_token(client: AsyncClient, test_admin_user: User) -> str:
    response = await client.post("/api/auth/login", json={
        "username": "admin_test",
        "password": "password123"
    })
    return response.json()["access_token"]
