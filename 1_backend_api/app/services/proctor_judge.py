from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, Literal

from fastapi import Depends
from openai import AsyncOpenAI
from pydantic import BaseModel, Field, ValidationError

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)

_ALLOWED_VERDICTS = {"CLEAN", "WARNING", "VIOLATION"}
_SUSPICIOUS_OBJECTS = {
    "PHONE",
    "MOBILE",
    "CELL_PHONE",
    "TABLET",
    "BOOK",
    "NOTES",
    "SECOND_MONITOR",
    "SECOND_SCREEN",
    "ANOTHER_PERSON",
    "PERSON",
}


class DebatePayload(BaseModel):
    prosecutor_argument: str
    defender_argument: str
    prosecutor_evidence: list[str] = Field(default_factory=list)
    defender_evidence: list[str] = Field(default_factory=list)


class ProctorJudgeResult(BaseModel):
    verdict: Literal["CLEAN", "WARNING", "VIOLATION"]
    confidence_score: float = Field(ge=0.0, le=1.0)
    reasoning_summary: str = Field(min_length=1, max_length=2000)


class ProctorJudgeService:
    """LLM-powered multi-agent debate service for explainable proctoring verdicts."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client: AsyncOpenAI | None = None

        if settings.proctor_judge_enabled and settings.openai_api_key:
            self._client = AsyncOpenAI(
                api_key=settings.openai_api_key,
                timeout=settings.proctor_judge_timeout_seconds,
            )

    async def evaluate_violation(
        self,
        raw_logs: list[dict[str, Any]],
        exam_metadata: dict[str, Any],
    ) -> dict[str, Any]:
        incident_summary = self._build_incident_summary(raw_logs, exam_metadata)

        if not self._settings.proctor_judge_enabled:
            return self._fallback_verdict(
                raw_logs,
                incident_summary,
                "LLM judge disabled by configuration; used hard-coded engine fallback.",
            )

        if self._client is None:
            return self._fallback_verdict(
                raw_logs,
                incident_summary,
                "Missing OPENAI_API_KEY; used hard-coded engine fallback.",
            )

        try:
            debate = await self._run_debate(raw_logs, exam_metadata, incident_summary)
            judged = await self._run_judge(raw_logs, exam_metadata, incident_summary, debate)
            return judged.model_dump()
        except (asyncio.TimeoutError, json.JSONDecodeError, ValidationError, ValueError) as exc:
            logger.warning("ProctorJudge fallback activated due to recoverable LLM error: %s", exc)
        except Exception as exc:
            logger.exception("ProctorJudge fallback activated due to unexpected LLM failure: %s", exc)

        return self._fallback_verdict(
            raw_logs,
            incident_summary,
            "LLM call failed or timed out; used hard-coded engine fallback.",
        )

    async def _run_debate(
        self,
        raw_logs: list[dict[str, Any]],
        exam_metadata: dict[str, Any],
        incident_summary: str,
    ) -> DebatePayload:
        compact_logs = self._compact_logs(raw_logs)

        system_prompt = (
            "You are running an internal two-agent debate for online exam proctoring. "
            "Agent 1 is the Prosecutor: strict security mindset, interprets anomalies as intentional violations. "
            "Agent 2 is the Defender: fairness mindset, proposes context-based explanations for anomalies "
            "(exam type, environment, stress, temporary posture changes). "
            "Return valid JSON with keys prosecutor_argument, defender_argument, prosecutor_evidence, defender_evidence. "
            "Use concise evidence statements in each evidence list."
        )

        user_payload = {
            "incident_summary": incident_summary,
            "exam_metadata": exam_metadata,
            "raw_logs": compact_logs,
        }

        payload = await self._chat_json(
            messages=[
                {"role": "system", "content": system_prompt},
                {
                    "role": "user",
                    "content": json.dumps(user_payload, ensure_ascii=False),
                },
            ]
        )
        return DebatePayload.model_validate(payload)

    async def _run_judge(
        self,
        raw_logs: list[dict[str, Any]],
        exam_metadata: dict[str, Any],
        incident_summary: str,
        debate: DebatePayload,
    ) -> ProctorJudgeResult:
        compact_logs = self._compact_logs(raw_logs)

        judge_system_prompt = (
            "You are the final judge for an AI proctoring dispute. "
            "Read Prosecutor and Defender arguments, compare against exam rules and telemetry, then decide final verdict. "
            "You must return JSON with: verdict (CLEAN|WARNING|VIOLATION), confidence_score (0.0-1.0), reasoning_summary. "
            "Be strict but fair. Use WARNING when evidence is suspicious but not conclusive."
        )

        judge_payload = {
            "incident_summary": incident_summary,
            "exam_metadata": exam_metadata,
            "raw_logs": compact_logs,
            "prosecutor_argument": debate.prosecutor_argument,
            "defender_argument": debate.defender_argument,
            "prosecutor_evidence": debate.prosecutor_evidence,
            "defender_evidence": debate.defender_evidence,
        }

        payload = await self._chat_json(
            messages=[
                {"role": "system", "content": judge_system_prompt},
                {"role": "user", "content": json.dumps(judge_payload, ensure_ascii=False)},
            ]
        )

        return self._normalize_judge_result(payload)

    async def _chat_json(self, messages: list[dict[str, str]]) -> dict[str, Any]:
        if self._client is None:
            raise ValueError("OpenAI client is not configured.")

        response = await asyncio.wait_for(
            self._client.chat.completions.create(
                model=self._settings.proctor_judge_model or self._settings.openai_model,
                messages=messages,
                temperature=self._settings.proctor_judge_temperature,
                response_format={"type": "json_object"},
            ),
            timeout=self._settings.proctor_judge_timeout_seconds,
        )

        content = response.choices[0].message.content if response.choices else None
        if not content:
            raise ValueError("OpenAI returned empty content.")

        payload = json.loads(content)
        if not isinstance(payload, dict):
            raise ValueError("OpenAI JSON payload is not an object.")
        return payload

    def _normalize_judge_result(self, payload: dict[str, Any]) -> ProctorJudgeResult:
        verdict_raw = str(payload.get("verdict", "WARNING")).strip().upper()
        verdict = verdict_raw if verdict_raw in _ALLOWED_VERDICTS else "WARNING"

        confidence = self._normalize_confidence(payload.get("confidence_score", 0.5))

        reasoning = str(payload.get("reasoning_summary", "Insufficient explanation from judge.")).strip()
        if not reasoning:
            reasoning = "Insufficient explanation from judge."

        return ProctorJudgeResult(
            verdict=verdict,
            confidence_score=confidence,
            reasoning_summary=reasoning,
        )

    def _fallback_verdict(
        self,
        raw_logs: list[dict[str, Any]],
        incident_summary: str,
        fallback_reason: str,
    ) -> dict[str, Any]:
        high_risk_events = 0
        medium_risk_events = 0
        severe_status_events = 0
        suspicious_object_events = 0
        prolonged_away_seconds = 0.0

        for event in raw_logs:
            risk_score = self._safe_float(event.get("risk_score"), 0.0)
            status = str(event.get("status", "")).upper()
            violation_type = str(event.get("violation_type", "")).upper()
            duration = self._extract_duration_seconds(event)

            if risk_score >= 80.0:
                high_risk_events += 1
            elif risk_score >= 50.0:
                medium_risk_events += 1

            if status in {"ABSENT", "SLEEP_RISK", "LOOKING_AWAY", "LOOKING_DOWN", "ANOMALOUS_BEHAVIOR"}:
                severe_status_events += 1

            if violation_type in {"TAB_SWITCHED", "MULTI_MONITOR", "PHONE_DETECTED", "CHEATING"}:
                severe_status_events += 1

            if status in {"LOOKING_AWAY", "LOOKING_DOWN", "EYE_GLANCING"}:
                prolonged_away_seconds += duration

            if self._contains_suspicious_object(event):
                suspicious_object_events += 1

        if suspicious_object_events > 0 or high_risk_events >= 3 or severe_status_events >= 4:
            result = ProctorJudgeResult(
                verdict="VIOLATION",
                confidence_score=0.84,
                reasoning_summary=(
                    "Fallback verdict: multiple high-risk indicators or suspicious objects were detected. "
                    f"Summary: {incident_summary}"
                ),
            )
        elif high_risk_events >= 1 or medium_risk_events >= 4 or prolonged_away_seconds >= 10.0:
            result = ProctorJudgeResult(
                verdict="WARNING",
                confidence_score=0.66,
                reasoning_summary=(
                    "Fallback verdict: suspicious behavior was observed but evidence is not fully conclusive. "
                    f"Summary: {incident_summary}"
                ),
            )
        else:
            result = ProctorJudgeResult(
                verdict="CLEAN",
                confidence_score=0.79,
                reasoning_summary=(
                    "Fallback verdict: no strong cheating evidence from available telemetry. "
                    f"Summary: {incident_summary}"
                ),
            )

        payload = result.model_dump()
        payload["reasoning_summary"] = (
            f"{payload['reasoning_summary']} (Reason: {fallback_reason})"
        )
        return payload

    def _build_incident_summary(
        self,
        raw_logs: list[dict[str, Any]],
        exam_metadata: dict[str, Any],
    ) -> str:
        exam_mode = str(exam_metadata.get("exam_mode", "UNKNOWN"))
        exam_subject = str(exam_metadata.get("subject", exam_metadata.get("course", "UNKNOWN")))
        exam_rules = exam_metadata.get("exam_rules", {})

        total_events = len(raw_logs)
        high_risk_events = 0
        avg_risk = 0.0
        looked_away_seconds = 0.0
        anomaly_events = 0
        suspicious_objects: set[str] = set()

        risk_values: list[float] = []
        for event in raw_logs:
            risk_score = self._safe_float(event.get("risk_score"), 0.0)
            risk_values.append(risk_score)
            if risk_score >= 80.0:
                high_risk_events += 1

            status = str(event.get("status", "")).upper()
            if status in {"LOOKING_AWAY", "LOOKING_DOWN", "EYE_GLANCING"}:
                looked_away_seconds += self._extract_duration_seconds(event)

            if status == "ANOMALOUS_BEHAVIOR":
                anomaly_events += 1

            for obj in self._extract_object_labels(event):
                if obj in _SUSPICIOUS_OBJECTS:
                    suspicious_objects.add(obj)

        if risk_values:
            avg_risk = sum(risk_values) / float(len(risk_values))

        summary_parts = [
            f"Exam mode: {exam_mode}",
            f"Subject/context: {exam_subject}",
            f"Telemetry events: {total_events}",
            f"High-risk events (>=80): {high_risk_events}",
            f"Average risk score: {avg_risk:.1f}",
            f"Look-away/down duration: {looked_away_seconds:.1f}s",
            f"Anomaly-status events: {anomaly_events}",
        ]

        if suspicious_objects:
            summary_parts.append(f"Suspicious objects: {sorted(suspicious_objects)}")

        if exam_rules:
            summary_parts.append(f"Exam rules provided: {bool(exam_rules)}")

        return "; ".join(summary_parts)

    @staticmethod
    def _normalize_confidence(raw_value: Any) -> float:
        try:
            value = float(raw_value)
        except (TypeError, ValueError):
            return 0.5

        if value > 1.0 and value <= 100.0:
            value = value / 100.0

        value = max(0.0, min(1.0, value))
        return round(value, 4)

    @staticmethod
    def _safe_float(raw_value: Any, default: float) -> float:
        try:
            return float(raw_value)
        except (TypeError, ValueError):
            return default

    def _extract_duration_seconds(self, event: dict[str, Any]) -> float:
        keys = ("duration_seconds", "duration_sec", "duration", "window_seconds")
        for key in keys:
            if key in event:
                return max(0.0, self._safe_float(event.get(key), 0.0))
        return 0.0

    def _contains_suspicious_object(self, event: dict[str, Any]) -> bool:
        for obj in self._extract_object_labels(event):
            if obj in _SUSPICIOUS_OBJECTS:
                return True
        return False

    def _extract_object_labels(self, event: dict[str, Any]) -> list[str]:
        raw = event.get("object_detection")
        labels: list[str] = []

        if isinstance(raw, str):
            labels.append(raw.strip().upper())
        elif isinstance(raw, dict):
            for key in ("label", "object", "name"):
                if key in raw and raw[key]:
                    labels.append(str(raw[key]).strip().upper())
        elif isinstance(raw, list):
            for item in raw:
                if isinstance(item, str):
                    labels.append(item.strip().upper())
                elif isinstance(item, dict):
                    for key in ("label", "object", "name"):
                        if key in item and item[key]:
                            labels.append(str(item[key]).strip().upper())

        return [label for label in labels if label]

    @staticmethod
    def _compact_logs(raw_logs: list[dict[str, Any]], max_events: int = 60) -> list[dict[str, Any]]:
        keep_fields = {
            "timestamp",
            "risk_score",
            "status",
            "violation_type",
            "ear",
            "pitch",
            "yaw",
            "gaze",
            "object_detection",
            "duration_seconds",
            "duration_sec",
            "duration",
        }

        compact: list[dict[str, Any]] = []
        for item in raw_logs[-max_events:]:
            compact.append({key: value for key, value in item.items() if key in keep_fields})
        return compact


def get_proctor_judge_service(
    settings: Settings = Depends(get_settings),
) -> ProctorJudgeService:
    """FastAPI dependency for proctor judge service."""
    return ProctorJudgeService(settings)
