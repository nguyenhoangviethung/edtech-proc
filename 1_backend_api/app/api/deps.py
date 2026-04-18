from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.core.database import get_db


async def get_current_user_claims() -> dict[str, Any]:
    """Placeholder dependency for authenticated user claims."""
    return {
        "sub": "demo-user",
        "role": "GUEST",
    }


DBSession = Session
__all__ = ["get_db", "get_current_user_claims", "DBSession"]
