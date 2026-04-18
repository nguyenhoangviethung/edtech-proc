from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class ProctoringEvent(BaseModel):
    violation_type: str = Field(min_length=1, max_length=100)
    risk_score: int = Field(ge=0, le=100)
    metadata: dict[str, Any] = Field(default_factory=dict)
    snapshot_url: str | None = None
    timestamp: datetime | None = None
