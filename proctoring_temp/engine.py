from __future__ import annotations

from dataclasses import dataclass

from .config import MODE_CONFIGS, MULTIPLE_CHOICE, ProctoringThresholds, normalize_mode


@dataclass
class ProctoringSnapshot:
    mode: str
    status: str
    risk_score: int
    alert_level: str
    violation_detected: bool
    sleep_counter: int
    look_away_counter: int


class ProctoringEngine:
    """State machine for mode-aware proctoring risk scoring."""

    def __init__(self, mode: str = MULTIPLE_CHOICE) -> None:
        self.mode = normalize_mode(mode)
        self.thresholds: ProctoringThresholds = MODE_CONFIGS[self.mode]

        self.sleep_counter = 0
        self.look_away_counter = 0
        self.risk_score = 0.0

    def set_mode(self, mode: str) -> None:
        self.mode = normalize_mode(mode)
        self.thresholds = MODE_CONFIGS[self.mode]
        self.sleep_counter = 0
        self.look_away_counter = 0

    def update(self, ear: float, pitch: float, yaw: float) -> ProctoringSnapshot:
        status = "FOCUSED"
        violation_detected = False

        if ear < self.thresholds.ear_threshold:
            self.sleep_counter += 1
        else:
            self.sleep_counter = 0

        looking_away = abs(yaw) > self.thresholds.yaw_threshold
        looking_down = pitch < self.thresholds.pitch_threshold

        if looking_away or looking_down:
            self.look_away_counter += 1
        else:
            self.look_away_counter = 0

        if self.sleep_counter >= self.thresholds.sleep_frames:
            status = "SLEEP_RISK"
            violation_detected = True
            self.risk_score += 2.0

        if self.look_away_counter >= self.thresholds.look_away_frames:
            status = "LOOKING_DOWN" if looking_down else "LOOKING_AWAY"
            violation_detected = True
            self.risk_score += 1.2

        if not violation_detected:
            self.risk_score = max(0.0, self.risk_score - 0.25)

        self.risk_score = max(0.0, min(100.0, self.risk_score))

        if self.risk_score >= 70:
            alert_level = "HIGH"
        elif self.risk_score >= 30:
            alert_level = "MEDIUM"
        else:
            alert_level = "LOW"

        return ProctoringSnapshot(
            mode=self.mode,
            status=status,
            risk_score=int(self.risk_score),
            alert_level=alert_level,
            violation_detected=violation_detected,
            sleep_counter=self.sleep_counter,
            look_away_counter=self.look_away_counter,
        )
