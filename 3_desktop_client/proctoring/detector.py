from __future__ import annotations

from dataclasses import dataclass
from typing import Final

import cv2
import mediapipe as mp
import numpy as np
from numpy.typing import NDArray


@dataclass(frozen=True, slots=True)
class FaceMetrics:
    ear: float
    pitch: float
    yaw: float
    roll: float
    gaze: float = 0.5


class FaceDetector:
    """Extract eye-aspect-ratio and head-pose metrics from a single face."""

    # Generic 3D face model for stable solvePnP (Y axis is positive downwards).
    FACE_3D_MODEL: Final[NDArray[np.float64]] = np.array(
        [
            [0.0, 0.0, 0.0],
            [0.0, 330.0, -65.0],
            [-225.0, -170.0, -135.0],
            [225.0, -170.0, -135.0],
            [-150.0, 150.0, -125.0],
            [150.0, 150.0, -125.0],
        ],
        dtype=np.float64,
    )

    # Nose tip, chin, left eye corner, right eye corner, left mouth corner, right mouth corner.
    FACE_2D_INDICES: Final[tuple[int, int, int, int, int, int]] = (1, 152, 33, 263, 61, 291)

    # EAR indices following common FaceMesh mapping.
    LEFT_EYE_EAR_IDX: Final[tuple[int, int, int, int, int, int]] = (33, 160, 158, 133, 153, 144)
    RIGHT_EYE_EAR_IDX: Final[tuple[int, int, int, int, int, int]] = (362, 385, 387, 263, 373, 380)

    # Gaze ratio indices (left eye).
    LEFT_EYE_OUTER_CORNER: Final[int] = 33
    LEFT_EYE_INNER_CORNER: Final[int] = 133
    LEFT_IRIS_CENTER: Final[int] = 468

    def __init__(
        self,
        max_num_faces: int = 1,
        min_detection_confidence: float = 0.5,
        min_tracking_confidence: float = 0.5,
        refine_landmarks: bool = True,
    ) -> None:
        self._face_mesh = mp.solutions.face_mesh.FaceMesh(
            static_image_mode=False,
            max_num_faces=max_num_faces,
            refine_landmarks=refine_landmarks,
            min_detection_confidence=min_detection_confidence,
            min_tracking_confidence=min_tracking_confidence,
        )

    def close(self) -> None:
        self._face_mesh.close()

    def process_frame(self, frame_bgr: NDArray[np.uint8]) -> FaceMetrics | None:
        if frame_bgr is None or frame_bgr.size == 0:
            return None

        frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        results = self._face_mesh.process(frame_rgb)
        if not results.multi_face_landmarks:
            return None

        landmarks = results.multi_face_landmarks[0].landmark
        frame_h, frame_w = frame_bgr.shape[:2]

        left_ear = self._compute_eye_ear(landmarks, self.LEFT_EYE_EAR_IDX, frame_w, frame_h)
        right_ear = self._compute_eye_ear(landmarks, self.RIGHT_EYE_EAR_IDX, frame_w, frame_h)
        avg_ear = float((left_ear + right_ear) / 2.0)
        gaze_ratio = self._get_gaze_ratio(landmarks, frame_w, frame_h)

        pitch, yaw, roll = self._estimate_head_pose(landmarks, frame_w, frame_h)
        return FaceMetrics(ear=avg_ear, pitch=pitch, yaw=yaw, roll=roll, gaze=gaze_ratio)

    def detect(self, frame_bgr: NDArray[np.uint8]) -> FaceMetrics | None:
        """Compatibility alias for older callers."""
        return self.process_frame(frame_bgr)

    def _get_gaze_ratio(
        self,
        landmarks: list,
        frame_w: int,
        frame_h: int,
    ) -> float:
        outer_corner = self._landmark_to_pixel(
            landmarks[self.LEFT_EYE_OUTER_CORNER],
            frame_w,
            frame_h,
        )
        inner_corner = self._landmark_to_pixel(
            landmarks[self.LEFT_EYE_INNER_CORNER],
            frame_w,
            frame_h,
        )
        iris_center = self._landmark_to_pixel(
            landmarks[self.LEFT_IRIS_CENTER],
            frame_w,
            frame_h,
        )

        eye_width = float(np.linalg.norm(inner_corner - outer_corner))
        if eye_width <= 1e-6:
            return 0.5

        iris_offset = float(np.linalg.norm(iris_center - outer_corner))
        gaze_ratio = iris_offset / eye_width
        return float(gaze_ratio)

    def _estimate_head_pose(
        self,
        landmarks: list,
        frame_w: int,
        frame_h: int,
    ) -> tuple[float, float, float]:
        face_2d_arr = np.array(
            [
                self._landmark_to_pixel(landmarks[index], frame_w, frame_h)
                for index in self.FACE_2D_INDICES
            ],
            dtype=np.float64,
        )

        focal_length = float(frame_w)
        camera_matrix = np.array(
            [
                [focal_length, 0.0, frame_w / 2.0],
                [0.0, focal_length, frame_h / 2.0],
                [0.0, 0.0, 1.0],
            ],
            dtype=np.float64,
        )
        dist_coeffs = np.zeros((4, 1), dtype=np.float64)

        solved, rot_vec, _ = cv2.solvePnP(
            self.FACE_3D_MODEL,
            face_2d_arr,
            camera_matrix,
            dist_coeffs,
            flags=cv2.SOLVEPNP_ITERATIVE,
        )
        if not solved:
            return 0.0, 0.0, 0.0

        rot_mat, _ = cv2.Rodrigues(rot_vec)
        angles = cv2.RQDecomp3x3(rot_mat)[0]

        pitch = float(angles[0])
        yaw = float(-angles[1])
        roll = float(angles[2])
        return pitch, yaw, roll

    @staticmethod
    def _landmark_to_pixel(landmark, frame_w: int, frame_h: int) -> NDArray[np.float64]:
        return np.array(
            [landmark.x * frame_w, landmark.y * frame_h],
            dtype=np.float64,
        )

    def _compute_eye_ear(
        self,
        landmarks: list,
        indices: tuple[int, int, int, int, int, int],
        frame_w: int,
        frame_h: int,
    ) -> float:
        p1, p2, p3, p4, p5, p6 = [
            self._landmark_to_pixel(landmarks[idx], frame_w, frame_h)
            for idx in indices
        ]

        vertical_1 = float(np.linalg.norm(p2 - p6))
        vertical_2 = float(np.linalg.norm(p3 - p5))
        horizontal = float(np.linalg.norm(p1 - p4))

        if horizontal <= 1e-6:
            return 0.0
        return (vertical_1 + vertical_2) / (2.0 * horizontal)
