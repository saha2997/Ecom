from datetime import datetime, timedelta, timezone
from typing import Dict, Any, Optional
import jwt
import bcrypt

def hash_password(password: str) -> str:
    """Hashes a plain password."""
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(password.encode('utf-8'), salt)
    return hashed.decode('utf-8')

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verifies a plain password matches its hash."""
    try:
        return bcrypt.checkpw(plain_password.encode('utf-8'), hashed_password.encode('utf-8'))
    except Exception:
        return False

def create_jwt_token(
    data: Dict[str, Any], 
    secret_key: str, 
    expires_delta: Optional[timedelta] = None,
    algorithm: str = "HS256"
) -> str:
    """Generates a signed JWT token."""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=15)
    
    to_encode.update({"exp": int(expire.timestamp())})
    return jwt.encode(to_encode, secret_key, algorithm=algorithm)

def decode_jwt_token(
    token: str, 
    secret_key: str, 
    algorithm: str = "HS256"
) -> Dict[str, Any]:
    """Decodes a JWT token. Raises PyJWT exceptions if expired or invalid."""
    return jwt.decode(token, secret_key, algorithms=[algorithm])
