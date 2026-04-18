from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class CourseCreateRequest(BaseModel):
    organization_id: uuid.UUID
    teacher_id: uuid.UUID
    title: str = Field(min_length=1, max_length=255)
    description: str | None = None


class CourseResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    teacher_id: uuid.UUID
    title: str
    description: str | None = None
    created_at: datetime
    updated_at: datetime
