from __future__ import annotations

from dataclasses import dataclass


MULTIPLE_CHOICE = "MULTIPLE_CHOICE"
ESSAY_TYPING = "ESSAY_TYPING"


@dataclass(frozen=True)
class ProctoringThresholds:
    ear_threshold: float
    yaw_threshold: float
    pitch_threshold: float
    sleep_frames: int
    look_away_frames: int


MODE_CONFIGS: dict[str, ProctoringThresholds] = {
    MULTIPLE_CHOICE: ProctoringThresholds(
        ear_threshold=0.20,
        yaw_threshold=15.0,
        pitch_threshold=-10.0,
        sleep_frames=15,
        look_away_frames=20,
    ),
    ESSAY_TYPING: ProctoringThresholds(
        ear_threshold=0.20,
        yaw_threshold=20.0,
        pitch_threshold=-25.0,
        sleep_frames=15,
        look_away_frames=25,
    ),
}


def normalize_mode(mode: str | None) -> str:
    if not mode:
        return MULTIPLE_CHOICE

    normalized = mode.strip().upper()
    if normalized in MODE_CONFIGS:
        return normalized
    return MULTIPLE_CHOICE
