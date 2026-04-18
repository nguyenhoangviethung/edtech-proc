from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, Field


ExamModeType = Literal["MULTIPLE_CHOICE", "ESSAY_TYPING", "UPLOAD_IMAGE"]


class ExamCreateRequest(BaseModel):
    course_id: uuid.UUID
    title: str = Field(min_length=1, max_length=255)
    exam_mode: ExamModeType
    proctoring_config: dict[str, Any] = Field(default_factory=dict)
    quiz_data: dict[str, Any] = Field(default_factory=dict)
    start_time: datetime
    end_time: datetime


class ExamResponse(BaseModel):
    id: uuid.UUID
    course_id: uuid.UUID
    title: str
    exam_mode: ExamModeType
    proctoring_config: dict[str, Any]
    quiz_data: dict[str, Any]
    start_time: datetime
    end_time: datetime
    created_at: datetime
    updated_at: datetime


class ExamSubmitRequest(BaseModel):
    student_answers: dict[str, Any] = Field(default_factory=dict)
    answer_key: dict[str, Any] = Field(default_factory=dict)


class ExamSubmitResponse(BaseModel):
    exam_id: uuid.UUID
    final_score: Decimal
    is_flagged: bool = False
