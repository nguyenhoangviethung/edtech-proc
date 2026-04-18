from __future__ import annotations

from typing import Any


def generate_quiz_from_context(context: str, question_count: int = 10) -> dict[str, Any]:
    if not context.strip():
        raise ValueError("Context must not be empty.")

    return {
        "questions": [
            {
                "id": index,
                "question": f"Sample generated question {index}",
                "options": ["A", "B", "C", "D"],
                "answer": "A",
            }
            for index in range(1, question_count + 1)
        ]
    }
