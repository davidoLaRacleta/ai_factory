"""
Security utilities for password hashing and JWT token management.
"""

from datetime import datetime, timedelta
from typing import Optional

from jose import JWTError, jwt
from passlib.context import CryptContext

from app.core.config import settings

# bcrypt context — "deprecated='auto'" automatically upgrades old hash schemes
# when a user logs in with a correct password.
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def verify_password(plain: str, hashed: str) -> bool:
    """Compare a plain-text password against a stored bcrypt hash.

    Args:
        plain: The raw password string provided by the user.
        hashed: The bcrypt hash retrieved from the database.

    Returns:
        True if the password matches the hash, False otherwise.
    """
    return pwd_context.verify(plain, hashed)


def hash_password(password: str) -> str:
    """Hash a plain-text password with bcrypt.

    Args:
        password: The raw password string to hash.

    Returns:
        A bcrypt hash string safe to store in the database.
    """
    return pwd_context.hash(password)


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """Create a signed JWT access token.

    The token payload is a copy of ``data`` augmented with an expiration
    claim (``exp``).  The token is signed with the application secret key
    using the configured algorithm (HS256 by default).

    Args:
        data: Arbitrary key/value pairs to embed in the token payload
            (e.g. ``{"sub": user_id, "username": "alice"}``).
        expires_delta: Custom lifetime for the token.  Defaults to
            ``ACCESS_TOKEN_EXPIRE_MINUTES`` from settings.

    Returns:
        A signed, base64-encoded JWT string.
    """
    to_encode = data.copy()

    # Compute absolute expiry timestamp
    expire = datetime.utcnow() + (
        expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    to_encode.update({"exp": expire})

    # Encode and sign with the application secret key
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_access_token(token: str) -> Optional[dict]:
    """Verify and decode a JWT access token.

    Args:
        token: A signed JWT string (as returned by :func:`create_access_token`).

    Returns:
        The decoded payload dict if the token is valid and not expired,
        or ``None`` if verification fails for any reason (expired, tampered,
        wrong signature, etc.).
    """
    try:
        return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    except JWTError:
        # Any verification failure (expiry, bad signature, malformed) → reject
        return None
