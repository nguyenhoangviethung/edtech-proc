# FastAPI Backend

## 1) Activate conda environment
Use your environment at ~/miniconda3/envs/thesis:

```bash
conda activate thesis
```

If conda is not initialized in shell:

```bash
source ~/miniconda3/bin/activate thesis
```

## 2) Install dependencies

```bash
pip install -r requirements.txt
```

## 3) Prepare environment variables

```bash
cp .env.example .env
```

## 4) Start local infra (from repo root)

```bash
docker compose up -d postgres redis rabbitmq qdrant
```

## 5) Create database tables

```bash
python scripts/create_tables.py
```

## 6) Seed mock data

```bash
python scripts/seed_mock_data.py --reset
```

## 7) Verify mock data

```bash
python scripts/verify_mock_data.py
```

## 8) Run API server

```bash
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

## 9) Inspect database content (PostgreSQL)

Run these from repository root:

```bash
docker compose exec -T postgres psql -U postgres -d edtech_proctoring -c "\dt"
docker compose exec -T postgres psql -U postgres -d edtech_proctoring -c "SELECT id, name, domain FROM organizations;"
docker compose exec -T postgres psql -U postgres -d edtech_proctoring -c "SELECT id, email, role, organization_id FROM users ORDER BY role, email;"
docker compose exec -T postgres psql -U postgres -d edtech_proctoring -c "SELECT id, title, organization_id, teacher_id FROM courses ORDER BY created_at DESC;"
docker compose exec -T postgres psql -U postgres -d edtech_proctoring -c "SELECT id, title, exam_mode, start_time, end_time FROM exams ORDER BY created_at DESC;"
docker compose exec -T postgres psql -U postgres -d edtech_proctoring -c "SELECT id, exam_id, student_id, final_score, is_flagged FROM exam_attempts ORDER BY created_at DESC;"
docker compose exec -T postgres psql -U postgres -d edtech_proctoring -c "SELECT id, attempt_id, violation_type, risk_score, timestamp FROM proctoring_logs ORDER BY timestamp DESC LIMIT 20;"
```

Open interactive SQL shell:

```bash
docker compose exec postgres psql -U postgres -d edtech_proctoring
```

## 10) Test all Swagger HTTP routes via command line

Swagger URL:

```bash
http://127.0.0.1:8000/docs
```

Route test commands:

```bash
# health
curl -sS http://127.0.0.1:8000/healthz | python -m json.tool

# auth/register
curl -sS -X POST http://127.0.0.1:8000/api/v1/auth/register \
	-H 'Content-Type: application/json' \
	-d '{"email":"swagger.test.'"$(date +%s)"'@demo.edu","password":"DemoPass123!","full_name":"Swagger Tester"}' | python -m json.tool

# auth/login
curl -sS -X POST http://127.0.0.1:8000/api/v1/auth/login \
	-H 'Content-Type: application/json' \
	-d '{"email":"teacher@demo.edu","password":"DemoPass123!"}' | python -m json.tool

# courses/list
curl -sS http://127.0.0.1:8000/api/v1/courses/ | python -m json.tool

# courses/create (use IDs from SQL query above)
curl -sS -X POST http://127.0.0.1:8000/api/v1/courses/ \
	-H 'Content-Type: application/json' \
	-d '{"organization_id":"c021ea90-972b-4bd2-9946-4127f8b1046c","teacher_id":"a67e587f-f495-4185-bc82-b5a954df05e7","title":"Swagger Persisted Course","description":"Created from Swagger route test"}' | python -m json.tool

# exams/create + exams/submit
START_AT=$(date -u +"%Y-%m-%dT%H:%M:%SZ")
END_AT=$(date -u -d "+2 hours" +"%Y-%m-%dT%H:%M:%SZ")
EXAM_JSON=$(curl -sS -X POST http://127.0.0.1:8000/api/v1/exams/ \
	-H 'Content-Type: application/json' \
	-d "{\"course_id\":\"05d1fcca-df94-474c-8bf6-83e61f7b8d15\",\"title\":\"Swagger Exam\",\"exam_mode\":\"MULTIPLE_CHOICE\",\"proctoring_config\":{\"risk_score_threshold\":80},\"quiz_data\":{\"questions\":[{\"id\":1,\"question\":\"Q1\",\"options\":[\"A\",\"B\"],\"answer\":\"A\"}]},\"start_time\":\"${START_AT}\",\"end_time\":\"${END_AT}\"}")
echo "$EXAM_JSON" | python -m json.tool
EXAM_ID=$(echo "$EXAM_JSON" | sed -n 's/.*"id":"\([^"]*\)".*/\1/p')
curl -sS -X POST "http://127.0.0.1:8000/api/v1/exams/${EXAM_ID}/submit" \
	-H 'Content-Type: application/json' \
	-d '{"student_answers":{"1":"A"},"answer_key":{"1":"A"}}' | python -m json.tool
```

Note: WebSocket route `/api/v1/ws/proctoring/{attempt_id}` is not testable from Swagger UI because Swagger supports HTTP routes only.
