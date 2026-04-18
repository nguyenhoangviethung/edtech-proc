from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from typing import Any


def auto_grade_multiple_choice(student_answers: dict[str, Any], answer_key: dict[str, Any]) -> Decimal:
    if not answer_key:
        return Decimal("0.00")

    total = len(answer_key)
    correct = sum(1 for key, value in answer_key.items() if student_answers.get(key) == value)
    score = (Decimal(correct) / Decimal(total)) * Decimal("100")
    return score.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
