---
description: "Use when implementing or reviewing FastAPI backend work for the EdTech proctoring platform, including API routers, WebSocket ingest, RAG services, and RBAC-aware endpoints."
name: "FastAPI Backend Guardrails"
applyTo: "1_backend_api/**/*.py"
---
# FastAPI Backend Guardrails

## Architecture Boundaries
- Keep endpoint files in app/api/v1 thin: parse input, call services, return response.
- Put heavy business logic in app/services (for example ai_quiz.py, pdf_parser.py, grading.py).
- Keep data contracts in app/schemas and persistence definitions in app/models.
- Do not move desktop-only proctoring logic into backend routes.

## API and Data Rules
- Prefer async route handlers for I/O-bound operations.
- Use explicit request and response schemas for all non-trivial endpoints.
- Keep API versions under app/api/v1 and avoid unversioned production routes.
- Validate generated quiz payloads against strict JSON schema before saving.

## Security and RBAC
- Enforce role checks for SuperAdmin, Admin, Teacher, Student, Guest at endpoint or service boundary.
- Never trust role claims from request body; derive identity and role from verified auth token.
- Keep secrets in environment variables and never hardcode credentials or API keys.

## WebSocket and Concurrency
- Accept metadata events only (student_id, risk_score, yaw, status, timestamps). Do not ingest full live video streams.
- Use broker-backed buffering for high fan-in event flow (Redis Pub/Sub or RabbitMQ).
- Handle backpressure and reconnect behavior explicitly in ws and ingest services.

## RAG Pipeline Rules
- Keep ingestion steps explicit: upload -> parse -> chunk/index -> generate quiz -> teacher review.
- Isolate model calls and prompt logic in service modules for testability.
- Capture source metadata (document id, chunk ids, generation version) for auditability.

## Evidence Handling
- Trigger evidence capture/upload only on risk events over configured threshold.
- Keep storage integration behind service interfaces so cloud/local backends can be swapped.

## Validation Checklist
- Add unit tests for service-layer logic and integration tests for key API/WS flows.
- Include a short runbook in PR notes: migrations, env vars, and local run commands.
