class DomainException(Exception):
    """Base exception for all domain logic failures."""
    def __init__(self, message: str):
        self.message = message
        super().__init__(message)


class EntityNotFoundException(DomainException):
    """Raised when a requested resource is not found."""
    pass


class UnauthorizedException(DomainException):
    """Raised when authentication credentials are invalid or missing."""
    pass


class ForbiddenException(DomainException):
    """Raised when a user doesn't have permissions to access a resource."""
    pass


class ValidationException(DomainException):
    """Raised when input validation fails."""
    pass


class ConflictException(DomainException):
    """Raised when a state conflict occurs (e.g. duplicate username/email)."""
    pass
