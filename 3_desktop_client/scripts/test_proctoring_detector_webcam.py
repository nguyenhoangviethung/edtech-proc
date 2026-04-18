from __future__ import annotations

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import cv2

from proctoring.config import ExamMode
from proctoring.detector import FaceDetector
from proctoring.engine import ProctoringEngine


def parse_mode(raw_mode: str) -> ExamMode:
    try:
        return ExamMode(raw_mode)
    except ValueError as exc:
        supported = ", ".join(mode.value for mode in ExamMode)
        raise argparse.ArgumentTypeError(f"Invalid mode '{raw_mode}'. Supported: {supported}") from exc


def draw_line(frame, text: str, line_no: int) -> None:
    cv2.putText(
        frame,
        text,
        (12, 28 + (line_no * 26)),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.7,
        (50, 220, 50),
        2,
        cv2.LINE_AA,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Run live webcam test for proctoring detector + engine.")
    parser.add_argument(
        "--mode",
        type=parse_mode,
        default=ExamMode.MULTIPLE_CHOICE,
        choices=list(ExamMode),
        help="Exam context mode.",
    )
    parser.add_argument(
        "--camera-index",
        type=int,
        default=0,
        help="OpenCV camera index.",
    )

    args = parser.parse_args()

    detector = FaceDetector()
    engine = ProctoringEngine(mode=args.mode)
    cap = cv2.VideoCapture(args.camera_index)

    if not cap.isOpened():
        detector.close()
        raise SystemExit(f"Cannot open camera index {args.camera_index}.")

    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break

            metrics = detector.detect(frame)
            draw_line(frame, f"mode={args.mode.value}", 0)

            if metrics is None:
                draw_line(frame, "status=NO_FACE", 1)
                draw_line(frame, "risk=n/a alert=n/a violation=n/a", 2)
                draw_line(frame, "ear=n/a pitch=n/a yaw=n/a roll=n/a", 3)
            else:
                snapshot = engine.update(metrics)
                draw_line(frame, f"status={snapshot.status}", 1)
                draw_line(
                    frame,
                    f"risk={snapshot.risk_score} alert={snapshot.alert_level} violation={snapshot.violation_detected}",
                    2,
                )
                draw_line(
                    frame,
                    (
                        f"ear={metrics.ear:.3f} pitch={metrics.pitch:.2f} "
                        f"yaw={metrics.yaw:.2f} roll={metrics.roll:.2f}"
                    ),
                    3,
                )

            draw_line(frame, "Press q to quit", 4)
            cv2.imshow("Proctoring Live Test", frame)
            key = cv2.waitKey(1) & 0xFF
            if key == ord("q"):
                break
    finally:
        cap.release()
        detector.close()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
