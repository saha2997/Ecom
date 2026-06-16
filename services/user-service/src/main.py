from datetime import timedelta, datetime, timezone
import uuid
from fastapi import FastAPI, Depends, Request, status, Header
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from shared_core.exceptions import (
    DomainException, EntityNotFoundException, UnauthorizedException,
    ForbiddenException, ConflictException, ValidationException
)
from shared_core.schemas import ApiResponse
from shared_core.security import (
    hash_password, verify_password, create_jwt_token, decode_jwt_token
)

from src.config import settings
from src.database import get_db, db_helper
from src.models import Base, User, UserProfile, RefreshToken, OutboxEvent
from src.schemas import (
    RegisterRequest, LoginRequest, TokenResponse, UserResponse,
    UserProfileUpdate, UserProfileResponse
)

app = FastAPI(title="AI Commerce - User Service", version="1.0.0")

# Startup event to initialize database tables
@app.on_event("startup")
async def startup_event():
    async with db_helper.engine.begin() as conn:
        # Automatically create tables for ease of running locally
        await conn.run_sync(Base.metadata.create_all)

# Exception Handlers to wrap errors in ApiResponse envelope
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

@app.post("/register", response_model=ApiResponse[UserResponse], status_code=status.HTTP_201_CREATED)
async def register(payload: RegisterRequest, db: AsyncSession = Depends(get_db)):
    # Check if user already exists
    stmt = select(User).where(User.email == payload.email)
    res = await db.execute(stmt)
    if res.scalars().first():
        raise ConflictException("A user with this email address already exists.")

    # Create new User
    user = User(
        email=payload.email,
        hashed_password=hash_password(payload.password),
        role=payload.role
    )
    db.add(user)
    await db.flush() # Populate user.id

    # Create Profile
    profile = UserProfile(
        user_id=user.id,
        first_name=payload.first_name,
        last_name=payload.last_name
    )
    db.add(profile)

    # Write Transactional Outbox Event
    outbox_event = OutboxEvent(
        aggregate_type="User",
        aggregate_id=str(user.id),
        event_type="UserRegistered",
        payload={
            "user_id": str(user.id),
            "email": user.email,
            "first_name": payload.first_name,
            "last_name": payload.last_name,
            "role": user.role
        }
    )
    db.add(outbox_event)

    # Commit handles atomic transaction (User + Profile + Outbox)
    await db.commit()
    await db.refresh(user)

    return ApiResponse(success=True, data=UserResponse.model_validate(user))

@app.post("/login", response_model=ApiResponse[TokenResponse])
async def login(payload: LoginRequest, db: AsyncSession = Depends(get_db)):
    stmt = select(User).where(User.email == payload.email)
    res = await db.execute(stmt)
    user = res.scalars().first()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise UnauthorizedException("Invalid email address or password.")

    if not user.is_active:
        raise ForbiddenException("User account is deactivated.")

    # Generate access & refresh tokens
    access_token = create_jwt_token(
        data={"sub": str(user.id), "role": user.role, "email": user.email},
        secret_key=settings.JWT_SECRET_KEY,
        expires_delta=timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )

    refresh_token_val = create_jwt_token(
        data={"sub": str(user.id), "type": "refresh"},
        secret_key=settings.JWT_SECRET_KEY,
        expires_delta=timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    )

    # Persist refresh token
    expires_at = datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    db_token = RefreshToken(
        user_id=user.id,
        token=refresh_token_val,
        expires_at=expires_at
    )
    db.add(db_token)
    await db.commit()

    return ApiResponse(
        success=True,
        data=TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token_val,
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
        )
    )

@app.post("/refresh", response_model=ApiResponse[TokenResponse])
async def refresh(refresh_token: str, db: AsyncSession = Depends(get_db)):
    try:
        payload = decode_jwt_token(refresh_token, settings.JWT_SECRET_KEY)
        if payload.get("type") != "refresh":
            raise UnauthorizedException("Invalid token type.")
        user_id = payload.get("sub")
    except Exception:
        raise UnauthorizedException("Invalid or expired refresh token.")

    # Verify token in database
    stmt = select(RefreshToken).where(RefreshToken.token == refresh_token)
    res = await db.execute(stmt)
    db_token = res.scalars().first()

    if not db_token or db_token.revoked or db_token.expires_at.replace(tzinfo=timezone.utc) < datetime.now(timezone.utc):
        raise UnauthorizedException("Refresh token is expired, revoked, or invalid.")

    # Fetch User
    stmt = select(User).where(User.id == uuid.UUID(user_id))
    res = await db.execute(stmt)
    user = res.scalars().first()
    if not user or not user.is_active:
        raise UnauthorizedException("User not found or deactivated.")

    # Revoke old refresh token (sliding window)
    db_token.revoked = True

    # Generate new pair
    access_token = create_jwt_token(
        data={"sub": str(user.id), "role": user.role, "email": user.email},
        secret_key=settings.JWT_SECRET_KEY,
        expires_delta=timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    new_refresh_val = create_jwt_token(
        data={"sub": str(user.id), "type": "refresh"},
        secret_key=settings.JWT_SECRET_KEY,
        expires_delta=timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    )

    new_expires_at = datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    new_db_token = RefreshToken(
        user_id=user.id,
        token=new_refresh_val,
        expires_at=new_expires_at
    )
    db.add(new_db_token)
    await db.commit()

    return ApiResponse(
        success=True,
        data=TokenResponse(
            access_token=access_token,
            refresh_token=new_refresh_val,
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
        )
    )

@app.get("/profile", response_model=ApiResponse[UserResponse])
async def get_profile(
    x_user_id: str = Header(..., alias="X-User-Id"),
    db: AsyncSession = Depends(get_db)
):
    try:
        user_uuid = uuid.UUID(x_user_id)
    except ValueError:
        raise ValidationException("Invalid X-User-Id format.")

    stmt = select(User).where(User.id == user_uuid)
    res = await db.execute(stmt)
    user = res.scalars().first()
    if not user:
        raise EntityNotFoundException("User profile not found.")

    # Load profile explicitly
    stmt_profile = select(UserProfile).where(UserProfile.user_id == user_uuid)
    res_profile = await db.execute(stmt_profile)
    user.profile = res_profile.scalars().first()

    return ApiResponse(success=True, data=UserResponse.model_validate(user))

@app.put("/profile", response_model=ApiResponse[UserProfileResponse])
async def update_profile(
    payload: UserProfileUpdate,
    x_user_id: str = Header(..., alias="X-User-Id"),
    db: AsyncSession = Depends(get_db)
):
    try:
        user_uuid = uuid.UUID(x_user_id)
    except ValueError:
        raise ValidationException("Invalid X-User-Id format.")

    stmt = select(UserProfile).where(UserProfile.user_id == user_uuid)
    res = await db.execute(stmt)
    profile = res.scalars().first()
    if not profile:
        raise EntityNotFoundException("Profile not found.")

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(profile, field, value)

    await db.commit()
    await db.refresh(profile)

    return ApiResponse(success=True, data=UserProfileResponse.model_validate(profile))
