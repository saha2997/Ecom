import logging
from typing import Dict, Any, Tuple, Optional
import httpx
from fastapi import FastAPI, Request, Response, status
from fastapi.responses import JSONResponse

from shared_core.security import decode_jwt_token
from shared_core.schemas import ApiResponse
from src.config import settings
from src.rate_limiter import RateLimiter

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("api-gateway")

app = FastAPI(title="AI Commerce - API Gateway", version="1.0.0")
rate_limiter = RateLimiter(settings.REDIS_URL, rate_limit=60, window_seconds=60) # 60 requests/minute

# Setup client session for connection pooling
client = httpx.AsyncClient()

@app.on_event("shutdown")
async def shutdown_event():
    await client.aclose()

# Define public routes that do not require JWT authorization
PUBLIC_PREFIXES_OR_ROUTES = [
    ("/api/v1/auth/login", ["POST"]),
    ("/api/v1/auth/register", ["POST"]),
    ("/api/v1/auth/refresh", ["POST"]),
    ("/api/v1/products", ["GET"]), # Browsing products is public
]

def is_route_public(path: str, method: str) -> bool:
    # Check exact match first
    for prefix, methods in PUBLIC_PREFIXES_OR_ROUTES:
        if path == prefix and method in methods:
            return True
        # Check /api/v1/products/{id} which is GET
        if path.startswith("/api/v1/products/") and method == "GET":
            # Exclude reviews post since it needs login
            if not path.endswith("/reviews") or method == "GET":
                return True
    return False

# Route resolver mapping request path to downstream service URL
def resolve_downstream(path: str) -> Tuple[Optional[str], str]:
    if path.startswith("/api/v1/auth"):
        # Strip '/api/v1/auth' to route to user service roots
        # e.g., /api/v1/auth/profile -> /profile
        cleaned_path = path.replace("/api/v1/auth", "", 1)
        return settings.USER_SERVICE_URL, cleaned_path
    elif path.startswith("/api/v1/products"):
        # Keep path intact or clean
        # e.g., /api/v1/products -> /products
        cleaned_path = path.replace("/api/v1/products", "/products", 1)
        return settings.PRODUCT_SERVICE_URL, cleaned_path
    return None, path

@app.middleware("http")
async def gateway_middleware(request: Request, call_next):
    path = request.url.path
    method = request.method
    
    # 1. Health check
    if path == "/health" or path == "/":
        return await call_next(request)

    # 2. Rate Limiting
    client_ip = request.client.host if request.client else "unknown"
    limiter_key = f"rate_limit:{client_ip}"
    if not rate_limiter.is_allowed(limiter_key):
        return JSONResponse(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            content=ApiResponse[None](success=False, error="Too many requests. Please try again later.").model_dump()
        )

    # 3. Resolve Downstream
    target_service, downstream_path = resolve_downstream(path)
    if not target_service:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content=ApiResponse[None](success=False, error="Service route not found.").model_dump()
        )

    # 4. Authentication Check
    auth_header = request.headers.get("Authorization")
    user_id = None
    user_role = None

    if auth_header and auth_header.startswith("Bearer "):
        token = auth_header.split(" ")[1]
        try:
            payload = decode_jwt_token(token, settings.JWT_SECRET_KEY)
            user_id = payload.get("sub")
            user_role = payload.get("role")
        except Exception as e:
            logger.warning(f"Failed to decode token: {e}")
            return JSONResponse(
                status_code=status.HTTP_401_UNAUTHORIZED,
                content=ApiResponse[None](success=False, error="Invalid or expired access token.").model_dump()
            )

    # If it is a protected route and user credentials are not resolved, reject
    if not is_route_public(path, method) and not user_id:
        return JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content=ApiResponse[None](success=False, error="Authorization credentials are missing or invalid.").model_dump()
        )

    # 5. Build Proxy Request headers
    forward_headers = dict(request.headers)
    # Remove original host header to let downstream generate its own
    forward_headers.pop("host", None)
    
    if user_id:
        forward_headers["X-User-Id"] = str(user_id)
    if user_role:
        forward_headers["X-User-Role"] = str(user_role)

    # 6. Proxy Request Downstream
    url = f"{target_service}{downstream_path}"
    if request.url.query:
        url += f"?{request.url.query}"
        
    try:
        response = await client.request(
            method=method,
            url=url,
            headers=forward_headers,
            content=await request.body(),
            timeout=10.0
        )
        
        # Build Response back to client
        return Response(
            content=response.content,
            status_code=response.status_code,
            headers=dict(response.headers)
        )
    except httpx.RequestError as e:
        logger.error(f"Error forwarding request to downstream service: {e}")
        return JSONResponse(
            status_code=status.HTTP_502_BAD_GATEWAY,
            content=ApiResponse[None](success=False, error="Bad Gateway: Downstream service unavailable.").model_dump()
        )
