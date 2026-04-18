"use client";

import { useState } from "react";

import AcademicPortal from "../components/AcademicPortal";
import ExamSimulationArena from "../components/ExamSimulationArena";
import styles from "./page.module.css";

export default function HomePage() {
  const [mode, setMode] = useState("exam");

  return (
    <>
      <div className={styles.switcherWrap}>
        <div className={styles.switcher}>
          <button
            type="button"
            className={mode === "exam" ? styles.active : ""}
            onClick={() => setMode("exam")}
          >
            Candidate Exam Mock
          </button>
          <button
            type="button"
            className={mode === "lms" ? styles.active : ""}
            onClick={() => setMode("lms")}
          >
            LMS Control Center
          </button>
        </div>
      </div>

      {mode === "exam" ? <ExamSimulationArena /> : <AcademicPortal />}
    </>
  );
}
