from __future__ import annotations

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import func, select

from app.core.database import SessionLocal, engine
from app.models import Base, Course, Exam, ExamAttempt, Material, Organization, ProctoringLog, User

EXPECTED_COUNTS = {
    "organizations": 1,
    "users": 5,
    "courses": 2,
    "materials": 3,
    "exams": 2,
    "attempts": 2,
    "logs": 5,
}
SEED_ORG_DOMAIN = "demo.edu"


def count_rows(session, statement) -> int:
    value = session.scalar(statement)
    return int(value or 0)


def main() -> None:
    Base.metadata.create_all(bind=engine)

    with SessionLocal() as session:
        org_count = count_rows(
            session,
            select(func.count(Organization.id)).where(Organization.domain == SEED_ORG_DOMAIN),
        )
        if org_count == 0:
            raise SystemExit("Mock data not found. Run scripts/seed_mock_data.py first.")

        user_count = count_rows(
            session,
            select(func.count(User.id)).join(Organization).where(Organization.domain == SEED_ORG_DOMAIN),
        )
        course_count = count_rows(
            session,
            select(func.count(Course.id)).join(Organization).where(Organization.domain == SEED_ORG_DOMAIN),
        )
        material_count = count_rows(
            session,
            select(func.count(Material.id)).join(Course).join(Organization).where(Organization.domain == SEED_ORG_DOMAIN),
        )
        exam_count = count_rows(
            session,
            select(func.count(Exam.id)).join(Course).join(Organization).where(Organization.domain == SEED_ORG_DOMAIN),
        )
        attempt_count = count_rows(
            session,
            select(func.count(ExamAttempt.id)).join(Exam).join(Course).join(Organization).where(Organization.domain == SEED_ORG_DOMAIN),
        )
        log_count = count_rows(
            session,
            select(func.count(ProctoringLog.id)).join(ExamAttempt).join(Exam).join(Course).join(Organization).where(Organization.domain == SEED_ORG_DOMAIN),
        )

        actual_counts = {
            "organizations": org_count,
            "users": user_count,
            "courses": course_count,
            "materials": material_count,
            "exams": exam_count,
            "attempts": attempt_count,
            "logs": log_count,
        }

        print("Mock data verification:")
        for label, value in actual_counts.items():
            print(f"- {label}: {value}")

        mismatches = [
            f"{label} expected {expected} got {actual_counts[label]}"
            for label, expected in EXPECTED_COUNTS.items()
            if actual_counts[label] < expected
        ]
        if mismatches:
            raise SystemExit("Verification failed: " + "; ".join(mismatches))

        print("Verification passed.")


if __name__ == "__main__":
    main()
