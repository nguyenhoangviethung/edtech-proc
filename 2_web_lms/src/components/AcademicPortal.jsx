"use client";

import { useEffect, useMemo, useRef, useState } from "react";

import {
  API_BASE_URL,
  buildProctoringSocketUrl,
  createCourse,
  createExam,
  fetchCourses,
  login,
  newAttemptId,
  registerAccount,
  submitExam,
} from "../lib/backend";

function asLocalDatetimeInput(date) {
  const pad = (value) => String(value).padStart(2, "0");
  const yyyy = date.getFullYear();
  const mm = pad(date.getMonth() + 1);
  const dd = pad(date.getDate());
  const hh = pad(date.getHours());
  const mi = pad(date.getMinutes());
  return `${yyyy}-${mm}-${dd}T${hh}:${mi}`;
}

function pushActivity(setter, type, payload) {
  setter((prev) => [{ id: `${Date.now()}-${Math.random()}`, type, payload }, ...prev].slice(0, 30));
}

export default function AcademicPortal() {
  const [authTab, setAuthTab] = useState("login");
  const [authState, setAuthState] = useState({
    email: "teacher01@example.com",
    password: "Teacher@123",
    fullName: "Teacher Demo",
  });
  const [authToken, setAuthToken] = useState("");
  const [authInfo, setAuthInfo] = useState("");
  const [authError, setAuthError] = useState("");
  const [authBusy, setAuthBusy] = useState(false);

  const [courses, setCourses] = useState([]);
  const [coursesBusy, setCoursesBusy] = useState(false);
  const [courseError, setCourseError] = useState("");

  const [courseForm, setCourseForm] = useState({
    organizationId: "",
    teacherId: "",
    title: "",
    description: "",
  });

  const now = new Date();
  const end = new Date(now.getTime() + 60 * 60 * 1000);
  const [examForm, setExamForm] = useState({
    courseId: "",
    title: "",
    examMode: "MULTIPLE_CHOICE",
    startTime: asLocalDatetimeInput(now),
    endTime: asLocalDatetimeInput(end),
  });

  const [examBusy, setExamBusy] = useState(false);
  const [examInfo, setExamInfo] = useState("");
  const [examError, setExamError] = useState("");
  const [createdExamId, setCreatedExamId] = useState("");

  const [submitForm, setSubmitForm] = useState({
    answerKey: '{"q1": "A", "q2": "B"}',
    studentAnswers: '{"q1": "A", "q2": "C"}',
  });
  const [submitInfo, setSubmitInfo] = useState("");

  const [attemptId, setAttemptId] = useState(() => newAttemptId());
  const [wsStatus, setWsStatus] = useState("DISCONNECTED");
  const [wsError, setWsError] = useState("");
  const [wsActivity, setWsActivity] = useState([]);
  const [eventForm, setEventForm] = useState({
    violationType: "LOOKING_AWAY",
    riskScore: "55",
    yaw: "18",
    status: "ANOMALY_WARNING",
  });

  const socketRef = useRef(null);

  const metrics = useMemo(() => {
    const ackCount = wsActivity.filter((item) => item.type === "ack").length;
    const highRiskCount = wsActivity.filter(
      (item) => item.type === "ack" && item.payload?.is_high_risk,
    ).length;

    return {
      courseCount: courses.length,
      ackCount,
      highRiskCount,
    };
  }, [courses.length, wsActivity]);

  async function refreshCourses() {
    setCoursesBusy(true);
    setCourseError("");
    try {
      const data = await fetchCourses(authToken || undefined);
      setCourses(Array.isArray(data) ? data : []);
    } catch (error) {
      setCourseError(error.message || "Could not load courses.");
    } finally {
      setCoursesBusy(false);
    }
  }

  useEffect(() => {
    refreshCourses();
  }, []);

  useEffect(() => {
    return () => {
      if (socketRef.current) {
        socketRef.current.close();
      }
    };
  }, []);

  async function handleAuthSubmit(event) {
    event.preventDefault();
    setAuthBusy(true);
    setAuthError("");
    setAuthInfo("");

    try {
      if (authTab === "login") {
        const data = await login({
          email: authState.email,
          password: authState.password,
        });
        setAuthToken(data.access_token || "");
        setAuthInfo("Login success. Token cached in session state.");
      } else {
        const data = await registerAccount({
          email: authState.email,
          password: authState.password,
          full_name: authState.fullName,
        });
        setAuthInfo(data.message || "Register success.");
      }
    } catch (error) {
      setAuthError(error.message || "Authentication failed.");
    } finally {
      setAuthBusy(false);
    }
  }

  async function handleCreateCourse(event) {
    event.preventDefault();
    setCourseError("");

    try {
      const payload = {
        organization_id: courseForm.organizationId,
        teacher_id: courseForm.teacherId,
        title: courseForm.title,
        description: courseForm.description || null,
      };

      await createCourse(payload, authToken || undefined);
      setCourseForm((prev) => ({ ...prev, title: "", description: "" }));
      await refreshCourses();
    } catch (error) {
      setCourseError(error.message || "Could not create course.");
    }
  }

  async function handleCreateExam(event) {
    event.preventDefault();
    setExamBusy(true);
    setExamInfo("");
    setExamError("");

    try {
      const payload = {
        course_id: examForm.courseId,
        title: examForm.title,
        exam_mode: examForm.examMode,
        proctoring_config: {
          source: "2_web_lms",
          ws_attempt_id_hint: attemptId,
        },
        quiz_data: {
          questions: [
            { id: "q1", text: "Sample question 1", options: ["A", "B", "C", "D"] },
            { id: "q2", text: "Sample question 2", options: ["A", "B", "C", "D"] },
          ],
        },
        start_time: new Date(examForm.startTime).toISOString(),
        end_time: new Date(examForm.endTime).toISOString(),
      };

      const data = await createExam(payload, authToken || undefined);
      setCreatedExamId(data.id || "");
      setExamInfo(`Exam created: ${data.id}`);
    } catch (error) {
      setExamError(error.message || "Could not create exam.");
    } finally {
      setExamBusy(false);
    }
  }

  async function handleSubmitExam(event) {
    event.preventDefault();
    setSubmitInfo("");
    setExamError("");

    if (!createdExamId) {
      setExamError("Create an exam first before submit simulation.");
      return;
    }

    try {
      const payload = {
        answer_key: JSON.parse(submitForm.answerKey),
        student_answers: JSON.parse(submitForm.studentAnswers),
      };
      const result = await submitExam(createdExamId, payload, authToken || undefined);
      setSubmitInfo(`Exam score: ${result.final_score} | flagged: ${String(result.is_flagged)}`);
    } catch (error) {
      setExamError(error.message || "Submit simulation failed.");
    }
  }

  function connectProctorSocket() {
    setWsError("");
    if (!attemptId) {
      setWsError("Attempt ID cannot be empty.");
      return;
    }

    if (socketRef.current) {
      socketRef.current.close();
    }

    const socketUrl = buildProctoringSocketUrl(attemptId);
    const socket = new WebSocket(socketUrl);
    socketRef.current = socket;
    setWsStatus("CONNECTING");

    socket.onopen = () => {
      setWsStatus("CONNECTED");
      pushActivity(setWsActivity, "system", { message: `Connected to ${socketUrl}` });
    };

    socket.onmessage = (message) => {
      try {
        const payload = JSON.parse(message.data);
        pushActivity(setWsActivity, "ack", payload);
      } catch {
        pushActivity(setWsActivity, "ack", { raw: message.data });
      }
    };

    socket.onerror = () => {
      setWsStatus("ERROR");
      setWsError("WebSocket error. Check backend URL and CORS settings.");
    };

    socket.onclose = () => {
      setWsStatus("DISCONNECTED");
      socketRef.current = null;
      pushActivity(setWsActivity, "system", { message: "Socket disconnected." });
    };
  }

  function disconnectProctorSocket() {
    if (socketRef.current) {
      socketRef.current.close();
      socketRef.current = null;
    }
  }

  function sendProctorEvent(event) {
    event.preventDefault();
    setWsError("");

    if (!socketRef.current || socketRef.current.readyState !== WebSocket.OPEN) {
      setWsError("Connect WebSocket first.");
      return;
    }

    const payload = {
      violation_type: eventForm.violationType,
      risk_score: Number(eventForm.riskScore),
      metadata: {
        yaw: Number(eventForm.yaw),
        status: eventForm.status,
        source: "2_web_lms.portal",
      },
      timestamp: new Date().toISOString(),
      snapshot_url: null,
    };

    socketRef.current.send(JSON.stringify(payload));
    pushActivity(setWsActivity, "sent", payload);
  }

  return (
    <main className="portal-shell">
      <div className="ambient-shape ambient-shape-a" />
      <div className="ambient-shape ambient-shape-b" />

      <header className="hero-card">
        <p className="hero-kicker">EdTech Proctoring Platform</p>
        <h1>LMS Control Center</h1>
        <p>
          This interface is an academic portal reference connected to backend APIs and live proctoring metadata
          streams. It is designed for Admin and Teacher operations, while student lockdown remains on desktop client.
        </p>

        <div className="hero-stats">
          <article>
            <strong>{metrics.courseCount}</strong>
            <span>Courses loaded</span>
          </article>
          <article>
            <strong>{metrics.ackCount}</strong>
            <span>WS acknowledgements</span>
          </article>
          <article>
            <strong>{metrics.highRiskCount}</strong>
            <span>High-risk events</span>
          </article>
          <article>
            <strong>{wsStatus}</strong>
            <span>Proctoring socket</span>
          </article>
        </div>
      </header>

      <section className="panel-grid">
        <article className="panel-card">
          <div className="panel-head">
            <h2>1) Auth Gateway</h2>
            <small>{API_BASE_URL}</small>
          </div>

          <div className="inline-tabs">
            <button
              type="button"
              className={authTab === "login" ? "active" : ""}
              onClick={() => setAuthTab("login")}
            >
              Login
            </button>
            <button
              type="button"
              className={authTab === "register" ? "active" : ""}
              onClick={() => setAuthTab("register")}
            >
              Register
            </button>
          </div>

          <form className="stack-form" onSubmit={handleAuthSubmit}>
            <label>
              Email
              <input
                type="email"
                value={authState.email}
                onChange={(event) => setAuthState((prev) => ({ ...prev, email: event.target.value }))}
                required
              />
            </label>

            <label>
              Password
              <input
                type="password"
                value={authState.password}
                onChange={(event) => setAuthState((prev) => ({ ...prev, password: event.target.value }))}
                required
              />
            </label>

            {authTab === "register" ? (
              <label>
                Full name
                <input
                  type="text"
                  value={authState.fullName}
                  onChange={(event) => setAuthState((prev) => ({ ...prev, fullName: event.target.value }))}
                  required
                />
              </label>
            ) : null}

            <button type="submit" disabled={authBusy}>
              {authBusy ? "Processing..." : authTab === "login" ? "Login" : "Register"}
            </button>
          </form>

          {authInfo ? <p className="feedback success">{authInfo}</p> : null}
          {authError ? <p className="feedback error">{authError}</p> : null}
          {authToken ? <p className="feedback">Token preview: {authToken.slice(0, 44)}...</p> : null}
        </article>

        <article className="panel-card">
          <div className="panel-head">
            <h2>2) Courses</h2>
            <button type="button" className="ghost-btn" onClick={refreshCourses} disabled={coursesBusy}>
              Refresh
            </button>
          </div>

          <form className="stack-form" onSubmit={handleCreateCourse}>
            <label>
              Organization UUID
              <input
                type="text"
                placeholder="Existing organization id"
                value={courseForm.organizationId}
                onChange={(event) => setCourseForm((prev) => ({ ...prev, organizationId: event.target.value }))}
                required
              />
            </label>

            <label>
              Teacher UUID
              <input
                type="text"
                placeholder="Existing teacher id"
                value={courseForm.teacherId}
                onChange={(event) => setCourseForm((prev) => ({ ...prev, teacherId: event.target.value }))}
                required
              />
            </label>

            <label>
              Course title
              <input
                type="text"
                value={courseForm.title}
                onChange={(event) => setCourseForm((prev) => ({ ...prev, title: event.target.value }))}
                required
              />
            </label>

            <label>
              Description
              <textarea
                rows={3}
                value={courseForm.description}
                onChange={(event) => setCourseForm((prev) => ({ ...prev, description: event.target.value }))}
              />
            </label>

            <button type="submit">Create course</button>
          </form>

          {courseError ? <p className="feedback error">{courseError}</p> : null}

          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Title</th>
                  <th>Teacher</th>
                  <th>Course ID</th>
                </tr>
              </thead>
              <tbody>
                {courses.length === 0 ? (
                  <tr>
                    <td colSpan={3} className="empty-cell">
                      {coursesBusy ? "Loading courses..." : "No course data"}
                    </td>
                  </tr>
                ) : (
                  courses.map((course) => (
                    <tr key={course.id}>
                      <td>{course.title}</td>
                      <td>{course.teacher_id}</td>
                      <td>{course.id}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </article>

        <article className="panel-card">
          <div className="panel-head">
            <h2>3) Exams</h2>
            <small>Connected to /exams + /submit</small>
          </div>

          <form className="stack-form" onSubmit={handleCreateExam}>
            <label>
              Course UUID
              <input
                type="text"
                value={examForm.courseId}
                onChange={(event) => setExamForm((prev) => ({ ...prev, courseId: event.target.value }))}
                required
              />
            </label>

            <label>
              Exam title
              <input
                type="text"
                value={examForm.title}
                onChange={(event) => setExamForm((prev) => ({ ...prev, title: event.target.value }))}
                required
              />
            </label>

            <label>
              Exam mode
              <select
                value={examForm.examMode}
                onChange={(event) => setExamForm((prev) => ({ ...prev, examMode: event.target.value }))}
              >
                <option value="MULTIPLE_CHOICE">MULTIPLE_CHOICE</option>
                <option value="ESSAY_TYPING">ESSAY_TYPING</option>
                <option value="UPLOAD_IMAGE">UPLOAD_IMAGE</option>
              </select>
            </label>

            <label>
              Start time
              <input
                type="datetime-local"
                value={examForm.startTime}
                onChange={(event) => setExamForm((prev) => ({ ...prev, startTime: event.target.value }))}
                required
              />
            </label>

            <label>
              End time
              <input
                type="datetime-local"
                value={examForm.endTime}
                onChange={(event) => setExamForm((prev) => ({ ...prev, endTime: event.target.value }))}
                required
              />
            </label>

            <button type="submit" disabled={examBusy}>
              {examBusy ? "Creating..." : "Create exam"}
            </button>
          </form>

          <form className="stack-form submit-form" onSubmit={handleSubmitExam}>
            <h3>Submit Simulation</h3>
            <label>
              Answer key JSON
              <textarea
                rows={2}
                value={submitForm.answerKey}
                onChange={(event) => setSubmitForm((prev) => ({ ...prev, answerKey: event.target.value }))}
              />
            </label>
            <label>
              Student answers JSON
              <textarea
                rows={2}
                value={submitForm.studentAnswers}
                onChange={(event) => setSubmitForm((prev) => ({ ...prev, studentAnswers: event.target.value }))}
              />
            </label>
            <button type="submit">Submit exam response</button>
          </form>

          {examInfo ? <p className="feedback success">{examInfo}</p> : null}
          {submitInfo ? <p className="feedback success">{submitInfo}</p> : null}
          {examError ? <p className="feedback error">{examError}</p> : null}
          {createdExamId ? <p className="feedback">Latest exam ID: {createdExamId}</p> : null}
        </article>

        <article className="panel-card panel-card-wide">
          <div className="panel-head">
            <h2>4) Live Proctoring Stream</h2>
            <small>Backend WS bridge</small>
          </div>

          <div className="stack-form">
            <label>
              Attempt UUID
              <input
                type="text"
                value={attemptId}
                onChange={(event) => setAttemptId(event.target.value)}
                required
              />
            </label>

            <div className="row-actions">
              <button type="button" onClick={connectProctorSocket}>
                Connect WS
              </button>
              <button type="button" className="ghost-btn" onClick={disconnectProctorSocket}>
                Disconnect
              </button>
              <button type="button" className="ghost-btn" onClick={() => setAttemptId(newAttemptId())}>
                New attempt ID
              </button>
            </div>

            <p className="status-line">
              Socket status: <strong>{wsStatus}</strong>
            </p>

            <form className="stack-form" onSubmit={sendProctorEvent}>
              <label>
                Violation type
                <input
                  type="text"
                  value={eventForm.violationType}
                  onChange={(event) => setEventForm((prev) => ({ ...prev, violationType: event.target.value }))}
                  required
                />
              </label>

              <div className="row-grid">
                <label>
                  Risk score (0-100)
                  <input
                    type="number"
                    min={0}
                    max={100}
                    value={eventForm.riskScore}
                    onChange={(event) => setEventForm((prev) => ({ ...prev, riskScore: event.target.value }))}
                    required
                  />
                </label>

                <label>
                  Yaw
                  <input
                    type="number"
                    value={eventForm.yaw}
                    onChange={(event) => setEventForm((prev) => ({ ...prev, yaw: event.target.value }))}
                    required
                  />
                </label>

                <label>
                  Local status
                  <input
                    type="text"
                    value={eventForm.status}
                    onChange={(event) => setEventForm((prev) => ({ ...prev, status: event.target.value }))}
                    required
                  />
                </label>
              </div>

              <button type="submit">Send metadata event</button>
            </form>
          </div>

          {wsError ? <p className="feedback error">{wsError}</p> : null}

          <div className="activity-feed">
            {wsActivity.length === 0 ? (
              <p className="empty-cell">No WebSocket activity yet.</p>
            ) : (
              wsActivity.map((item) => (
                <article key={item.id} className={`activity-item ${item.type}`}>
                  <p className="activity-type">{item.type.toUpperCase()}</p>
                  <pre>{JSON.stringify(item.payload, null, 2)}</pre>
                </article>
              ))
            )}
          </div>
        </article>
      </section>
    </main>
  );
}
