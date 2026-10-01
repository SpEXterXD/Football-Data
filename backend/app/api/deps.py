"""Shared API dependencies and pagination helpers."""

from __future__ import annotations

from fastapi import Query

from app.core.config import get_settings
from app.schemas.api import PagedOut


def pagination_params(
    page: int = Query(1, ge=1),
    per_page: int | None = Query(None, ge=1),
) -> tuple[int, int]:
    settings = get_settings()
    return page, min(per_page or settings.api_pagination_default_per_page, settings.api_pagination_max_per_page)


def paginate(items: list, page: int, per_page: int) -> PagedOut:
    total = len(items)
    start = (page - 1) * per_page
    return PagedOut(results=items[start : start + per_page], page=page, per_page=per_page, total=total)
