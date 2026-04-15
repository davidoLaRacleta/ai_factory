from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy import event
from app.core.config import settings

engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.DEBUG,
    future=True,
    # Required for SQLite: prevents "database is locked" errors on Windows
    # when multiple async sessions access the DB concurrently.
    connect_args={"check_same_thread": False} if settings.DATABASE_URL.startswith("sqlite") else {},
)


# Enable WAL (Write-Ahead Logging) mode for SQLite.
# WAL allows concurrent reads and writes without exclusive locks —
# critical on Windows where SQLite's default journal mode causes
# "database is locked" errors under async load.
if settings.DATABASE_URL.startswith("sqlite"):
    from sqlalchemy import text

    @event.listens_for(engine.sync_engine, "connect")
    def set_sqlite_wal_mode(dbapi_conn, connection_record):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA busy_timeout=5000")  # wait up to 5 s on lock
        cursor.close()

AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


class Base(DeclarativeBase):
    pass


async def get_db() -> AsyncSession:
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def create_tables():
    async with engine.begin() as conn:
        from app.models import models  # noqa: F401 – registers all models
        await conn.run_sync(Base.metadata.create_all)
