from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.schemas.course import CourseCreateRequest, CourseResponse
from app.services.course_service import create_course as create_course_service
from app.services.course_service import list_courses as list_courses_service

router = APIRouter(prefix="/courses", tags=["courses"])


@router.get("/", response_model=list[CourseResponse])
async def list_courses(db: Session = Depends(get_db)) -> list[CourseResponse]:
    courses = list_courses_service(db)
    return [
        CourseResponse(
            id=course.id,
            organization_id=course.organization_id,
            teacher_id=course.teacher_id,
            title=course.title,
            description=course.description,
            created_at=course.created_at,
            updated_at=course.updated_at,
        )
        for course in courses
    ]


@router.post("/", response_model=CourseResponse, status_code=status.HTTP_201_CREATED)
async def create_course(payload: CourseCreateRequest, db: Session = Depends(get_db)) -> CourseResponse:
    try:
        course = create_course_service(db, payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return CourseResponse(
        id=course.id,
        organization_id=course.organization_id,
        teacher_id=course.teacher_id,
        title=course.title,
        description=course.description,
        created_at=course.created_at,
        updated_at=course.updated_at,
    )
