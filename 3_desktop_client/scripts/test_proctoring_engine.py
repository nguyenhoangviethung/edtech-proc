from __future__ import annotations

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from proctoring.config import ExamMode
from proctoring.detector import FaceMetrics
from proctoring.engine import ProctoringEngine

SCENARIOS: dict[str, list[FaceMetrics]] = {
    "normal": [
        FaceMetrics(ear=0.30, pitch=0.0, yaw=0.0, roll=0.0),
        FaceMetrics(ear=0.31, pitch=2.0, yaw=-3.0, roll=0.2),
        FaceMetrics(ear=0.29, pitch=-4.0, yaw=1.5, roll=-0.1),
    ],
    "looking_away": [
        FaceMetrics(ear=0.28, pitch=0.0, yaw=20.0, roll=0.0),
        FaceMetrics(ear=0.27, pitch=1.0, yaw=-25.0, roll=0.0),
        FaceMetrics(ear=0.26, pitch=18.0, yaw=30.0, roll=0.0),
    ],
    "sleepy": [
        FaceMetrics(ear=0.10, pitch=-5.0, yaw=0.0, roll=0.0),
        FaceMetrics(ear=0.12, pitch=-6.0, yaw=1.0, roll=0.0),
        FaceMetrics(ear=0.09, pitch=-7.0, yaw=-1.0, roll=0.0),
    ],
    "mixed": [
        FaceMetrics(ear=0.30, pitch=0.0, yaw=0.0, roll=0.0),
        FaceMetrics(ear=0.26, pitch=-20.0, yaw=4.0, roll=0.0),
        FaceMetrics(ear=0.11, pitch=-35.0, yaw=8.0, roll=0.0),
        FaceMetrics(ear=0.28, pitch=1.0, yaw=22.0, roll=0.0),
        FaceMetrics(ear=0.30, pitch=0.0, yaw=0.0, roll=0.0),
    ],
}


def parse_mode(raw_mode: str) -> ExamMode:
    try:
        return ExamMode(raw_mode)
    except ValueError as exc:
        supported = ", ".join(mode.value for mode in ExamMode)
        raise argparse.ArgumentTypeError(f"Invalid mode '{raw_mode}'. Supported: {supported}") from exc


def run_scenario(mode: ExamMode, scenario_name: str) -> None:
    engine = ProctoringEngine(mode=mode)
    sequence = SCENARIOS[scenario_name]

    print(f"Mode: {mode.value}")
    print(f"Scenario: {scenario_name}")
    print("-" * 88)
    print(f"{'step':<6}{'ear':<8}{'pitch':<10}{'yaw':<10}{'status':<18}{'risk':<8}{'alert':<8}{'violation'}")
    print("-" * 88)

    for step, metrics in enumerate(sequence, start=1):
        snapshot = engine.update(metrics)
        print(
            f"{step:<6}{metrics.ear:<8.2f}{metrics.pitch:<10.2f}{metrics.yaw:<10.2f}"
            f"{snapshot.status:<18}{snapshot.risk_score:<8}{snapshot.alert_level:<8}{snapshot.violation_detected}"
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Run deterministic proctoring engine scenarios.")
    parser.add_argument(
        "--mode",
        type=parse_mode,
        default=ExamMode.MULTIPLE_CHOICE,
        choices=list(ExamMode),
        help="Exam context mode.",
    )
    parser.add_argument(
        "--scenario",
        type=str,
        default="mixed",
        choices=sorted(SCENARIOS.keys()),
        help="Scenario sequence to replay.",
    )

    args = parser.parse_args()
    run_scenario(mode=args.mode, scenario_name=args.scenario)


if __name__ == "__main__":
    main()
