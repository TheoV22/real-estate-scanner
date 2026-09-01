"""Domain exceptions for Real Estate Scanner core."""


class DomainError(Exception):
    """Base exception for all domain-specific errors."""


class InvalidPriceError(DomainError):
    """Raised when a property price is zero, negative, or invalid."""


class InvalidSurfaceError(DomainError):
    """Raised when a property surface area is zero, negative, or invalid."""


class InvalidCoordinatesError(DomainError):
    """Raised when latitude or longitude coordinates are out of valid range."""


class PropertyNotFoundError(DomainError):
    """Raised when a requested property is not found in the repository."""


class ScrapingError(DomainError):
    """Raised when scraping fails across external portals."""
