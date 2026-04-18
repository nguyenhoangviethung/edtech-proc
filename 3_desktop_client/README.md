# Desktop Lockdown Client

This app is intended for student exam-taking only.

Responsibilities:
- Local proctoring inference (MediaPipe)
- OS control checks
- Metadata streaming to backend WebSocket

## Quick setup (Conda env thesis)

```bash
conda activate thesis
cd 3_desktop_client
pip install -r requirements.txt
```

## Test scripts for proctoring module

### 1) Deterministic engine test (no camera)

This verifies context-aware thresholds, risk accumulation, decay, alert levels, and violation detection.

```bash
python scripts/test_proctoring_engine.py --mode MULTIPLE_CHOICE --scenario mixed
python scripts/test_proctoring_engine.py --mode MATH_REASONING --scenario looking_away
python scripts/test_proctoring_engine.py --mode HANDWRITTEN_ESSAY --scenario sleepy
```

Expected output: a table by step with `ear`, `pitch`, `yaw`, `status`, `risk`, `alert`, and `violation`.

### 2) Live webcam detector + engine test

This validates MediaPipe FaceMesh detection, EAR, head-pose (`pitch/yaw/roll`), and real-time risk state updates.

```bash
python scripts/test_proctoring_detector_webcam.py --mode MULTIPLE_CHOICE
```

Optional: use another webcam index.

```bash
python scripts/test_proctoring_detector_webcam.py --mode MATH_REASONING --camera-index 1
```

Controls:
- Press `q` to quit.
- On-screen overlay shows mode, status, risk score, alert level, violation flag, and metrics.

## Notes

- If webcam cannot open, check OS camera permissions and try a different `--camera-index`.
- If MediaPipe import has protobuf conflicts, reinstall with:

```bash
pip install "protobuf>=3.20.3,<4.0.0"
```
