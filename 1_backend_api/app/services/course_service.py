from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Course, Organization, User, UserRole
from app.schemas.course import CourseCreateRequest


def list_courses(db: Session) -> list[Course]:
    statement = select(Course).order_by(Course.created_at.desc())
    return list(db.scalars(statement).all())


def create_course(db: Session, payload: CourseCreateRequest) -> Course:
    organization = db.get(Organization, payload.organization_id)
    if organization is None:
        raise ValueError("organization_id does not exist.")

    teacher = db.get(User, payload.teacher_id)
    if teacher is None:
        raise ValueError("teacher_id does not exist.")
    if teacher.role != UserRole.TEACHER:
        raise ValueError("teacher_id must belong to a TEACHER account.")
    if teacher.organization_id != payload.organization_id:
        raise ValueError("teacher_id must belong to the same organization_id.")

    course = Course(
        organization_id=payload.organization_id,
        teacher_id=payload.teacher_id,
        title=payload.title,
        description=payload.description,
    )
    db.add(course)
    db.commit()
    db.refresh(course)
    return course
