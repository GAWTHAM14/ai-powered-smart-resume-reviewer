"""Database engine, connection management, and transaction boundaries."""

from contextlib import contextmanager
import os
from pathlib import Path
from typing import Generator, Optional

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker

DEFAULT_DB_PATH = Path("data") / "resume_reviewer.db"
DEFAULT_DB_URL = f"sqlite:///{DEFAULT_DB_PATH.as_posix()}"


def _enable_sqlite_foreign_keys(dbapi_connection, connection_record) -> None:
    """Enforce foreign key constraints on every SQLite connection."""
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON;")
    cursor.close()


def create_database_engine(
    db_url: Optional[str] = None,
    echo: bool = False,
) -> Engine:
    """Create and configure a SQLAlchemy Engine.

    Registers event listeners for SQLite foreign key enforcement and ensures
    local storage directories exist.
    """
    url = db_url or os.getenv("DATABASE_URL", DEFAULT_DB_URL)

    # Ensure parent directory exists for file-based SQLite
    if url.startswith("sqlite:///") and not url.startswith("sqlite:///:memory:"):
        path_str = url.replace("sqlite:///", "")
        db_file = Path(path_str)
        db_file.parent.mkdir(parents=True, exist_ok=True)

    engine = create_engine(url, echo=echo)

    # Register foreign key pragma for SQLite
    if url.startswith("sqlite"):
        event.listen(engine, "connect", _enable_sqlite_foreign_keys)

    return engine


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Create a thread-safe sessionmaker bound to the given engine."""
    return sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )


# Global default engine and factory
_default_engine: Optional[Engine] = None
_default_session_factory: Optional[sessionmaker[Session]] = None


def get_default_engine() -> Engine:
    """Obtain or initialize the process-default database engine."""
    global _default_engine
    if _default_engine is None:
        _default_engine = create_database_engine()
    return _default_engine


def get_default_session_factory() -> sessionmaker[Session]:
    """Obtain or initialize the process-default session factory."""
    global _default_session_factory
    if _default_session_factory is None:
        _default_session_factory = create_session_factory(get_default_engine())
    return _default_session_factory


@contextmanager
def session_scope(
    session_factory: Optional[sessionmaker[Session] | Engine] = None,
) -> Generator[Session, None, None]:
    """Provide a transactional scope around a series of database operations.

    Commits on successful completion, rolls back on exception, and always closes the session.
    Accepts either an explicit sessionmaker, an Engine, or defaults to the process session factory.
    """
    if isinstance(session_factory, Engine):
        factory = create_session_factory(session_factory)
    else:
        factory = session_factory or get_default_session_factory()

    session = factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
