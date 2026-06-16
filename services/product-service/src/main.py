from datetime import datetime, timezone
import uuid
import re
from typing import List, Optional
from fastapi import FastAPI, Depends, Request, status, Header, Query
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from shared_core.exceptions import (
    DomainException, EntityNotFoundException, UnauthorizedException,
    ForbiddenException, ConflictException, ValidationException
)
from shared_core.schemas import ApiResponse

from src.config import settings
from src.database import get_db, db_helper
from src.models import Base, Category, Product, ProductVariant, Review, OutboxEvent
from src.schemas import (
    CategoryCreate, CategoryResponse, ProductCreate, ProductUpdate,
    ProductResponse, ReviewCreate, ReviewResponse
)

app = FastAPI(title="AI Commerce - Product Service", version="1.0.0")

# Startup database helper initialization
@app.on_event("startup")
async def startup_event():
    async with db_helper.engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

# Helper function to generate url-friendly slugs
def slugify(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r'[^\w\s-]', '', text)
    text = re.sub(r'[\s_-]+', '-', text)
    return text

# Exception Handlers
@app.exception_handler(DomainException)
async def domain_exception_handler(request: Request, exc: DomainException):
    status_code = status.HTTP_400_BAD_REQUEST
    if isinstance(exc, EntityNotFoundException):
        status_code = status.HTTP_404_NOT_FOUND
    elif isinstance(exc, UnauthorizedException):
        status_code = status.HTTP_401_UNAUTHORIZED
    elif isinstance(exc, ForbiddenException):
        status_code = status.HTTP_403_FORBIDDEN
    elif isinstance(exc, ConflictException):
        status_code = status.HTTP_409_CONFLICT
    elif isinstance(exc, ValidationException):
        status_code = status.HTTP_400_BAD_REQUEST

    return JSONResponse(
        status_code=status_code,
        content=ApiResponse[None](success=False, error=exc.message).model_dump()
    )

@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content=ApiResponse[None](success=False, error=f"Internal Server Error: {str(exc)}").model_dump()
    )

# Routes
@app.get("/health")
async def health_check():
    return {"status": "healthy"}

# Category endpoints
@app.post("/categories", response_model=ApiResponse[CategoryResponse], status_code=status.HTTP_201_CREATED)
async def create_category(
    payload: CategoryCreate,
    x_user_role: str = Header(..., alias="X-User-Role"),
    db: AsyncSession = Depends(get_db)
):
    if x_user_role != "Admin":
        raise ForbiddenException("Only administrators can create categories.")

    stmt = select(Category).where(Category.slug == payload.slug)
    res = await db.execute(stmt)
    if res.scalars().first():
        raise ConflictException("Category slug already exists.")

    category = Category(
        name=payload.name,
        slug=payload.slug,
        description=payload.description,
        parent_id=payload.parent_id
    )
    db.add(category)
    await db.commit()
    await db.refresh(category)
    return ApiResponse(success=True, data=CategoryResponse.model_validate(category))

@app.get("/categories", response_model=ApiResponse[List[CategoryResponse]])
async def list_categories(db: AsyncSession = Depends(get_db)):
    stmt = select(Category)
    res = await db.execute(stmt)
    categories = res.scalars().all()
    return ApiResponse(success=True, data=[CategoryResponse.model_validate(c) for c in categories])

# Product endpoints
@app.post("/products", response_model=ApiResponse[ProductResponse], status_code=status.HTTP_201_CREATED)
async def create_product(
    payload: ProductCreate,
    x_user_id: str = Header(..., alias="X-User-Id"),
    x_user_role: str = Header(..., alias="X-User-Role"),
    db: AsyncSession = Depends(get_db)
):
    if x_user_role not in ["Seller", "Admin"]:
        raise ForbiddenException("Only sellers or administrators can publish products.")

    # Check category
    stmt_cat = select(Category).where(Category.id == payload.category_id)
    res_cat = await db.execute(stmt_cat)
    if not res_cat.scalars().first():
        raise EntityNotFoundException("Category not found.")

    # Check unique SKUs
    for var in payload.variants:
        stmt_sku = select(ProductVariant).where(ProductVariant.sku == var.sku)
        res_sku = await db.execute(stmt_sku)
        if res_sku.scalars().first():
            raise ConflictException(f"SKU {var.sku} already exists.")

    seller_uuid = uuid.UUID(x_user_id)
    product_slug = f"{slugify(payload.title)}-{str(uuid.uuid4())[:8]}"

    product = Product(
        seller_id=seller_uuid,
        category_id=payload.category_id,
        title=payload.title,
        slug=product_slug,
        description=payload.description,
        price=payload.price,
        images=payload.images
    )
    
    # Add variants
    variants_created = []
    for var in payload.variants:
        variant = ProductVariant(
            sku=var.sku,
            name=var.name,
            price_modifier=var.price_modifier,
            stock=var.stock
        )
        product.variants.append(variant)
        variants_created.append(variant)

    db.add(product)
    await db.flush() # Populate product.id and associate relationships

    # Write Outbox Event
    outbox_event = OutboxEvent(
        aggregate_type="Product",
        aggregate_id=str(product.id),
        event_type="ProductCreated",
        payload={
            "product_id": str(product.id),
            "seller_id": str(seller_uuid),
            "title": product.title,
            "description": product.description,
            "price": product.price,
            "category_id": str(product.category_id),
            "images": product.images,
            "variants": [{"sku": v.sku, "name": v.name, "price_modifier": v.price_modifier, "stock": v.stock} for v in variants_created]
        }
    )
    db.add(outbox_event)
    await db.commit()
    await db.refresh(product)

    return ApiResponse(success=True, data=ProductResponse.model_validate(product))

@app.get("/products", response_model=ApiResponse[List[ProductResponse]])
async def list_products(
    category_id: Optional[uuid.UUID] = Query(None),
    min_price: Optional[float] = Query(None),
    max_price: Optional[float] = Query(None),
    q: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db)
):
    stmt = select(Product).where(Product.is_active == True)
    if category_id:
        stmt = stmt.where(Product.category_id == category_id)
    if min_price:
        stmt = stmt.where(Product.price >= min_price)
    if max_price:
        stmt = stmt.where(Product.price <= max_price)
    if q:
        stmt = stmt.where(Product.title.ilike(f"%{q}%"))

    res = await db.execute(stmt)
    products = res.scalars().all()

    return ApiResponse(success=True, data=[ProductResponse.model_validate(p) for p in products])

@app.get("/products/{product_id}", response_model=ApiResponse[ProductResponse])
async def get_product(product_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    stmt = select(Product).where(Product.id == product_id)
    res = await db.execute(stmt)
    product = res.scalars().first()
    if not product:
        raise EntityNotFoundException("Product not found.")

    return ApiResponse(success=True, data=ProductResponse.model_validate(product))

@app.put("/products/{product_id}", response_model=ApiResponse[ProductResponse])
async def update_product(
    product_id: uuid.UUID,
    payload: ProductUpdate,
    x_user_id: str = Header(..., alias="X-User-Id"),
    x_user_role: str = Header(..., alias="X-User-Role"),
    db: AsyncSession = Depends(get_db)
):
    stmt = select(Product).where(Product.id == product_id)
    res = await db.execute(stmt)
    product = res.scalars().first()
    if not product:
        raise EntityNotFoundException("Product not found.")

    # Authorization
    if x_user_role != "Admin" and str(product.seller_id) != x_user_id:
        raise ForbiddenException("You are not authorized to update this product.")

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(product, field, value)

    # Write Outbox Event
    outbox_event = OutboxEvent(
        aggregate_type="Product",
        aggregate_id=str(product.id),
        event_type="ProductUpdated",
        payload={
            "product_id": str(product.id),
            "title": product.title,
            "description": product.description,
            "price": product.price,
            "category_id": str(product.category_id),
            "images": product.images,
            "is_active": product.is_active
        }
    )
    db.add(outbox_event)
    await db.commit()
    await db.refresh(product)

    return ApiResponse(success=True, data=ProductResponse.model_validate(product))

@app.delete("/products/{product_id}", response_model=ApiResponse[None])
async def delete_product(
    product_id: uuid.UUID,
    x_user_id: str = Header(..., alias="X-User-Id"),
    x_user_role: str = Header(..., alias="X-User-Role"),
    db: AsyncSession = Depends(get_db)
):
    stmt = select(Product).where(Product.id == product_id)
    res = await db.execute(stmt)
    product = res.scalars().first()
    if not product:
        raise EntityNotFoundException("Product not found.")

    if x_user_role != "Admin" and str(product.seller_id) != x_user_id:
        raise ForbiddenException("You are not authorized to delete this product.")

    # Soft delete
    product.is_active = False

    # Outbox Event
    outbox_event = OutboxEvent(
        aggregate_type="Product",
        aggregate_id=str(product.id),
        event_type="ProductUpdated",
        payload={"product_id": str(product.id), "is_active": False}
    )
    db.add(outbox_event)
    await db.commit()

    return ApiResponse(success=True)

# Reviews endpoints
@app.post("/products/{product_id}/reviews", response_model=ApiResponse[ReviewResponse], status_code=status.HTTP_201_CREATED)
async def create_review(
    product_id: uuid.UUID,
    payload: ReviewCreate,
    x_user_id: str = Header(..., alias="X-User-Id"),
    db: AsyncSession = Depends(get_db)
):
    stmt_prod = select(Product).where(Product.id == product_id)
    res_prod = await db.execute(stmt_prod)
    product = res_prod.scalars().first()
    if not product:
        raise EntityNotFoundException("Product not found.")

    user_uuid = uuid.UUID(x_user_id)

    # Create Review
    review = Review(
        product_id=product_id,
        user_id=user_uuid,
        rating=payload.rating,
        title=payload.title,
        comment=payload.comment
    )
    db.add(review)
    await db.flush()

    # Recalculate average rating
    stmt_avg = select(func.avg(Review.rating)).where(Review.product_id == product_id)
    res_avg = await db.execute(stmt_avg)
    new_avg = res_avg.scalar() or payload.rating
    product.average_rating = float(new_avg)

    # Outbox Event
    outbox_event = OutboxEvent(
        aggregate_type="Review",
        aggregate_id=str(review.id),
        event_type="ReviewCreated",
        payload={
            "review_id": str(review.id),
            "product_id": str(product_id),
            "user_id": x_user_id,
            "rating": review.rating,
            "comment": review.comment
        }
    )
    db.add(outbox_event)
    await db.commit()
    await db.refresh(review)

    return ApiResponse(success=True, data=ReviewResponse.model_validate(review))

@app.get("/products/{product_id}/reviews", response_model=ApiResponse[List[ReviewResponse]])
async def list_reviews(product_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    stmt_prod = select(Product).where(Product.id == product_id)
    res_prod = await db.execute(stmt_prod)
    if not res_prod.scalars().first():
        raise EntityNotFoundException("Product not found.")

    stmt = select(Review).where(Review.product_id == product_id).order_by(Review.created_at.desc())
    res = await db.execute(stmt)
    reviews = res.scalars().all()

    return ApiResponse(success=True, data=[ReviewResponse.model_validate(r) for r in reviews])
