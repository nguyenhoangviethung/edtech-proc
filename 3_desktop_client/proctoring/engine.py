from __future__ import annotations


def compute_risk_score(signals: dict) -> int:
    yaw = abs(float(signals.get("yaw", 0)))
    return min(int(yaw * 2), 100)
