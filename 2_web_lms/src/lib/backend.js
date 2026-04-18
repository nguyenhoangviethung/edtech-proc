const API_FALLBACK = "http://localhost:8000/api/v1";

export const API_BASE_URL = (process.env.NEXT_PUBLIC_API_URL || API_FALLBACK).replace(/\/$/, "");

function deriveWsBaseFromApi(apiBaseUrl) {
  const wsOrigin = apiBaseUrl.replace(/^http/, "ws");
  if (wsOrigin.endsWith("/api/v1")) {
    return `${wsOrigin}/ws`;
  }
  return `${wsOrigin}/api/v1/ws`;
}

const wsBaseRaw = process.env.NEXT_PUBLIC_WS_URL || deriveWsBaseFromApi(API_BASE_URL);
export const WS_BASE_URL = wsBaseRaw.replace(/\/$/, "");

export function buildProctoringSocketUrl(attemptId) {
  return `${WS_BASE_URL}/proctoring/${attemptId}`;
}

async function apiRequest(path, options = {}) {
  const response = await fetch(`${API_BASE_URL}/${path.replace(/^\//, "")}`, {
    method: options.method || "GET",
    headers: {
      "Content-Type": "application/json",
      ...(options.token ? { Authorization: `Bearer ${options.token}` } : {}),
    },
    body: options.body ? JSON.stringify(options.body) : undefined,
    cache: "no-store",
  });

  const contentType = response.headers.get("content-type") || "";
  const payload = contentType.includes("application/json")
    ? await response.json()
    : await response.text();

  if (!response.ok) {
    const detail =
      typeof payload === "string"
        ? payload
        : payload?.detail || payload?.message || JSON.stringify(payload);
    throw new Error(`Request failed (${response.status}): ${detail}`);
  }

  return payload;
}

export function login(credentials) {
  return apiRequest("/auth/login", {
    method: "POST",
    body: credentials,
  });
}

export function registerAccount(payload) {
  return apiRequest("/auth/register", {
    method: "POST",
    body: payload,
  });
}

export function fetchCourses(token) {
  return apiRequest("/courses", { token });
}

export function createCourse(payload, token) {
  return apiRequest("/courses", {
    method: "POST",
    body: payload,
    token,
  });
}

export function createExam(payload, token) {
  return apiRequest("/exams", {
    method: "POST",
    body: payload,
    token,
  });
}

export function submitExam(examId, payload, token) {
  return apiRequest(`/exams/${examId}/submit`, {
    method: "POST",
    body: payload,
    token,
  });
}

export function newAttemptId() {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }

  // RFC4122-like fallback for older browsers.
  return "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, (char) => {
    const rand = Math.floor(Math.random() * 16);
    const val = char === "x" ? rand : (rand & 0x3) | 0x8;
    return val.toString(16);
  });
}
