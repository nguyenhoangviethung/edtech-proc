
---

### 🏛️ KIẾN TRÚC HỆ THỐNG TỔNG THỂ (OVERALL ARCHITECTURE)

Để xử lý tải cao và đa chức năng, bạn bắt buộc phải chia dự án thành 3 thành phần (Subsystems) độc lập:

1. **Web App (Frontend - Quản lý LMS):** Dành cho Admin, Teacher tạo khóa học, quản lý đề thi, xem báo cáo. (Không dùng để thi).
2. **AI & Core Backend (Microservices):** Chịu tải API, xử lý WebSockets cho hàng ngàn sinh viên, và chạy RAG/LLM tạo đề.
3. **Desktop Client (App Thi Lockdown):** Dành riêng cho Student. App này chứa MediaPipe và các quyền kiểm soát Hệ điều hành (OS).

---

### 🗺️ KẾ HOẠCH TRIỂN KHAI CHI TIẾT (THE MASTER PLAN)

```
EDTECH_PROCTORING_PLATFORM/
│
├── README.md                  # Hướng dẫn cài đặt và chạy toàn bộ dự án
├── .gitignore                 # Chặn push file .env, venv, node_modules lên Git
├── docker-compose.yml         # (Tùy chọn) Chạy nhanh Redis/Postgres dưới local để test
│
├── 1_backend_api/             # 🧠 TRÁI TIM HỆ THỐNG (FastAPI + Python)
│   ├── requirements.txt       
│   ├── .env                   # Chứa DB URL (Neon), OpenAI API Key, JWT Secret
│   ├── main.py                # Điểm khởi chạy Server (Chứa setup FastAPI)
│   └── app/
│       ├── api/               # Chứa các Endpoints (Router)
│       │   ├── v1/
│       │   │   ├── auth.py    # Login, Đăng ký, Cấp Token
│       │   │   ├── courses.py # Quản lý khóa học, tài liệu
│       │   │   ├── exams.py   # API lấy đề thi, nộp bài
│       │   │   └── ws.py      # WebSockets nhận Log giám sát từ máy sinh viên
│       ├── core/              # Cấu hình lõi (Security, CORS, Settings)
│       ├── models/            # File định nghĩa Database (Prisma/SQLAlchemy)
│       ├── schemas/           # Pydantic models (Validate dữ liệu đầu vào/ra API)
│       └── services/          # Chứa logic nặng (Tránh nhét logic vào file API)
│           ├── ai_quiz.py     # Gọi OpenAI sinh đề thi
│           ├── pdf_parser.py  # Xử lý file tài liệu
│           └── grading.py     # Logic chấm điểm
│
├── 2_web_lms/                 # 🌐 GIAO DIỆN QUẢN TRỊ (Next.js hoặc React)
│   ├── package.json
│   ├── .env.local             # Chứa NEXT_PUBLIC_API_URL (Trỏ về Backend)
│   ├── public/                # Chứa ảnh, icon, logo
│   └── src/
│       ├── app/               # (Hoặc pages/) Các trang giao diện (Dashboard, Course, Exam)
│       ├── components/        # Các UI tái sử dụng (Button, Modal, Table)
│       ├── hooks/             # Custom hooks (ví dụ: useAuth, useFetchExams)
│       ├── lib/               # Cấu hình thư viện ngoài (Axios config, Tailwind)
│       └── types/             # Định nghĩa TypeScript interface (Khớp với schemas backend)
│
└── 3_desktop_client/          # 💻 APP THI LOCKDOWN (Python + CustomTkinter)
    ├── requirements.txt
    ├── main.py                # Điểm khởi chạy UI Desktop
    ├── assets/                # Icon app (.ico), file cascade
    ├── ui/                    # Code Giao diện (Frontend của Desktop)
    │   ├── windows/           # Các màn hình chính (LoginWindow, ExamWindow)
    │   └── widgets/           # Các component nhỏ (CameraWidget, QuestionCard)
    ├── core/                  # Xử lý Logic nội bộ của App
    │   ├── api_client.py      # File chuyên gọi API (Axios/Requests) lên 1_backend_api
    │   ├── os_control.py      # Code chặn phím (Alt+Tab), kill process
    │   └── ws_client.py       # Móc nối WebSockets bắn log về server
    └── proctoring/            # Code AI Vision (Từ Sprint 1 chuyển sang)
        ├── detector.py        # Logic MediaPipe
        └── engine.py          # State Machine, Risk Scoring
```

#### GIAI ĐOẠN 1: Web App & Quản trị RBAC (LMS Foundation)
*Bỏ qua việc tự code giao diện Web từ đầu. Hãy dùng framework có sẵn để tiết kiệm thời gian.*

* **Tech Stack:** `Next.js` (React) hoặc `Vue/Nuxt` kết hợp `TailwindCSS`.
* **Database:** `PostgreSQL` (Quản lý dữ liệu quan hệ cực tốt).
* **Quản lý Role (RBAC):**
  * **SuperAdmin:** Quản lý toàn hệ thống, cấp quyền Admin trường học.
  * **Admin:** Quản lý User (Giảng viên, Sinh viên) của trường đó.
  * **Teacher:** Tạo khóa học (Course), upload tài liệu (PDF, Word), duyệt đề thi do AI tạo ra, xem báo cáo gian lận.
  * **Student:** Xem danh sách môn học, lịch thi, điểm số (Không được quyền sửa).
  * **Guest:** Xem giới thiệu khóa học mở.

#### GIAI ĐOẠN 2: AI Backend & Đề thi tự động (The Brain)
*Đây là trái tim của hệ thống tạo đề.*

* **Tech Stack:** `FastAPI` (Python) - Cực nhanh, hỗ trợ bất đồng bộ (async), hoàn hảo để làm API.
* **Quy trình Tạo đề thi (RAG Pipeline):**
  1. Teacher upload file PDF lên Web.
  2. FastAPI nhận file, dùng `PyMuPDF` bóc tách text.
  3. Đưa text vào Vector Database (như `ChromaDB` hoặc `Qdrant`).
  4. Gửi ngữ cảnh (Context) cho OpenAI (hoặc Gemini) sinh ra định dạng JSON (Quiz).
  5. Teacher xem trước (Preview), chỉnh sửa và lưu vào PostgreSQL.

#### GIAI ĐOẠN 3: Xây dựng App Giám thị "Lockdown" (OS Control & AI Vision)
*Vì thầy yêu cầu kiểm soát OS, bạn không thể cho sinh viên thi trên trình duyệt Web (Chrome/Edge) vì trình duyệt bị giới hạn quyền hệ thống. Bạn bắt buộc phải làm một Desktop App.*

* **Tech Stack:** `Tauri` (Nhẹ hơn Electron) + React, HOẶC dùng `PyQt6 / CustomTkinter` (Python) để tận dụng lại code MediaPipe cũ.
* **Tính năng OS Control (Kiểm soát máy tính):**
  * **Block Task Switching:** Chặn tổ hợp phím `Alt+Tab`, `Ctrl+Esc`, `Windows Key` (Dùng thư viện `keyboard` hoặc `pynput` trong Python).
  * **Process Killer:** Liên tục quét các tiến trình (dùng `psutil`). Nếu phát hiện `Discord.exe`, `TeamViewer.exe`, `AnyDesk.exe` -> Tự động đóng phần mềm đó hoặc khóa bài thi.
  * **Chống Đa màn hình (Anti-Multi Monitor):** Phát hiện nếu máy tính cắm > 1 màn hình thì từ chối cho thi.
  * **Chống Copy/Paste:** Xóa Clipboard (bộ nhớ tạm) mỗi giây.
* **Tính năng AI Vision:** Tích hợp bộ mã `MediaPipe` bạn đã code để đo EAR, Pitch, Yaw.

#### GIAI ĐOẠN 4: Xử lý Bài toán "Tải cao nhiều người" (High Concurrency)
*Bí quyết ăn điểm: Đừng bao giờ stream Video của 1000 sinh viên về Server, Server sẽ sập ngay lập tức.*

* **Giải pháp Edge Computing:** Việc nhận diện khuôn mặt (MediaPipe) phải chạy 100% trên máy tính của sinh viên (Desktop Client).
* **Kết nối WebSockets:** Desktop Client chỉ gửi các "chuỗi siêu dữ liệu" (Metadata) dạng JSON cực nhẹ (VD: `{"student_id": 123, "risk_score": 85, "yaw": 30, "status": "CHEATING"}`) về Server qua WebSockets mỗi giây.
* **Message Broker:** Dùng `Redis Pub/Sub` hoặc `RabbitMQ` để hứng hàng ngàn luồng JSON này, sau đó từ từ ghi vào Database.
* **Chụp ảnh làm bằng chứng:** Chỉ khi `Risk Score > 80`, App trên máy sinh viên mới tự động chụp 1 bức ảnh (khoảng 100KB) và upload lên AWS S3 (hoặc local storage của server) làm bằng chứng cho Teacher.

---

