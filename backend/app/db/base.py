"""Declarative base, naming conventions, and cross-dialect column types.

PostgreSQL is the production target; SQLite is used for tests and no-Docker local
development. Types below compile correctly on both.
"""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import JSON, MetaData, Numeric, String
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import DeclarativeBase

NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


# JSONB on PostgreSQL, JSON elsewhere.
JSONType = JSONB().with_variant(JSON(), "sqlite")

# Native UUID on PostgreSQL, CHAR(32) elsewhere.
UUIDType = UUID(as_uuid=True).with_variant(String(32), "sqlite")

Numeric10_2 = Numeric(10, 2)
Numeric6_3 = Numeric(6, 3)
Numeric5_4 = Numeric(5, 4)
Numeric4_2 = Numeric(4, 2)
Numeric8_2 = Numeric(8, 2)
Numeric10_4 = Numeric(10, 4)


def utcnow() -> datetime:
    return datetime.now(UTC)
