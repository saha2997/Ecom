from typing import Generic, TypeVar, Optional, Any
from pydantic import BaseModel, ConfigDict

T = TypeVar('T')

class ApiResponse(BaseModel, Generic[T]):
    """Standard API response envelope."""
    model_config = ConfigDict(arbitrary_types_allowed=True)
    
    success: bool
    data: Optional[T] = None
    error: Optional[str] = None

class UserContext(BaseModel):
    """Context object describing the authenticated caller."""
    user_id: str
    role: str
    email: Optional[str] = None
