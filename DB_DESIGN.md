Target Database: PostgreSQL
Target Framework/ORM: [SQLAlchemy]

### GLOBAL DESIGN RULES:
1. Primary Keys: Use UUID (v4) for ALL tables (except junction tables with composite keys).
2. Timestamps: Add `created_at` (default now), `updated_at` (auto-update), and `deleted_at` (nullable, for soft deletes) to all primary entity tables.
3. Flexibility: Use `JSONB` for unstructured or dynamic data (AI configs, quiz content, raw logs).
4. Relationships: Define explicit Foreign Key constraints and relationships.
5. Indexing: Automatically add indexes to Foreign Keys and frequently queried fields.

### ENTITIES & SCHEMA DEFINITION:

1. Organization (Multi-tenant foundation)
- id (UUID, PK)
- name (String, required)
- domain (String, unique, nullable)

2. User (RBAC support)
- id (UUID, PK)
- organization_id (UUID, FK -> Organization)
- email (String, unique, required)
- password_hash (String, required)
- full_name (String, required)
- role (Enum/String: 'SUPERADMIN', 'ADMIN', 'TEACHER', 'STUDENT', 'GUEST')
- status (String: 'ACTIVE', 'BANNED', default 'ACTIVE')

3. Course
- id (UUID, PK)
- organization_id (UUID, FK -> Organization)
- teacher_id (UUID, FK -> User)
- title (String, required)
- description (Text, nullable)

4. CourseEnrollment (Many-to-Many junction)
- course_id (UUID, FK -> Course)
- student_id (UUID, FK -> User)
- enrolled_at (Timestamp, default now)
- Primary Key is composite: (course_id, student_id)

5. Material (Study resources)
- id (UUID, PK)
- course_id (UUID, FK -> Course)
- title (String, required)
- file_url (String, required - S3 link)
- type (String, default 'PDF')
- extracted_text (Text, nullable - for RAG/LLM processing)

6. Exam (AI Config & Quiz Data)
- id (UUID, PK)
- course_id (UUID, FK -> Course)
- title (String, required)
- exam_mode (String: 'MULTIPLE_CHOICE', 'ESSAY_TYPING', 'UPLOAD_IMAGE')
- proctoring_config (JSONB, default empty object - stores MediaPipe/OS thresholds)
- quiz_data (JSONB, default empty object - stores AI generated questions)
- start_time (Timestamp, required)
- end_time (Timestamp, required)

7. ExamAttempt (Student submissions)
- id (UUID, PK)
- exam_id (UUID, FK -> Exam)
- student_id (UUID, FK -> User)
- started_at (Timestamp, default now)
- submitted_at (Timestamp, nullable)
- student_answers (JSONB, default empty object)
- final_score (Float/Decimal, nullable)
- is_flagged (Boolean, default false - true if AI detected cheating)

8. ProctoringLog (High-volume events via WebSockets)
- id (UUID, PK)
- attempt_id (UUID, FK -> ExamAttempt)
- timestamp (Timestamp, default now)
- violation_type (String, required - e.g., 'LOOKING_AWAY', 'ABSENT', 'TAB_SWITCHED')
- risk_score (Integer, required)
- metadata (JSONB, default empty object - stores raw EAR/Pitch/Yaw values)
- snapshot_url (String, nullable - S3 link to evidence image)
