from __future__ import annotations

import argparse
from pathlib import Path
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.database import SessionLocal, engine
from app.core.security import hash_password
from app.models import (
    Base,
    Course,
    CourseEnrollment,
    Exam,
    ExamAttempt,
    ExamMode,
    Material,
    Organization,
    ProctoringLog,
    User,
    UserRole,
    UserStatus,
)

SEED_ORG_DOMAIN = "demo.edu"
RESET_STATEMENT = text(
    "TRUNCATE TABLE proctoring_logs, exam_attempts, course_enrollments, materials, exams, courses, users, organizations RESTART IDENTITY CASCADE"
)


def build_mock_data(session: Session) -> None:
    existing_org = session.query(Organization).filter(Organization.domain == SEED_ORG_DOMAIN).one_or_none()
    if existing_org is not None:
        print(f"Mock data already exists for domain {SEED_ORG_DOMAIN}. Use --reset to recreate it.")
        return

    now = datetime.now(timezone.utc)

    organization = Organization(
        name="Demo University",
        domain=SEED_ORG_DOMAIN,
    )

    superadmin = User(
        organization=organization,
        email="superadmin@demo.edu",
        password_hash=hash_password("DemoPass123!"),
        full_name="Demo Super Admin",
        role=UserRole.SUPERADMIN,
        status=UserStatus.ACTIVE,
    )
    admin = User(
        organization=organization,
        email="admin@demo.edu",
        password_hash=hash_password("DemoPass123!"),
        full_name="Demo Admin",
        role=UserRole.ADMIN,
        status=UserStatus.ACTIVE,
    )
    teacher = User(
        organization=organization,
        email="teacher@demo.edu",
        password_hash=hash_password("DemoPass123!"),
        full_name="Demo Teacher",
        role=UserRole.TEACHER,
        status=UserStatus.ACTIVE,
    )
    student_one = User(
        organization=organization,
        email="student1@demo.edu",
        password_hash=hash_password("DemoPass123!"),
        full_name="Demo Student One",
        role=UserRole.STUDENT,
        status=UserStatus.ACTIVE,
    )
    student_two = User(
        organization=organization,
        email="student2@demo.edu",
        password_hash=hash_password("DemoPass123!"),
        full_name="Demo Student Two",
        role=UserRole.STUDENT,
        status=UserStatus.ACTIVE,
    )

    course_one = Course(
        organization=organization,
        teacher=teacher,
        title="RAG & Proctoring Foundations",
        description="Core demo course for FastAPI, RAG, and WebSocket proctoring flows.",
    )
    course_two = Course(
        organization=organization,
        teacher=teacher,
        title="Secure Assessment Operations",
        description="Operational course covering RBAC, evidence capture, and exam review.",
    )

    course_one.enrollments.extend(
        [
            CourseEnrollment(student=student_one),
            CourseEnrollment(student=student_two),
        ]
    )
    course_two.enrollments.extend(
        [
            CourseEnrollment(student=student_one),
            CourseEnrollment(student=student_two),
        ]
    )

    course_one.materials.extend(
        [
            Material(
                title="Lecture 01 - RAG Overview",
                file_url="https://example.com/materials/rag-overview.pdf",
                type="PDF",
                extracted_text="RAG combines retrieval and generation to improve quiz quality.",
            ),
            Material(
                title="Lecture 02 - WebSocket Ingest",
                file_url="https://example.com/materials/websocket-ingest.pdf",
                type="PDF",
                extracted_text="Metadata-only streams reduce load on the backend.",
            ),
        ]
    )
    course_two.materials.append(
        Material(
            title="Assessment Policy Handbook",
            file_url="https://example.com/materials/assessment-policy.pdf",
            type="PDF",
            extracted_text="Students must use the desktop lockdown client during exams.",
        )
    )

    exam_one = Exam(
        course=course_one,
        title="Mock Midterm - Multiple Choice",
        exam_mode=ExamMode.MULTIPLE_CHOICE,
        proctoring_config={
            "risk_score_threshold": 80,
            "block_task_switching": True,
            "multi_monitor_allowed": False,
            "snapshot_on_high_risk": True,
        },
        quiz_data={
            "title": "Mock Midterm - Multiple Choice",
            "questions": [
                {
                    "id": 1,
                    "question": "What is the main purpose of RAG?",
                    "options": [
                        "Render audio graphs",
                        "Retrieve context before generation",
                        "Replace SQL databases",
                        "Block all browsers",
                    ],
                    "answer": "Retrieve context before generation",
                },
                {
                    "id": 2,
                    "question": "What should the WebSocket stream send?",
                    "options": [
                        "Full raw video frames",
                        "Only metadata events",
                        "Database dumps",
                        "OS kernel logs",
                    ],
                    "answer": "Only metadata events",
                },
            ],
        },
        start_time=now + timedelta(days=1),
        end_time=now + timedelta(days=1, hours=2),
    )
    exam_two = Exam(
        course=course_two,
        title="Mock Final - Essay Typing",
        exam_mode=ExamMode.ESSAY_TYPING,
        proctoring_config={
            "risk_score_threshold": 75,
            "block_task_switching": True,
            "multi_monitor_allowed": False,
            "snapshot_on_high_risk": True,
        },
        quiz_data={
            "title": "Mock Final - Essay Typing",
            "instructions": ["Answer in full sentences.", "Justify each control boundary."],
        },
        start_time=now + timedelta(days=2),
        end_time=now + timedelta(days=2, hours=3),
    )

    attempt_one = ExamAttempt(
        exam=exam_one,
        student=student_one,
        started_at=now - timedelta(minutes=25),
        submitted_at=now - timedelta(minutes=3),
        student_answers={"1": "Retrieve context before generation", "2": "Only metadata events"},
        final_score=Decimal("95.00"),
        is_flagged=False,
    )
    attempt_two = ExamAttempt(
        exam=exam_one,
        student=student_two,
        started_at=now - timedelta(minutes=30),
        submitted_at=now - timedelta(minutes=2),
        student_answers={"1": "Retrieve context before generation", "2": "Full raw video frames"},
        final_score=Decimal("50.00"),
        is_flagged=True,
    )

    attempt_one.proctoring_logs.extend(
        [
            ProctoringLog(
                violation_type="LOOKING_AWAY",
                risk_score=22,
                event_metadata={"ear": 0.23, "pitch": 4.1, "yaw": 6.0},
                snapshot_url=None,
            ),
            ProctoringLog(
                violation_type="NORMAL",
                risk_score=12,
                event_metadata={"ear": 0.29, "pitch": 2.0, "yaw": 1.2},
                snapshot_url=None,
            ),
        ]
    )
    attempt_two.proctoring_logs.extend(
        [
            ProctoringLog(
                violation_type="TAB_SWITCHED",
                risk_score=88,
                event_metadata={"ear": 0.17, "pitch": 7.8, "yaw": 24.2},
                snapshot_url="https://example.com/evidence/tab-switched-1.jpg",
            ),
            ProctoringLog(
                violation_type="LOOKING_AWAY",
                risk_score=91,
                event_metadata={"ear": 0.13, "pitch": 9.2, "yaw": 31.5},
                snapshot_url="https://example.com/evidence/look-away-1.jpg",
            ),
            ProctoringLog(
                violation_type="ABSENT",
                risk_score=80,
                event_metadata={"ear": 0.10, "pitch": 12.0, "yaw": 40.0},
                snapshot_url="https://example.com/evidence/absent-1.jpg",
            ),
        ]
    )

    session.add_all(
        [
            organization,
            superadmin,
            admin,
            teacher,
            student_one,
            student_two,
            course_one,
            course_two,
            exam_one,
            exam_two,
            attempt_one,
            attempt_two,
        ]
    )
    session.commit()
    print("Mock data seeded successfully for Demo University.")


def reset_database(session: Session) -> None:
    session.execute(RESET_STATEMENT)
    session.commit()
    print("Database reset successfully.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed mock data into the PostgreSQL database.")
    parser.add_argument("--reset", action="store_true", help="Delete existing data before seeding.")
    args = parser.parse_args()

    Base.metadata.create_all(bind=engine)

    with SessionLocal() as session:
        if args.reset:
            reset_database(session)
        build_mock_data(session)


if __name__ == "__main__":
    main()
