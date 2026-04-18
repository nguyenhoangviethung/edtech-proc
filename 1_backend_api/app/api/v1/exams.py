from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, status

from app.schemas.exam import ExamCreateRequest, ExamResponse, ExamSubmitRequest, ExamSubmitResponse
from app.services.grading import auto_grade_multiple_choice

router = APIRouter(prefix="/exams", tags=["exams"])


@router.post("/", response_model=ExamResponse, status_code=status.HTTP_201_CREATED)
async def create_exam(payload: ExamCreateRequest) -> ExamResponse:
    now = datetime.now(timezone.utc)
    return ExamResponse(
        id=uuid.uuid4(),
        course_id=payload.course_id,
        title=payload.title,
        exam_mode=payload.exam_mode,
        proctoring_config=payload.proctoring_config,
        quiz_data=payload.quiz_data,
        start_time=payload.start_time,
        end_time=payload.end_time,
        created_at=now,
        updated_at=now,
    )


@router.post("/{exam_id}/submit", response_model=ExamSubmitResponse)
async def submit_exam(exam_id: uuid.UUID, payload: ExamSubmitRequest) -> ExamSubmitResponse:
    score = auto_grade_multiple_choice(payload.student_answers, payload.answer_key)
    return ExamSubmitResponse(
        exam_id=exam_id,
        final_score=score,
        is_flagged=False,
    )
