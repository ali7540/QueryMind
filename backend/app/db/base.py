from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Base class for all app-schema SQLAlchemy models."""

    metadata = MetaData(schema="app")
