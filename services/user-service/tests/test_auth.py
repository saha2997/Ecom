import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from shared_core.database import Base
from src.main import app, get_db

DATABASE_URL = "sqlite+aiosqlite:///:memory:"

@pytest_asyncio.fixture(name="db_session")
async def db_session_fixture():
    engine = create_async_engine(DATABASE_URL, echo=False)
    session_factory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        
    async with session_factory() as session:
        yield session
        await session.close()
    await engine.dispose()

@pytest_asyncio.fixture(name="client")
async def client_fixture(db_session):
    async def override_get_db():
        yield db_session
        
    app.dependency_overrides[get_db] = override_get_db
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()

@pytest.mark.asyncio
async def test_register_and_login_success(client):
    # 1. Register User
    register_payload = {
        "email": "test@example.com",
        "password": "StrongPassword123!",
        "first_name": "John",
        "last_name": "Doe",
        "role": "Customer"
    }
    response = await client.post("/register", json=register_payload)
    assert response.status_code == 201
    assert response.json()["success"] is True
    assert response.json()["data"]["email"] == "test@example.com"
    
    # 2. Login User
    login_payload = {
        "email": "test@example.com",
        "password": "StrongPassword123!"
    }
    response = await client.post("/login", json=login_payload)
    assert response.status_code == 200
    assert response.json()["success"] is True
    assert "access_token" in response.json()["data"]
    assert "refresh_token" in response.json()["data"]

@pytest.mark.asyncio
async def test_register_duplicate_email(client):
    payload = {
        "email": "dup@example.com",
        "password": "StrongPassword123!",
        "first_name": "John",
        "last_name": "Doe"
    }
    # First write
    await client.post("/register", json=payload)
    # Second write
    response = await client.post("/register", json=payload)
    assert response.status_code == 409
    assert response.json()["success"] is False
    assert "exists" in response.json()["error"]
