from __future__ import annotations

from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass
from time import monotonic

import numpy as np
from sklearn.ensemble import IsolationForest  # type: ignore[import-not-found]

try:
    from .config import (
        ABSENCE_GRACE_FRAMES,
        ABSENCE_IMMEDIATE_FRAMES,
        ABSENCE_PENALTY,
        ALERT_HIGH_MIN,
        ANOMALY_CONTAMINATION,
        ANOMALY_PENALTY,
        ANOMALY_PERSISTENCE_FRAMES,
        ANOMALY_STRONG_SCORE_THRESHOLD,
        ANOMALY_WARNING_FRAMES,
        CALIBRATION_SAMPLES,
        DEFAULT_PROCESS_FPS,
        MAX_PROCESS_FPS,
        MIN_PROCESS_FPS,
        MODE_CONFIGS,
        RISK_MAX,
        RISK_MIN,
        AlertLevel,
        ExamMode,
        MULTIPLE_CHOICE,
        ProctoringState,
        ProctoringThresholds,
        normalize_mode,
    )
    from .detector import FaceMetrics
except ImportError:
    from config import (  # type: ignore
        ABSENCE_GRACE_FRAMES,
        ABSENCE_IMMEDIATE_FRAMES,
        ABSENCE_PENALTY,
        ALERT_HIGH_MIN,
        ANOMALY_CONTAMINATION,
        ANOMALY_PENALTY,
        ANOMALY_PERSISTENCE_FRAMES,
        ANOMALY_STRONG_SCORE_THRESHOLD,
        ANOMALY_WARNING_FRAMES,
        CALIBRATION_SAMPLES,
        DEFAULT_PROCESS_FPS,
        MAX_PROCESS_FPS,
        MIN_PROCESS_FPS,
        MODE_CONFIGS,
        RISK_MAX,
        RISK_MIN,
        AlertLevel,
        ExamMode,
        MULTIPLE_CHOICE,
        ProctoringState,
        ProctoringThresholds,
        normalize_mode,
    )
    from detector import FaceMetrics  # type: ignore


@dataclass(frozen=True, slots=True)
class ProctorSnapshot:
    risk_score: int
    alert_level: str
    status: str
    violation_detected: bool
    mode: str = MULTIPLE_CHOICE
    state: str = ProctoringState.CALIBRATING.value
    calibration_progress: float = 0.0
    sleep_counter: int = 0
    look_away_counter: int = 0
    gaze_glance_counter: int = 0
    anomaly_streak: int = 0
    anomaly_score: float | None = None
    fps: int = DEFAULT_PROCESS_FPS


class ProctoringEngine:
    HIGH_ALERT_SCORE = 70
    MEDIUM_ALERT_SCORE = 30
    GAZE_HEAD_STRAIGHT_YAW_MAX = 15.0
    GAZE_LEFT_THRESHOLD = 0.65
    GAZE_RIGHT_THRESHOLD = 0.35
    GAZE_PERSISTENCE_FRAMES = 4
    GAZE_PENALTY = 3.0

    def __init__(
        self,
        mode: ExamMode | str = ExamMode.MULTIPLE_CHOICE,
        target_fps: int = DEFAULT_PROCESS_FPS,
    ) -> None:
        self.mode: str = normalize_mode(mode)
        self.thresholds: ProctoringThresholds = MODE_CONFIGS[self.mode]
        self.state: ProctoringState = ProctoringState.CALIBRATING

        self.target_fps: int = self._clamp_fps(target_fps)
        self._min_update_interval: float = 1.0 / float(self.target_fps)
        self._last_update_ts: float | None = None

        self.calibration_data: list[list[float]] = []
        self._model: IsolationForest | None = None
        self._fit_future: Future[IsolationForest] | None = None
        self._fit_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="iforest-proctor")

        self.sleep_counter: int = 0
        self.look_away_counter: int = 0
        self.gaze_glance_counter: int = 0
        self.risk_score: float = 0.0
        self.absence_counter: int = 0
        self.anomaly_streak: int = 0

        self._last_snapshot = ProctorSnapshot(
            risk_score=0,
            alert_level=AlertLevel.LOW.value,
            status="CALIBRATING",
            violation_detected=False,
            mode=self.mode,
            state=self.state.value,
            calibration_progress=0.0,
            sleep_counter=0,
            look_away_counter=0,
            gaze_glance_counter=0,
            anomaly_streak=0,
            anomaly_score=None,
            fps=self.target_fps,
        )

    def close(self) -> None:
        self._fit_executor.shutdown(wait=False, cancel_futures=True)

    def __del__(self) -> None:
        try:
            self.close()
        except Exception:
            pass

    def set_target_fps(self, target_fps: int) -> None:
        self.target_fps = self._clamp_fps(target_fps)
        self._min_update_interval = 1.0 / float(self.target_fps)

    def set_mode(self, mode: ExamMode | str) -> None:
        self.mode = normalize_mode(mode)
        self.thresholds = MODE_CONFIGS[self.mode]
        self.sleep_counter = 0
        self.look_away_counter = 0
        self.gaze_glance_counter = 0

    def set_context(self, mode: ExamMode | str) -> None:
        """Compatibility alias for context switching."""
        self.set_mode(mode)

    def reset_calibration(self) -> None:
        if self._fit_future is not None and not self._fit_future.done():
            self._fit_future.cancel()

        self.state = ProctoringState.CALIBRATING
        self.calibration_data.clear()
        self._model = None
        self._fit_future = None

        self.risk_score = 0.0
        self.sleep_counter = 0
        self.look_away_counter = 0
        self.gaze_glance_counter = 0
        self.absence_counter = 0
        self.anomaly_streak = 0

    def is_calibrated(self) -> bool:
        return self.state == ProctoringState.MONITORING and self._model is not None

    def update(
        self,
        metrics_or_ear: FaceMetrics | float | None,
        pitch: float | None = None,
        yaw: float | None = None,
        gaze: float | None = None,
    ) -> ProctorSnapshot:
        if self._should_skip_frame():
            return self._last_snapshot

        self._promote_model_if_ready()

        if metrics_or_ear is None:
            snapshot = self._handle_absence()
            self._last_snapshot = snapshot
            return snapshot

        ear_value, pitch_value, yaw_value, gaze_value = self._normalize_metrics(metrics_or_ear, pitch, yaw, gaze)

        self.absence_counter = 0

        if self.state == ProctoringState.CALIBRATING:
            snapshot = self._update_calibrating(ear_value, pitch_value, yaw_value, gaze_value)
            self._last_snapshot = snapshot
            return snapshot

        status = "FOCUSED"
        violation_detected = False
        event_detected = False
        anomaly_score: float | None = None

        glancing_detected = False
        if abs(yaw_value) <= self.GAZE_HEAD_STRAIGHT_YAW_MAX:
            glancing_detected = gaze_value < self.GAZE_RIGHT_THRESHOLD or gaze_value > self.GAZE_LEFT_THRESHOLD

        if glancing_detected:
            self.gaze_glance_counter += 1
        else:
            self.gaze_glance_counter = max(0, self.gaze_glance_counter - 1)

        if self.gaze_glance_counter >= self.GAZE_PERSISTENCE_FRAMES:
            self.risk_score += self.GAZE_PENALTY
            status = "EYE_GLANCING"
            event_detected = True

        if ear_value < self.thresholds.ear_threshold:
            self.sleep_counter += 1
        else:
            self.sleep_counter = 0

        looking_away = abs(yaw_value) > self.thresholds.yaw_threshold
        looking_down = pitch_value < self.thresholds.pitch_threshold

        if looking_away or looking_down:
            self.look_away_counter += 1
        else:
            self.look_away_counter = 0

        if self.sleep_counter >= self.thresholds.sleep_frames:
            status = "SLEEP_RISK"
            violation_detected = True
            self.risk_score += self.thresholds.sleep_penalty
            event_detected = True

        if self.look_away_counter >= self.thresholds.look_away_frames:
            status = "LOOKING_DOWN" if looking_down else "LOOKING_AWAY"
            violation_detected = True
            self.risk_score += self.thresholds.away_penalty
            event_detected = True

        if self._model is not None:
            sample = np.array([[ear_value, pitch_value, yaw_value, gaze_value]], dtype=np.float64)
            prediction = int(self._model.predict(sample)[0])
            anomaly_score = float(self._model.decision_function(sample)[0])

            strong_anomaly = prediction == -1 and anomaly_score <= ANOMALY_STRONG_SCORE_THRESHOLD

            if strong_anomaly:
                self.anomaly_streak += 1
            else:
                self.anomaly_streak = max(0, self.anomaly_streak - 1)

            if self.anomaly_streak >= ANOMALY_WARNING_FRAMES and status == "FOCUSED":
                status = "ANOMALY_WARNING"

            if self.anomaly_streak >= ANOMALY_PERSISTENCE_FRAMES:
                self.risk_score += ANOMALY_PENALTY
                if status in {"FOCUSED", "ANOMALY_WARNING"}:
                    status = "ANOMALOUS_BEHAVIOR"
                event_detected = True
        else:
            self.anomaly_streak = 0

        if not event_detected:
            self.risk_score = max(float(RISK_MIN), self.risk_score - self.thresholds.decay_penalty)

        self.risk_score = max(float(RISK_MIN), min(float(RISK_MAX), self.risk_score))
        risk_int = int(self.risk_score)

        snapshot = ProctorSnapshot(
            risk_score=risk_int,
            alert_level=self._to_alert_level(risk_int).value,
            status=status,
            violation_detected=violation_detected or risk_int >= ALERT_HIGH_MIN,
            mode=self.mode,
            state=self.state.value,
            calibration_progress=1.0,
            sleep_counter=self.sleep_counter,
            look_away_counter=self.look_away_counter,
            gaze_glance_counter=self.gaze_glance_counter,
            anomaly_streak=self.anomaly_streak,
            anomaly_score=anomaly_score,
            fps=self.target_fps,
        )
        self._last_snapshot = snapshot
        return snapshot

    def _update_calibrating(
        self,
        ear_value: float,
        pitch_value: float,
        yaw_value: float,
        gaze_value: float,
    ) -> ProctorSnapshot:
        if len(self.calibration_data) < CALIBRATION_SAMPLES:
            self.calibration_data.append([ear_value, pitch_value, yaw_value, gaze_value])

        if len(self.calibration_data) >= CALIBRATION_SAMPLES and self._fit_future is None and self._model is None:
            training_data = np.asarray(self.calibration_data, dtype=np.float64)
            self._fit_future = self._fit_executor.submit(self._fit_isolation_forest, training_data)

        self.risk_score = 0.0
        self.sleep_counter = 0
        self.look_away_counter = 0
        self.gaze_glance_counter = 0
        self.anomaly_streak = 0

        progress = min(1.0, len(self.calibration_data) / float(CALIBRATION_SAMPLES))
        return ProctorSnapshot(
            risk_score=0,
            alert_level=AlertLevel.LOW.value,
            status="CALIBRATING",
            violation_detected=False,
            mode=self.mode,
            state=self.state.value,
            calibration_progress=progress,
            sleep_counter=0,
            look_away_counter=0,
            gaze_glance_counter=0,
            anomaly_streak=0,
            anomaly_score=None,
            fps=self.target_fps,
        )

    def _promote_model_if_ready(self) -> None:
        if self._fit_future is None:
            return

        if not self._fit_future.done():
            return

        try:
            self._model = self._fit_future.result()
            self.state = ProctoringState.MONITORING
        except Exception:
            self.state = ProctoringState.CALIBRATING
            self._model = None
            self.calibration_data.clear()
        finally:
            self._fit_future = None

    def _handle_absence(self) -> ProctorSnapshot:
        self.absence_counter += 1

        if self.state == ProctoringState.CALIBRATING:
            progress = min(1.0, len(self.calibration_data) / float(CALIBRATION_SAMPLES))
            return ProctorSnapshot(
                risk_score=0,
                alert_level=AlertLevel.LOW.value,
                status="CALIBRATING_NO_FACE",
                violation_detected=False,
                mode=self.mode,
                state=self.state.value,
                calibration_progress=progress,
                sleep_counter=0,
                look_away_counter=0,
                gaze_glance_counter=0,
                anomaly_streak=0,
                anomaly_score=None,
                fps=self.target_fps,
            )

        status = "ABSENT_GRACE"
        if self.absence_counter > ABSENCE_GRACE_FRAMES:
            self.risk_score += ABSENCE_PENALTY
            status = "ABSENT"

        self.risk_score = max(float(RISK_MIN), min(float(RISK_MAX), self.risk_score))
        risk_int = int(self.risk_score)
        violation = self.absence_counter >= ABSENCE_IMMEDIATE_FRAMES or risk_int >= ALERT_HIGH_MIN

        return ProctorSnapshot(
            risk_score=risk_int,
            alert_level=self._to_alert_level(risk_int).value,
            status=status,
            violation_detected=violation,
            mode=self.mode,
            state=self.state.value,
            calibration_progress=1.0 if self.state == ProctoringState.MONITORING else 0.0,
            sleep_counter=0,
            look_away_counter=0,
            gaze_glance_counter=0,
            anomaly_streak=self.anomaly_streak,
            anomaly_score=None,
            fps=self.target_fps,
        )

    @staticmethod
    def _fit_isolation_forest(data: np.ndarray) -> IsolationForest:
        model = IsolationForest(
            n_estimators=100,
            contamination=ANOMALY_CONTAMINATION,
            random_state=42,
            n_jobs=1,
        )
        model.fit(data)
        return model

    def _should_skip_frame(self) -> bool:
        now = monotonic()
        if self._last_update_ts is None:
            self._last_update_ts = now
            return False

        if (now - self._last_update_ts) < self._min_update_interval:
            return True

        self._last_update_ts = now
        return False

    @staticmethod
    def _normalize_metrics(
        metrics_or_ear: FaceMetrics | float,
        pitch: float | None,
        yaw: float | None,
        gaze: float | None,
    ) -> tuple[float, float, float, float]:
        if isinstance(metrics_or_ear, FaceMetrics):
            return (
                float(metrics_or_ear.ear),
                float(metrics_or_ear.pitch),
                float(metrics_or_ear.yaw),
                float(metrics_or_ear.gaze),
            )

        if pitch is None or yaw is None:
            raise TypeError("When using scalar inputs, update expects (ear, pitch, yaw).")

        return float(metrics_or_ear), float(pitch), float(yaw), 0.5 if gaze is None else float(gaze)

    @staticmethod
    def _clamp_fps(raw_fps: int) -> int:
        return max(MIN_PROCESS_FPS, min(MAX_PROCESS_FPS, int(raw_fps)))

    def _to_alert_level(self, risk_score: int) -> AlertLevel:
        if risk_score >= self.HIGH_ALERT_SCORE:
            return AlertLevel.HIGH
        if risk_score >= self.MEDIUM_ALERT_SCORE:
            return AlertLevel.MEDIUM
        return AlertLevel.LOW
