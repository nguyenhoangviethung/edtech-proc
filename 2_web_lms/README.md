# Web LMS (Admin and Teacher Portal)

This module provides two interfaces:

- Candidate Exam Mock UI (online exam simulation with anti-cheat)
- Admin/Teacher LMS portal

Both are connected to:

- Backend REST API (`/api/v1/auth`, `/api/v1/courses`, `/api/v1/exams`)
- Proctoring WebSocket ingest (`/api/v1/ws/proctoring/{attempt_id}`)

## Run locally

1. Ensure backend is running at `http://localhost:8000`.
2. Configure environment:

```bash
cp .env.local.example .env.local
```

3. Install and start:

```bash
npm install
npm run dev
```

4. Open `http://localhost:3000`.

Use the top switcher to change between:

- `Candidate Exam Mock`
- `LMS Control Center`

## Candidate Exam Mock (new)

What is simulated:

- Mock exam questions + timer + answer navigation + submit
- Real-time anti-cheat monitor panel
- Risk score accumulation and auto-submit when threshold is exceeded
- WebSocket event streaming to backend proctoring ingest endpoint
- MediaPipe face monitoring via webcam (EAR + head pose)

Anti-cheat triggers in mock mode:

- Tab switch / browser hidden
- Exit fullscreen during exam
- Window blur
- Restricted keyboard shortcuts (copy/paste/save/print combos)
- Right click blocked
- MediaPipe no-face detection
- MediaPipe look-away detection (yaw/pitch)
- MediaPipe drowsiness detection (low EAR)

## What is wired

- Auth login/register calls backend auth endpoints
- Course list and create use backend course endpoints
- Exam create uses backend exam endpoint
- Proctoring panel opens a WebSocket and sends metadata events in real time

## Important boundary

This web app is for LMS management and monitoring only.
Student exam-taking and OS lockdown remain in `3_desktop_client`.
