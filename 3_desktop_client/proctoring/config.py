from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class ExamMode(str, Enum):
    MULTIPLE_CHOICE = "MULTIPLE_CHOICE"
    MATH_REASONING = "MATH_REASONING"
    HANDWRITTEN_ESSAY = "HANDWRITTEN_ESSAY"


class AlertLevel(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


class ProctoringState(str, Enum):
    CALIBRATING = "CALIBRATING"
    MONITORING = "MONITORING"


@dataclass(frozen=True, slots=True)
class ModeThresholds:
    pitch_range: tuple[float, float]
    yaw_range: tuple[float, float]
    ear_min: float
    penalty_rate: int
    decay_rate: int


@dataclass(frozen=True, slots=True)
class ProctoringThresholds:
    ear_threshold: float
    yaw_threshold: float
    pitch_threshold: float
    sleep_frames: int
    look_away_frames: int
    sleep_penalty: float
    away_penalty: float
    decay_penalty: float


MODE_THRESHOLDS: dict[ExamMode, ModeThresholds] = {
    ExamMode.MULTIPLE_CHOICE: ModeThresholds(
        pitch_range=(-15.0, 15.0),
        yaw_range=(-15.0, 15.0),
        ear_min=0.22,
        penalty_rate=15,
        decay_rate=5,
    ),
    ExamMode.MATH_REASONING: ModeThresholds(
        pitch_range=(-35.0, 15.0),
        yaw_range=(-25.0, 25.0),
        ear_min=0.18,
        penalty_rate=10,
        decay_rate=8,
    ),
    ExamMode.HANDWRITTEN_ESSAY: ModeThresholds(
        pitch_range=(-70.0, 15.0),
        yaw_range=(-30.0, 30.0),
        ear_min=0.15,
        penalty_rate=5,
        decay_rate=10,
    ),
}


RISK_MIN: int = 0
RISK_MAX: int = 100
ALERT_HIGH_MIN: int = 80
ALERT_MEDIUM_MIN: int = 40

CALIBRATION_SAMPLES: int = 300

MIN_PROCESS_FPS: int = 15
MAX_PROCESS_FPS: int = 30
DEFAULT_PROCESS_FPS: int = 20

ANOMALY_CONTAMINATION: float = 0.05
ANOMALY_WARNING_FRAMES: int = 8
ANOMALY_PERSISTENCE_FRAMES: int = 12
ANOMALY_STRONG_SCORE_THRESHOLD: float = -0.1
ANOMALY_PENALTY: float = 4.0

ABSENCE_PENALTY: float = 10.0
ABSENCE_GRACE_FRAMES: int = 6
ABSENCE_IMMEDIATE_FRAMES: int = 12


MULTIPLE_CHOICE: str = ExamMode.MULTIPLE_CHOICE.value
MATH_REASONING: str = ExamMode.MATH_REASONING.value
HANDWRITTEN_ESSAY: str = ExamMode.HANDWRITTEN_ESSAY.value
ESSAY_TYPING: str = "ESSAY_TYPING"

MODE_CONFIGS: dict[str, ProctoringThresholds] = {
    MULTIPLE_CHOICE: ProctoringThresholds(
        ear_threshold=0.22,
        yaw_threshold=15.0,
        pitch_threshold=-15.0,
        sleep_frames=15,
        look_away_frames=20,
        sleep_penalty=2.0,
        away_penalty=1.2,
        decay_penalty=0.25,
    ),
    MATH_REASONING: ProctoringThresholds(
        ear_threshold=0.18,
        yaw_threshold=25.0,
        pitch_threshold=-35.0,
        sleep_frames=15,
        look_away_frames=22,
        sleep_penalty=1.5,
        away_penalty=1.0,
        decay_penalty=0.35,
    ),
    HANDWRITTEN_ESSAY: ProctoringThresholds(
        ear_threshold=0.15,
        yaw_threshold=30.0,
        pitch_threshold=-70.0,
        sleep_frames=15,
        look_away_frames=25,
        sleep_penalty=1.0,
        away_penalty=0.7,
        decay_penalty=0.45,
    ),
    ESSAY_TYPING: ProctoringThresholds(
        ear_threshold=0.15,
        yaw_threshold=30.0,
        pitch_threshold=-70.0,
        sleep_frames=15,
        look_away_frames=25,
        sleep_penalty=1.0,
        away_penalty=0.7,
        decay_penalty=0.45,
    ),
}


def normalize_mode(mode: str | ExamMode | None) -> str:
    if mode is None:
        return MULTIPLE_CHOICE

    if isinstance(mode, ExamMode):
        return mode.value

    normalized = mode.strip().upper()
    if normalized in MODE_CONFIGS:
        return normalized

    # Compatibility aliases.
    alias_map = {
        "ESSAY": ESSAY_TYPING,
        "HANDWRITTEN": HANDWRITTEN_ESSAY,
        "HANDWRITTEN_ESSAY": HANDWRITTEN_ESSAY,
    }
    return alias_map.get(normalized, MULTIPLE_CHOICE)
