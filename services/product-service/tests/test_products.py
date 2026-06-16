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
async def test_create_category_and_product(client):
    headers = {
        "X-User-Id": "00000000-0000-0000-0000-000000000001",
        "X-User-Role": "Admin"
    }
    
    # 1. Create Category
    cat_payload = {
        "name": "Electronics",
        "slug": "electronics",
        "description": "Electronic gadgets"
    }
    response = await client.post("/categories", json=cat_payload, headers=headers)
    assert response.status_code == 201
    category_id = response.json()["data"]["id"]
    
    # 2. Create Product
    prod_payload = {
        "category_id": category_id,
        "title": "Super Phone",
        "description": "Excellent battery and screen",
        "price": 699.99,
        "images": ["http://img.com/phone.jpg"],
        "variants": [
            {
                "sku": "SP-128GB",
                "name": "128GB Storage",
                "price_modifier": 0.0,
                "stock": 100
            }
        ]
    }
    headers_seller = {
        "X-User-Id": "00000000-0000-0000-0000-000000000002",
        "X-User-Role": "Seller"
    }
    response = await client.post("/products", json=prod_payload, headers=headers_seller)
    assert response.status_code == 201
    assert response.json()["success"] is True
    assert response.json()["data"]["title"] == "Super Phone"
    product_id = response.json()["data"]["id"]

    # 3. Retrieve Product
    response = await client.get(f"/products/{product_id}")
    assert response.status_code == 200
    assert response.json()["data"]["title"] == "Super Phone"
