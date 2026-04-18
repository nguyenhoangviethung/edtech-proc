# edtech-proc

EdTech proctoring platform scaffolded into 3 independent subsystems:

- 1_backend_api: FastAPI + SQLAlchemy + WebSocket ingest + RAG service stubs
- 2_web_lms: Admin/Teacher LMS skeleton
- 3_desktop_client: Student lockdown client skeleton

## Quick Start

1. Activate conda environment:

```bash
conda activate thesis
```

If your shell has not initialized conda:

```bash
source ~/miniconda3/bin/activate thesis
```

2. Copy environment files:

```bash
cp .env.example .env
cp 1_backend_api/.env.example 1_backend_api/.env
cp 2_web_lms/.env.local.example 2_web_lms/.env.local
```

3. Start infrastructure:

```bash
docker compose up -d postgres redis rabbitmq qdrant
```

4. Install backend dependencies and create tables:

```bash
cd 1_backend_api
pip install -r requirements.txt
python scripts/create_tables.py
uvicorn main:app --reload
```

## Database Design

The SQLAlchemy models were implemented from DB_DESIGN.md with these rules:

- UUID primary keys for all main entities
- created_at, updated_at, deleted_at on primary entity tables
- JSONB for dynamic fields such as proctoring config, quiz data, and metadata logs
- Explicit foreign keys and relationships
- Indexes on foreign keys and common query fields
