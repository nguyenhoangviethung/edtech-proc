"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { buildProctoringSocketUrl, newAttemptId } from "../lib/backend";
import styles from "./ExamSimulationArena.module.css";

const MOCK_EXAM = {
  id: "mock-exam-2026-spring",
  title: "Mock Midterm - Applied AI for Education",
  durationMinutes: 20,
  candidateName: "Nguyen Van A",
  candidateCode: "SV-2026-017",
  rules: [
    "Bắt buộc toàn màn hình trong suốt phiên thi",
    "Bật webcam để MediaPipe theo dõi khuôn mặt (yaw/pitch/EAR)",
    "Không chuyển tab hoặc mở ứng dụng khác",
    "Không dùng phím tắt copy/paste/in ra PDF",
    "Hệ thống sẽ tự nộp bài khi rủi ro vượt ngưỡng",
  ],
  questions: [
    {
      id: "q1",
      content: "Thuật toán nào phù hợp nhất để phát hiện bất thường từ hành vi giám sát theo thời gian thực?",
      options: ["Isolation Forest", "K-Means", "Linear Regression", "Naive Bayes"],
      correct: "Isolation Forest",
    },
    {
      id: "q2",
      content: "Trong kiến trúc proctoring, tín hiệu nào thường dùng để xác định thao tác đáng ngờ?",
      options: ["CPU temperature", "Yaw/Pitch + tab visibility", "Screen brightness", "Mouse DPI"],
      correct: "Yaw/Pitch + tab visibility",
    },
    {
      id: "q3",
      content: "Mục tiêu của cơ chế decay risk score là gì?",
      options: [
        "Làm điểm rủi ro tăng nhanh hơn",
        "Giảm dần rủi ro khi hành vi quay lại bình thường",
        "Vô hiệu hóa cảnh báo",
        "Tăng độ nhạy cho mọi cảnh báo",
      ],
      correct: "Giảm dần rủi ro khi hành vi quay lại bình thường",
    },
    {
      id: "q4",
      content: "Nếu candidate thoát fullscreen nhiều lần, hệ thống nên xử lý thế nào?",
      options: [
        "Bỏ qua để tránh false positive",
        "Ghi log sự kiện và tăng risk score",
        "Chỉ gửi cảnh báo cho UI, không lưu backend",
        "Reset toàn bộ phiên thi",
      ],
      correct: "Ghi log sự kiện và tăng risk score",
    },
    {
      id: "q5",
      content: "Thành phần nào phù hợp để truyền metadata gian lận real-time lên backend?",
      options: ["FTP", "SMTP", "WebSocket", "Bluetooth"],
      correct: "WebSocket",
    },
    {
      id: "q6",
      content: "Khi bằng chứng chưa đủ kết luận gian lận, verdict nên là gì để đảm bảo công bằng?",
      options: ["CLEAN", "WARNING", "VIOLATION", "BLOCKED"],
      correct: "WARNING",
    },
  ],
};

const MAX_RISK_SCORE = 100;
const AUTO_SUBMIT_RISK = 85;
const AUTO_SUBMIT_VIOLATIONS = 6;
const VIOLATION_COOLDOWN_MS = 2500;

const MEDIAPIPE_WASM_URL = "https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.18/wasm";
const MEDIAPIPE_MODEL_URL =
  "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task";
const MEDIAPIPE_PROCESS_INTERVAL_MS = 150;
const MEDIAPIPE_NO_FACE_FRAMES = 10;
const MEDIAPIPE_LOOK_AWAY_FRAMES = 8;
const MEDIAPIPE_DROWSY_FRAMES = 10;
const MEDIAPIPE_EAR_THRESHOLD = 0.19;
const MEDIAPIPE_YAW_THRESHOLD = 22;
const MEDIAPIPE_PITCH_MIN = -24;
const MEDIAPIPE_PITCH_MAX = 22;

const LEFT_EYE_EAR_IDX = [33, 160, 158, 133, 153, 144];
const RIGHT_EYE_EAR_IDX = [362, 385, 387, 263, 373, 380];

function clamp(value, minValue, maxValue) {
  return Math.min(Math.max(value, minValue), maxValue);
}

function dist2D(pointA, pointB) {
  const dx = pointA.x - pointB.x;
  const dy = pointA.y - pointB.y;
  return Math.sqrt(dx * dx + dy * dy);
}

function computeEar(landmarks, indices) {
  const [p1, p2, p3, p4, p5, p6] = indices.map((index) => landmarks[index]);
  if (!p1 || !p2 || !p3 || !p4 || !p5 || !p6) {
    return 0;
  }

  const vertical1 = dist2D(p2, p6);
  const vertical2 = dist2D(p3, p5);
  const horizontal = dist2D(p1, p4);
  if (horizontal <= 1e-6) {
    return 0;
  }

  return (vertical1 + vertical2) / (2 * horizontal);
}

function matrixToEulerDegrees(matrixData) {
  if (!matrixData || matrixData.length < 16) {
    return null;
  }

  const r00 = matrixData[0];
  const r10 = matrixData[4];
  const r11 = matrixData[5];
  const r12 = matrixData[6];
  const r20 = matrixData[8];
  const r21 = matrixData[9];
  const r22 = matrixData[10];

  const sy = Math.sqrt(r00 * r00 + r10 * r10);
  const singular = sy < 1e-6;

  let pitch;
  let yaw;
  let roll;

  if (!singular) {
    pitch = Math.atan2(r21, r22);
    yaw = Math.atan2(-r20, sy);
    roll = Math.atan2(r10, r00);
  } else {
    pitch = Math.atan2(-r12, r11);
    yaw = Math.atan2(-r20, sy);
    roll = 0;
  }

  return {
    pitch: clamp((pitch * 180) / Math.PI, -70, 70),
    yaw: clamp((-yaw * 180) / Math.PI, -70, 70),
    roll: clamp((roll * 180) / Math.PI, -90, 90),
    source: "MATRIX",
  };
}

function fallbackPoseFromLandmarks(landmarks) {
  const leftOuter = landmarks[33];
  const rightOuter = landmarks[263];
  const nose = landmarks[1];
  const mouthTop = landmarks[13];
  const mouthBottom = landmarks[14];

  if (!leftOuter || !rightOuter || !nose || !mouthTop || !mouthBottom) {
    return { pitch: 0, yaw: 0, roll: 0, source: "LANDMARKS" };
  }

  const eyeMidX = (leftOuter.x + rightOuter.x) / 2;
  const halfEyeDistance = Math.max(0.001, Math.abs(rightOuter.x - leftOuter.x) / 2);
  const yaw = clamp(((nose.x - eyeMidX) / halfEyeDistance) * 34, -65, 65);

  const eyeMidY = (leftOuter.y + rightOuter.y) / 2;
  const mouthY = (mouthTop.y + mouthBottom.y) / 2;
  const eyeToMouth = Math.max(0.001, mouthY - eyeMidY);
  const pitch = clamp((((nose.y - eyeMidY) / eyeToMouth) - 0.42) * 58, -65, 65);

  return {
    pitch,
    yaw,
    roll: 0,
    source: "LANDMARKS",
  };
}

function getChoiceLabel(index) {
  return String.fromCharCode(65 + index);
}

function formatClock(totalSeconds) {
  const safeValue = Math.max(0, totalSeconds);
  const mins = Math.floor(safeValue / 60)
    .toString()
    .padStart(2, "0");
  const secs = Math.floor(safeValue % 60)
    .toString()
    .padStart(2, "0");
  return `${mins}:${secs}`;
}

function nowLabel() {
  return new Date().toLocaleTimeString("vi-VN", {
    hour12: false,
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
}

function scoreExam(answers) {
  let correct = 0;
  for (const question of MOCK_EXAM.questions) {
    if (answers[question.id] === question.correct) {
      correct += 1;
    }
  }

  const total = MOCK_EXAM.questions.length;
  const percent = total === 0 ? 0 : Math.round((correct / total) * 100);
  return { correct, total, percent };
}

export default function ExamSimulationArena() {
  const [phase, setPhase] = useState("idle");
  const [currentQuestionIndex, setCurrentQuestionIndex] = useState(0);
  const [answers, setAnswers] = useState({});
  const [remainingSeconds, setRemainingSeconds] = useState(MOCK_EXAM.durationMinutes * 60);

  const [riskScore, setRiskScore] = useState(0);
  const [violations, setViolations] = useState([]);
  const [proctorEvents, setProctorEvents] = useState([]);
  const [attemptId, setAttemptId] = useState(() => newAttemptId());
  const [wsStatus, setWsStatus] = useState("DISCONNECTED");
  const [wsError, setWsError] = useState("");
  const [mediaPipeStatus, setMediaPipeStatus] = useState("OFF");
  const [mediaPipeError, setMediaPipeError] = useState("");
  const [faceMetrics, setFaceMetrics] = useState({
    detected: false,
    ear: 0,
    yaw: 0,
    pitch: 0,
    roll: 0,
    source: "N/A",
  });
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [result, setResult] = useState(null);

  const socketRef = useRef(null);
  const webcamVideoRef = useRef(null);
  const webcamStreamRef = useRef(null);
  const mediaPipeLandmarkerRef = useRef(null);
  const mediaPipeAnimationRef = useRef(0);
  const mediaPipeLastTickRef = useRef(0);
  const mediaPipeCountersRef = useRef({
    noFace: 0,
    drowsy: 0,
    away: 0,
  });
  const phaseRef = useRef(phase);
  const riskRef = useRef(riskScore);
  const timerRef = useRef(null);
  const lastViolationTimeRef = useRef({});
  const registerViolationRef = useRef(null);
  const submitExamRef = useRef(null);

  useEffect(() => {
    phaseRef.current = phase;
  }, [phase]);

  useEffect(() => {
    riskRef.current = riskScore;
  }, [riskScore]);

  const activeQuestion = MOCK_EXAM.questions[currentQuestionIndex];
  const answeredCount = useMemo(() => Object.keys(answers).length, [answers]);

  const appendProctorEvent = useCallback((type, payload) => {
    setProctorEvents((prev) => {
      const next = [{ id: `${Date.now()}-${Math.random()}`, type, payload }, ...prev];
      return next.slice(0, 40);
    });
  }, []);

  const disconnectSocket = useCallback(() => {
    if (socketRef.current) {
      socketRef.current.close();
      socketRef.current = null;
    }
  }, []);

  const cleanupMediaPipeRuntime = useCallback(() => {
    if (mediaPipeAnimationRef.current) {
      cancelAnimationFrame(mediaPipeAnimationRef.current);
      mediaPipeAnimationRef.current = 0;
    }

    if (webcamStreamRef.current) {
      webcamStreamRef.current.getTracks().forEach((track) => track.stop());
      webcamStreamRef.current = null;
    }

    if (webcamVideoRef.current) {
      webcamVideoRef.current.pause();
      webcamVideoRef.current.srcObject = null;
    }

    if (mediaPipeLandmarkerRef.current) {
      mediaPipeLandmarkerRef.current.close?.();
      mediaPipeLandmarkerRef.current = null;
    }

    mediaPipeLastTickRef.current = 0;
    mediaPipeCountersRef.current = {
      noFace: 0,
      drowsy: 0,
      away: 0,
    };
  }, []);

  const connectSocket = useCallback(() => {
    setWsError("");
    disconnectSocket();

    const ws = new WebSocket(buildProctoringSocketUrl(attemptId));
    socketRef.current = ws;
    setWsStatus("CONNECTING");

    ws.onopen = () => {
      setWsStatus("CONNECTED");
      appendProctorEvent("system", { message: "Proctor socket connected" });
    };

    ws.onmessage = (event) => {
      try {
        appendProctorEvent("ack", JSON.parse(event.data));
      } catch {
        appendProctorEvent("ack", { raw: event.data });
      }
    };

    ws.onerror = () => {
      setWsStatus("ERROR");
      setWsError("Không mở được kết nối WebSocket tới backend.");
    };

    ws.onclose = () => {
      setWsStatus("DISCONNECTED");
      socketRef.current = null;
      appendProctorEvent("system", { message: "Proctor socket disconnected" });
    };
  }, [appendProctorEvent, attemptId, disconnectSocket]);

  const emitProctoringViolation = useCallback(
    (violationType, metadata) => {
      const payload = {
        violation_type: violationType,
        risk_score: riskRef.current,
        metadata,
        timestamp: new Date().toISOString(),
        snapshot_url: null,
      };

      appendProctorEvent("sent", payload);
      if (socketRef.current && socketRef.current.readyState === WebSocket.OPEN) {
        socketRef.current.send(JSON.stringify(payload));
      }
    },
    [appendProctorEvent],
  );

  const submitExam = useCallback(
    (reason) => {
      if (phaseRef.current !== "running") {
        return;
      }

      const scoring = scoreExam(answers);
      setResult({
        ...scoring,
        reason,
        finalRisk: riskRef.current,
        totalViolations: violations.length,
      });
      setPhase("submitted");
      phaseRef.current = "submitted";
      appendProctorEvent("system", {
        message: `Exam submitted (${reason})`,
        at: new Date().toISOString(),
      });
      cleanupMediaPipeRuntime();
      disconnectSocket();

      if (document.fullscreenElement) {
        document.exitFullscreen?.().catch(() => {
          // Ignore fullscreen exit errors.
        });
      }
    },
    [answers, appendProctorEvent, cleanupMediaPipeRuntime, disconnectSocket, violations.length],
  );

  const registerViolation = useCallback(
    ({ type, message, penalty }) => {
      if (phaseRef.current !== "running") {
        return;
      }

      const now = Date.now();
      const previous = lastViolationTimeRef.current[type] || 0;
      if (now - previous < VIOLATION_COOLDOWN_MS) {
        return;
      }
      lastViolationTimeRef.current[type] = now;

      const nextRisk = Math.min(MAX_RISK_SCORE, riskRef.current + penalty);
      riskRef.current = nextRisk;
      setRiskScore(nextRisk);

      setViolations((prev) => {
        const entry = {
          id: `${type}-${now}`,
          type,
          message,
          penalty,
          at: nowLabel(),
        };
        const next = [entry, ...prev].slice(0, 20);

        emitProctoringViolation(type, {
          status: "WARNING",
          local_message: message,
          local_penalty: penalty,
          risk_after_event: nextRisk,
          question_index: currentQuestionIndex + 1,
        });

        if (nextRisk >= AUTO_SUBMIT_RISK || next.length >= AUTO_SUBMIT_VIOLATIONS) {
          submitExam("AUTO_SUBMIT_CHEATING_RISK");
        }

        return next;
      });
    },
    [currentQuestionIndex, emitProctoringViolation, submitExam],
  );

  useEffect(() => {
    registerViolationRef.current = registerViolation;
  }, [registerViolation]);

  useEffect(() => {
    submitExamRef.current = submitExam;
  }, [submitExam]);

  const startExam = useCallback(async () => {
    setAnswers({});
    setCurrentQuestionIndex(0);
    setRemainingSeconds(MOCK_EXAM.durationMinutes * 60);
    setRiskScore(0);
    riskRef.current = 0;
    setViolations([]);
    setResult(null);
    setProctorEvents([]);
    setWsError("");
    setMediaPipeError("");
    setMediaPipeStatus("LOADING");
    setFaceMetrics({ detected: false, ear: 0, yaw: 0, pitch: 0, roll: 0, source: "N/A" });
    setPhase("running");
    phaseRef.current = "running";
    connectSocket();

    try {
      await document.documentElement.requestFullscreen?.();
      setIsFullscreen(Boolean(document.fullscreenElement));
    } catch {
      setIsFullscreen(Boolean(document.fullscreenElement));
      registerViolation({
        type: "FULLSCREEN_NOT_ENABLED",
        message: "Không bật được toàn màn hình khi bắt đầu thi.",
        penalty: 12,
      });
    }
  }, [connectSocket, registerViolation]);

  const resetAttempt = useCallback(() => {
    cleanupMediaPipeRuntime();
    disconnectSocket();
    if (timerRef.current) {
      clearInterval(timerRef.current);
      timerRef.current = null;
    }

    setAttemptId(newAttemptId());
    setPhase("idle");
    phaseRef.current = "idle";
    setCurrentQuestionIndex(0);
    setAnswers({});
    setRemainingSeconds(MOCK_EXAM.durationMinutes * 60);
    setRiskScore(0);
    riskRef.current = 0;
    setViolations([]);
    setProctorEvents([]);
    setResult(null);
    setWsError("");
    setMediaPipeError("");
    setFaceMetrics({ detected: false, ear: 0, yaw: 0, pitch: 0, roll: 0, source: "N/A" });
    setMediaPipeStatus("OFF");
    setWsStatus("DISCONNECTED");
  }, [cleanupMediaPipeRuntime, disconnectSocket]);

  useEffect(() => {
    if (phase !== "running") {
      if (timerRef.current) {
        clearInterval(timerRef.current);
        timerRef.current = null;
      }
      return;
    }

    timerRef.current = setInterval(() => {
      setRemainingSeconds((prev) => {
        if (prev <= 1) {
          submitExam("TIME_UP");
          return 0;
        }
        return prev - 1;
      });
    }, 1000);

    return () => {
      if (timerRef.current) {
        clearInterval(timerRef.current);
        timerRef.current = null;
      }
    };
  }, [phase, submitExam]);

  useEffect(() => {
    if (phase !== "running") {
      cleanupMediaPipeRuntime();
      setMediaPipeStatus("OFF");
      return undefined;
    }

    let disposed = false;

    const bootMediaPipe = async () => {
      setMediaPipeStatus("LOADING");
      setMediaPipeError("");

      try {
        if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
          throw new Error("Trình duyệt không hỗ trợ webcam API.");
        }

        const { FaceLandmarker, FilesetResolver } = await import("@mediapipe/tasks-vision");
        if (disposed) {
          return;
        }

        const vision = await FilesetResolver.forVisionTasks(MEDIAPIPE_WASM_URL);
        if (disposed) {
          return;
        }

        const landmarker = await FaceLandmarker.createFromOptions(vision, {
          baseOptions: {
            modelAssetPath: MEDIAPIPE_MODEL_URL,
            delegate: "GPU",
          },
          runningMode: "VIDEO",
          numFaces: 1,
          outputFaceBlendshapes: false,
          outputFacialTransformationMatrixes: true,
        });
        if (disposed) {
          landmarker.close?.();
          return;
        }
        mediaPipeLandmarkerRef.current = landmarker;

        const stream = await navigator.mediaDevices.getUserMedia({
          video: {
            facingMode: "user",
            width: { ideal: 960 },
            height: { ideal: 540 },
          },
          audio: false,
        });

        if (disposed) {
          stream.getTracks().forEach((track) => track.stop());
          return;
        }

        webcamStreamRef.current = stream;
        const videoElement = webcamVideoRef.current;
        if (!videoElement) {
          throw new Error("Không tìm thấy vùng video để hiển thị webcam.");
        }

        videoElement.srcObject = stream;
        await videoElement.play();
        if (disposed) {
          return;
        }

        setMediaPipeStatus("RUNNING");

        const detectLoop = () => {
          if (disposed || phaseRef.current !== "running") {
            return;
          }

          const currentLandmarker = mediaPipeLandmarkerRef.current;
          const currentVideo = webcamVideoRef.current;

          if (!currentLandmarker || !currentVideo || currentVideo.readyState < 2) {
            mediaPipeAnimationRef.current = requestAnimationFrame(detectLoop);
            return;
          }

          const now = performance.now();
          if (now - mediaPipeLastTickRef.current >= MEDIAPIPE_PROCESS_INTERVAL_MS) {
            mediaPipeLastTickRef.current = now;

            try {
              const output = currentLandmarker.detectForVideo(currentVideo, now);
              const landmarks = output?.faceLandmarks?.[0];

              if (!landmarks) {
                mediaPipeCountersRef.current.noFace += 1;
                mediaPipeCountersRef.current.drowsy = 0;
                mediaPipeCountersRef.current.away = 0;

                setFaceMetrics((prev) => (prev.detected ? { ...prev, detected: false } : prev));

                if (mediaPipeCountersRef.current.noFace >= MEDIAPIPE_NO_FACE_FRAMES) {
                  mediaPipeCountersRef.current.noFace = 0;
                  registerViolationRef.current?.({
                    type: "MEDIAPIPE_NO_FACE",
                    message: "MediaPipe không nhận diện được khuôn mặt liên tục.",
                    penalty: 16,
                  });
                }
              } else {
                mediaPipeCountersRef.current.noFace = 0;

                const leftEar = computeEar(landmarks, LEFT_EYE_EAR_IDX);
                const rightEar = computeEar(landmarks, RIGHT_EYE_EAR_IDX);
                const ear = Number(((leftEar + rightEar) / 2).toFixed(3));

                const matrixPose = matrixToEulerDegrees(output?.facialTransformationMatrixes?.[0]?.data);
                const pose = matrixPose || fallbackPoseFromLandmarks(landmarks);

                const yaw = Number(pose.yaw.toFixed(1));
                const pitch = Number(pose.pitch.toFixed(1));
                const roll = Number(pose.roll.toFixed(1));

                setFaceMetrics({
                  detected: true,
                  ear,
                  yaw,
                  pitch,
                  roll,
                  source: pose.source,
                });

                if (ear < MEDIAPIPE_EAR_THRESHOLD) {
                  mediaPipeCountersRef.current.drowsy += 1;
                } else {
                  mediaPipeCountersRef.current.drowsy = Math.max(0, mediaPipeCountersRef.current.drowsy - 1);
                }

                const lookingAway =
                  Math.abs(yaw) > MEDIAPIPE_YAW_THRESHOLD ||
                  pitch < MEDIAPIPE_PITCH_MIN ||
                  pitch > MEDIAPIPE_PITCH_MAX;

                if (lookingAway) {
                  mediaPipeCountersRef.current.away += 1;
                } else {
                  mediaPipeCountersRef.current.away = Math.max(0, mediaPipeCountersRef.current.away - 1);
                }

                if (mediaPipeCountersRef.current.drowsy >= MEDIAPIPE_DROWSY_FRAMES) {
                  mediaPipeCountersRef.current.drowsy = 0;
                  registerViolationRef.current?.({
                    type: "MEDIAPIPE_DROWSINESS",
                    message: `MediaPipe phát hiện ngủ gật (EAR thấp: ${ear}).`,
                    penalty: 13,
                  });
                }

                if (mediaPipeCountersRef.current.away >= MEDIAPIPE_LOOK_AWAY_FRAMES) {
                  mediaPipeCountersRef.current.away = 0;
                  registerViolationRef.current?.({
                    type: "MEDIAPIPE_LOOK_AWAY",
                    message: `MediaPipe phát hiện lệch góc nhìn (yaw ${yaw}, pitch ${pitch}).`,
                    penalty: 12,
                  });
                }
              }
            } catch {
              setMediaPipeStatus("ERROR");
              setMediaPipeError("MediaPipe runtime bị lỗi trong lúc nhận diện.");
              registerViolationRef.current?.({
                type: "MEDIAPIPE_RUNTIME_ERROR",
                message: "Lỗi runtime khi xử lý face landmarks.",
                penalty: 10,
              });
              return;
            }
          }

          mediaPipeAnimationRef.current = requestAnimationFrame(detectLoop);
        };

        mediaPipeAnimationRef.current = requestAnimationFrame(detectLoop);
      } catch (error) {
        setMediaPipeStatus("ERROR");
        setMediaPipeError(error instanceof Error ? error.message : "Không khởi tạo được MediaPipe camera.");
        registerViolationRef.current?.({
          type: "MEDIAPIPE_CAMERA_BLOCKED",
          message: "Không truy cập được webcam cho MediaPipe.",
          penalty: 18,
        });
      }
    };

    bootMediaPipe();

    return () => {
      disposed = true;
      cleanupMediaPipeRuntime();
    };
  }, [cleanupMediaPipeRuntime, phase]);

  useEffect(() => {
    if (phase !== "running") {
      return undefined;
    }

    const onVisibilityChange = () => {
      if (document.hidden) {
        registerViolation({
          type: "TAB_SWITCHED",
          message: "Phát hiện chuyển tab hoặc thu nhỏ trình duyệt.",
          penalty: 22,
        });
      }
    };

    const onWindowBlur = () => {
      registerViolation({
        type: "WINDOW_BLUR",
        message: "Cửa sổ thi bị mất focus.",
        penalty: 16,
      });
    };

    const onFullscreenChange = () => {
      const full = Boolean(document.fullscreenElement);
      setIsFullscreen(full);
      if (!full) {
        registerViolation({
          type: "FULLSCREEN_EXIT",
          message: "Thoát chế độ toàn màn hình trong lúc thi.",
          penalty: 18,
        });
      }
    };

    const onKeyDown = (event) => {
      const key = event.key.toLowerCase();

      if ((event.ctrlKey || event.metaKey) && ["c", "v", "x", "a", "p", "s"].includes(key)) {
        event.preventDefault();
        registerViolation({
          type: "RESTRICTED_SHORTCUT",
          message: `Dùng phím tắt bị chặn: ${event.key.toUpperCase()}`,
          penalty: 8,
        });
      }

      if (event.altKey && key === "tab") {
        registerViolation({
          type: "ALT_TAB_ATTEMPT",
          message: "Phát hiện thao tác chuyển ứng dụng (Alt+Tab).",
          penalty: 20,
        });
      }

      if (event.key === "F11") {
        registerViolation({
          type: "FULLSCREEN_TOGGLE_KEY",
          message: "Phím F11 được bấm trong phiên thi.",
          penalty: 12,
        });
      }
    };

    const onContextMenu = (event) => {
      event.preventDefault();
      registerViolation({
        type: "RIGHT_CLICK_BLOCKED",
        message: "Đã chặn thao tác chuột phải.",
        penalty: 6,
      });
    };

    document.addEventListener("visibilitychange", onVisibilityChange);
    window.addEventListener("blur", onWindowBlur);
    document.addEventListener("fullscreenchange", onFullscreenChange);
    window.addEventListener("keydown", onKeyDown);
    window.addEventListener("contextmenu", onContextMenu);

    return () => {
      document.removeEventListener("visibilitychange", onVisibilityChange);
      window.removeEventListener("blur", onWindowBlur);
      document.removeEventListener("fullscreenchange", onFullscreenChange);
      window.removeEventListener("keydown", onKeyDown);
      window.removeEventListener("contextmenu", onContextMenu);
    };
  }, [phase, registerViolation]);

  useEffect(() => {
    return () => {
      cleanupMediaPipeRuntime();
      disconnectSocket();
      if (timerRef.current) {
        clearInterval(timerRef.current);
      }
    };
  }, [cleanupMediaPipeRuntime, disconnectSocket]);

  const progressPercent = Math.round((answeredCount / MOCK_EXAM.questions.length) * 100);
  const lowTime = remainingSeconds <= 120;
  const mediaPipeBadgeClass = `${styles.cameraBadge} ${
    mediaPipeStatus === "RUNNING"
      ? styles.cameraBadgeRunning
      : mediaPipeStatus === "ERROR"
        ? styles.cameraBadgeError
        : mediaPipeStatus === "LOADING"
          ? styles.cameraBadgeLoading
          : ""
  }`;

  return (
    <main className={styles.page}>
      <div className={styles.backdropGlowA} />
      <div className={styles.backdropGlowB} />

      <header className={styles.hero}>
        <p className={styles.kicker}>Exam Simulation</p>
        <h1>Online Exam Room - Mock Candidate View</h1>
        <p className={styles.heroText}>
          Màn hình này giả lập giao diện thí sinh đang làm bài trực tuyến với dữ liệu mock và cơ chế kiểm
          soát gian lận theo thời gian thực.
        </p>
      </header>

      <section className={styles.grid}>
        <article className={styles.examCard}>
          <div className={styles.examTopLine}>
            <div>
              <h2>{MOCK_EXAM.title}</h2>
              <p>
                Candidate: <strong>{MOCK_EXAM.candidateName}</strong> ({MOCK_EXAM.candidateCode})
              </p>
              <p className={styles.metaLine}>Attempt ID: {attemptId}</p>
            </div>

            <div className={`${styles.clockCard} ${lowTime ? styles.clockWarning : ""}`}>
              <span>Time left</span>
              <strong>{formatClock(remainingSeconds)}</strong>
            </div>
          </div>

          {phase === "idle" ? (
            <div className={styles.startPanel}>
              <h3>Quy định trước khi bắt đầu</h3>
              <ul>
                {MOCK_EXAM.rules.map((rule) => (
                  <li key={rule}>{rule}</li>
                ))}
              </ul>
              <div className={styles.actionRow}>
                <button type="button" onClick={startExam}>
                  Bắt đầu thi mock
                </button>
              </div>
            </div>
          ) : null}

          {phase === "running" ? (
            <>
              <div className={styles.progressWrap}>
                <p>
                  Tiến độ làm bài: {answeredCount}/{MOCK_EXAM.questions.length}
                </p>
                <div className={styles.progressBar}>
                  <span style={{ width: `${progressPercent}%` }} />
                </div>
              </div>

              <div className={styles.questionBlock}>
                <p className={styles.questionIndex}>
                  Câu {currentQuestionIndex + 1} / {MOCK_EXAM.questions.length}
                </p>
                <h3>{activeQuestion.content}</h3>

                <div className={styles.choices}>
                  {activeQuestion.options.map((choice, index) => {
                    const selected = answers[activeQuestion.id] === choice;
                    return (
                      <button
                        key={choice}
                        type="button"
                        className={`${styles.choiceButton} ${selected ? styles.choiceSelected : ""}`}
                        onClick={() =>
                          setAnswers((prev) => ({
                            ...prev,
                            [activeQuestion.id]: choice,
                          }))
                        }
                      >
                        <span>{getChoiceLabel(index)}</span>
                        {choice}
                      </button>
                    );
                  })}
                </div>
              </div>

              <div className={styles.actionRow}>
                <button
                  type="button"
                  className={styles.ghostBtn}
                  onClick={() => setCurrentQuestionIndex((prev) => Math.max(0, prev - 1))}
                  disabled={currentQuestionIndex === 0}
                >
                  Câu trước
                </button>

                <button
                  type="button"
                  className={styles.ghostBtn}
                  onClick={() =>
                    setCurrentQuestionIndex((prev) => Math.min(MOCK_EXAM.questions.length - 1, prev + 1))
                  }
                  disabled={currentQuestionIndex === MOCK_EXAM.questions.length - 1}
                >
                  Câu tiếp
                </button>

                <button type="button" onClick={() => submitExam("MANUAL_SUBMIT")}>Nộp bài</button>
              </div>
            </>
          ) : null}

          {phase === "submitted" && result ? (
            <div className={styles.resultPanel}>
              <h3>Kết quả mock exam</h3>
              <p>
                Điểm: <strong>{result.correct}</strong> / {result.total} ({result.percent}%)
              </p>
              <p>
                Lý do nộp: <strong>{result.reason}</strong>
              </p>
              <p>
                Risk cuối: <strong>{result.finalRisk}</strong> | Số vi phạm: <strong>{result.totalViolations}</strong>
              </p>

              <div className={styles.actionRow}>
                <button type="button" onClick={resetAttempt}>
                  Thi lại mock data
                </button>
              </div>
            </div>
          ) : null}
        </article>

        <aside className={styles.proctorCard}>
          <h2>Anti-Cheat Monitor</h2>

          <div className={styles.cameraPanel}>
            <div className={styles.cameraHeader}>
              <h3>MediaPipe Face Monitor</h3>
              <span className={mediaPipeBadgeClass}>{mediaPipeStatus}</span>
            </div>
            <video ref={webcamVideoRef} autoPlay muted playsInline className={styles.cameraFeed} />
            <p className={styles.cameraHint}>
              Trạng thái gian lận webcam dựa trên EAR, yaw/pitch và nhận diện khuôn mặt liên tục.
            </p>
          </div>

          <div className={styles.metricGrid}>
            <article>
              <span>Risk score</span>
              <strong>{riskScore}</strong>
            </article>
            <article>
              <span>Socket</span>
              <strong>{wsStatus}</strong>
            </article>
            <article>
              <span>Fullscreen</span>
              <strong>{isFullscreen ? "ON" : "OFF"}</strong>
            </article>
            <article>
              <span>Violations</span>
              <strong>{violations.length}</strong>
            </article>
            <article>
              <span>Face</span>
              <strong>{faceMetrics.detected ? "DETECTED" : "NO FACE"}</strong>
            </article>
            <article>
              <span>EAR</span>
              <strong>{faceMetrics.detected ? faceMetrics.ear : "-"}</strong>
            </article>
            <article>
              <span>Yaw</span>
              <strong>{faceMetrics.detected ? faceMetrics.yaw : "-"}</strong>
            </article>
            <article>
              <span>Pitch</span>
              <strong>{faceMetrics.detected ? faceMetrics.pitch : "-"}</strong>
            </article>
          </div>

          <div className={styles.riskBar}>
            <span style={{ width: `${Math.min(riskScore, 100)}%` }} />
          </div>

          {phase === "running" && !isFullscreen ? (
            <button
              type="button"
              className={styles.fullscreenBtn}
              onClick={() => document.documentElement.requestFullscreen?.().catch(() => {})}
            >
              Quay lại toàn màn hình
            </button>
          ) : null}

          {wsError ? <p className={styles.errorText}>{wsError}</p> : null}
          {mediaPipeError ? <p className={styles.errorText}>{mediaPipeError}</p> : null}

          <div className={styles.logPanel}>
            <h3>Violation log</h3>
            {violations.length === 0 ? (
              <p className={styles.emptyLine}>Chưa có vi phạm nào.</p>
            ) : (
              <ul>
                {violations.map((violation) => (
                  <li key={violation.id}>
                    <p>
                      <strong>{violation.type}</strong> (+{violation.penalty})
                    </p>
                    <p>{violation.message}</p>
                    <span>{violation.at}</span>
                  </li>
                ))}
              </ul>
            )}
          </div>

          <div className={styles.logPanel}>
            <h3>Proctoring events</h3>
            {proctorEvents.length === 0 ? (
              <p className={styles.emptyLine}>Chưa có event gửi/nhận.</p>
            ) : (
              <ul>
                {proctorEvents.slice(0, 8).map((event) => (
                  <li key={event.id}>
                    <p>
                      <strong>{event.type.toUpperCase()}</strong>
                    </p>
                    <code>{JSON.stringify(event.payload)}</code>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </aside>
      </section>
    </main>
  );
}