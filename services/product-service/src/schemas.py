import uuid
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field, field_validator

# Variant schemas
class ProductVariantCreate(BaseModel):
    sku: str = Field(..., min_length=3, max_length=50)
    name: str = Field(..., min_length=1, max_length=100)
    price_modifier: float = Field(0.00, ge=-100000.0, le=100000.0)
    stock: int = Field(0, ge=0)

class ProductVariantResponse(BaseModel):
    id: uuid.UUID
    sku: str
    name: str
    price_modifier: float
    stock: int

    class Config:
        from_attributes = True

# Category schemas
class CategoryCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    slug: str = Field(..., min_length=1, max_length=100)
    description: Optional[str] = None
    parent_id: Optional[uuid.UUID] = None

class CategoryResponse(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    description: Optional[str]
    parent_id: Optional[uuid.UUID]

    class Config:
        from_attributes = True

# Review schemas
class ReviewCreate(BaseModel):
    rating: int = Field(..., ge=1, le=5)
    title: Optional[str] = Field(None, max_length=255)
    comment: Optional[str] = Field(None, max_length=2000)

class ReviewResponse(BaseModel):
    id: uuid.UUID
    product_id: uuid.UUID
    user_id: uuid.UUID
    rating: int
    title: Optional[str]
    comment: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True

# Product schemas
class ProductCreate(BaseModel):
    category_id: uuid.UUID
    title: str = Field(..., min_length=2, max_length=255)
    description: str = Field(..., min_length=10, max_length=2000)
    price: float = Field(..., gt=0.0)
    images: Optional[List[str]] = None
    variants: List[ProductVariantCreate] = []

class ProductUpdate(BaseModel):
    category_id: Optional[uuid.UUID] = None
    title: Optional[str] = None
    description: Optional[str] = None
    price: Optional[float] = None
    images: Optional[List[str]] = None
    is_active: Optional[bool] = None

class ProductResponse(BaseModel):
    id: uuid.UUID
    seller_id: uuid.UUID
    category_id: uuid.UUID
    title: str
    slug: str
    description: str
    price: float
    is_active: bool
    images: Optional[List[str]]
    average_rating: float
    created_at: datetime
    variants: List[ProductVariantResponse] = []

    class Config:
        from_attributes = True
