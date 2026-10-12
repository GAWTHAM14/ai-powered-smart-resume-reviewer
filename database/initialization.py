"""Database initialization and schema creation utilities."""

from typing import Optional

from sqlalchemy import Engine

from database.base import Base
from database.connection import get_default_engine
# Ensure models are imported so their metadata is registered with Base
import database.models  # noqa: F401


def init_db(engine: Optional[Engine] = None) -> None:
    """Initialize database tables according to the declared models.

    Args:
        engine: Optional Engine instance. If None, uses default engine.
    """
    target_engine = engine or get_default_engine()
    Base.metadata.create_all(bind=target_engine)


def drop_db(engine: Optional[Engine] = None) -> None:
    """Drop all tables in the database (primarily used for test cleanup)."""
    target_engine = engine or get_default_engine()
    Base.metadata.drop_all(bind=target_engine)
