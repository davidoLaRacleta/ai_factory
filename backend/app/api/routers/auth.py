"""
Authentication router — user registration and login.
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import hash_password, verify_password, create_access_token
from app.models.models import User
from app.schemas.schemas import UserCreate, UserOut, Token, LoginRequest

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def register(payload: UserCreate, db: AsyncSession = Depends(get_db)):
    """Register a new user account.

    Checks for email uniqueness, hashes the password, and persists the new
    user record.  The plain-text password is never stored.

    Args:
        payload: Registration data containing email, username, password,
            and optional full name.
        db: Async database session (injected by FastAPI).

    Returns:
        The newly created :class:`UserOut` representation (no password).

    Raises:
        HTTPException: 409 if the email address is already registered.
    """
    # Reject duplicate emails before creating the record
    existing = await db.execute(select(User).where(User.email == payload.email))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Email already registered")

    # Build the user model with a hashed password
    user = User(
        id=str(uuid.uuid4()),
        email=payload.email,
        username=payload.username,
        hashed_password=hash_password(payload.password),
        full_name=payload.full_name,
    )
    db.add(user)

    # flush() sends the INSERT so the DB assigns defaults (created_at, etc.);
    # refresh() pulls those server-generated values back into the ORM object.
    await db.flush()
    await db.refresh(user)
    return user


@router.post("/login", response_model=Token)
async def login(payload: LoginRequest, db: AsyncSession = Depends(get_db)):
    """Authenticate a user and return a JWT access token.

    Looks up the user by username, verifies the password against the stored
    bcrypt hash, and issues a signed JWT on success.

    Args:
        payload: Login credentials containing username and password.
        db: Async database session (injected by FastAPI).

    Returns:
        A :class:`Token` object with a ``bearer`` access token.

    Raises:
        HTTPException: 401 if the username is not found or the password
            does not match.
    """
    # Look up by username (case-sensitive)
    result = await db.execute(select(User).where(User.username == payload.username))
    user = result.scalar_one_or_none()

    # Validate credentials — return the same error for missing user and bad
    # password to avoid leaking which usernames exist.
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    # Embed user identity in the token payload
    token = create_access_token({"sub": user.id, "username": user.username})
    return Token(access_token=token)
