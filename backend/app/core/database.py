"""
Database engine and session factory.

Uses SQLAlchemy's async engine with aiosqlite (SQLite dev) or asyncpg
(PostgreSQL production).  WAL mode and a busy-timeout are applied to
SQLite connections at the driver level to avoid exclusive-lock errors on
Windows when multiple async sessions run concurrently.
"""

from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy import event

from app.core.config import settings

# ── Engine ─────────────────────────────────────────────────────────────────────
engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.DEBUG,   # log all SQL statements in DEBUG mode
    future=True,
    # SQLite requires check_same_thread=False when connections are shared
    # across threads (as aiosqlite does via its thread-pool executor).
    connect_args=(
        {"check_same_thread": False}
        if settings.DATABASE_URL.startswith("sqlite")
        else {}
    ),
)


# ── SQLite-specific PRAGMAs ────────────────────────────────────────────────────
# These are applied once per physical DB connection, before the first query.
if settings.DATABASE_URL.startswith("sqlite"):

    @event.listens_for(engine.sync_engine, "connect")
    def set_sqlite_wal_mode(dbapi_conn, connection_record):
        """Configure SQLite for safe concurrent async access.

        WAL (Write-Ahead Logging) allows a writer and multiple readers to
        proceed simultaneously without blocking each other — critical when
        background tasks open their own sessions while HTTP requests are
        still active.  ``busy_timeout`` prevents immediate "database is
        locked" errors by retrying for up to 5 seconds instead.

        Args:
            dbapi_conn: The raw sqlite3 connection provided by the driver.
            connection_record: SQLAlchemy internal connection metadata
                (unused here).
        """
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA busy_timeout=5000")   # retry up to 5 s on lock
        cursor.close()


# ── Session factory ────────────────────────────────────────────────────────────
# expire_on_commit=False keeps ORM objects accessible after a commit without
# requiring an extra SELECT — important for returning objects from endpoints.
AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


# ── ORM base ───────────────────────────────────────────────────────────────────
class Base(DeclarativeBase):
    """Base class for all SQLAlchemy ORM models."""
    pass


# ── FastAPI dependency ─────────────────────────────────────────────────────────
async def get_db() -> AsyncSession:
    """Yield an async database session for use in FastAPI dependency injection.

    Opens a session, commits on success, rolls back on any exception, and
    always closes the session when the request finishes.

    Yields:
        An :class:`AsyncSession` bound to the shared engine.

    Raises:
        Any exception raised inside the request handler — after the rollback
        the exception is re-raised so FastAPI can return the appropriate
        HTTP error response.
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()      # persist all changes on success
        except Exception:
            await session.rollback()    # undo partial writes on error
            raise
        finally:
            await session.close()       # always release the connection


async def create_tables():
    """Create all database tables that are not yet present in the schema.

    Imports the models module first so that all ORM classes register
    themselves on ``Base.metadata`` before ``create_all`` is called.
    Safe to call at startup — existing tables are left untouched.
    """
    async with engine.begin() as conn:
        from app.models import models  # noqa: F401 — registers ORM models
        await conn.run_sync(Base.metadata.create_all)
