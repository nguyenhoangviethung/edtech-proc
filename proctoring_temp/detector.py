from __future__ import annotations

from dataclasses import dataclass

import cv2
import mediapipe as mp
import numpy as np


LEFT_EYE = [362, 385, 387, 263, 373, 380]
RIGHT_EYE = [33, 160, 158, 133, 153, 144]
HEAD_POSE_POINTS = [1, 152, 226, 446, 57, 287]


@dataclass
class FaceMetrics:
    ear: float
    pitch: float
    yaw: float
    roll: float


class FaceDetector:
    """Extract EAR and head pose metrics from webcam frames using MediaPipe."""

    def __init__(
        self,
        max_num_faces: int = 1,
        min_detection_confidence: float = 0.5,
        min_tracking_confidence: float = 0.5,
    ) -> None:
        self._face_mesh = mp.solutions.face_mesh.FaceMesh(
            max_num_faces=max_num_faces,
            refine_landmarks=True,
            min_detection_confidence=min_detection_confidence,
            min_tracking_confidence=min_tracking_confidence,
        )

    def close(self) -> None:
        self._face_mesh.close()

    def process_frame(self, frame: np.ndarray) -> FaceMetrics | None:
        image_h, image_w, _ = frame.shape
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results = self._face_mesh.process(rgb)
        if not results.multi_face_landmarks:
            return None

        landmarks = results.multi_face_landmarks[0]
        ear = self._get_ear(landmarks, image_w, image_h)
        pitch, yaw, roll = self._get_head_pose(landmarks, image_w, image_h)
        return FaceMetrics(ear=ear, pitch=pitch, yaw=yaw, roll=roll)

    @staticmethod
    def _distance(p1: list[float], p2: list[float]) -> float:
        return float(np.linalg.norm(np.array(p1) - np.array(p2)))

    def _eye_aspect_ratio(
        self,
        landmarks: mp.framework.formats.landmark_pb2.NormalizedLandmarkList,
        eye_indices: list[int],
        image_w: int,
        image_h: int,
    ) -> float:
        points: list[list[float]] = []
        for idx in eye_indices:
            lm = landmarks.landmark[idx]
            points.append([lm.x * image_w, lm.y * image_h])

        vertical_1 = self._distance(points[1], points[5])
        vertical_2 = self._distance(points[2], points[4])
        horizontal = self._distance(points[0], points[3])

        if horizontal == 0:
            return 0.0
        return (vertical_1 + vertical_2) / (2.0 * horizontal)

    def _get_ear(
        self,
        landmarks: mp.framework.formats.landmark_pb2.NormalizedLandmarkList,
        image_w: int,
        image_h: int,
    ) -> float:
        left_ear = self._eye_aspect_ratio(landmarks, LEFT_EYE, image_w, image_h)
        right_ear = self._eye_aspect_ratio(landmarks, RIGHT_EYE, image_w, image_h)
        return (left_ear + right_ear) / 2.0

    def _get_head_pose(
        self,
        landmarks: mp.framework.formats.landmark_pb2.NormalizedLandmarkList,
        image_w: int,
        image_h: int,
    ) -> tuple[float, float, float]:
        face_2d: list[list[float]] = []

        # Lấy 6 điểm 2D từ khuôn mặt thực tế
        for idx in HEAD_POSE_POINTS:
            lm = landmarks.landmark[idx]
            x, y = lm.x * image_w, lm.y * image_h
            face_2d.append([x, y])

        face_2d_arr = np.array(face_2d, dtype=np.float64)

        face_3d_arr = np.array(
            [
                [0.0, 0.0, 0.0],             # Mũi (Tâm)
                [0.0, 330.0, -65.0],         # Cằm (Nằm dưới mũi -> Y dương)
                [-225.0, -170.0, -135.0],    # Đuôi mắt trái (Nằm trên mũi -> Y âm)
                [225.0, -170.0, -135.0],     # Đuôi mắt phải (Nằm trên mũi -> Y âm)
                [-150.0, 150.0, -125.0],     # Mép môi trái (Nằm dưới mũi -> Y dương)
                [150.0, 150.0, -125.0],      # Mép môi phải (Nằm dưới mũi -> Y dương)
            ],
            dtype=np.float64,
        )

        focal_length = float(image_w)
        cam_matrix = np.array(
            [
                [focal_length, 0, image_w / 2],
                [0, focal_length, image_h / 2],
                [0, 0, 1],
            ],
            dtype=np.float64,
        )
        dist_coeffs = np.zeros((4, 1), dtype=np.float64)

        success, rot_vec, _ = cv2.solvePnP(
            face_3d_arr,
            face_2d_arr,
            cam_matrix,
            dist_coeffs,
            flags=cv2.SOLVEPNP_ITERATIVE,
        )
        
        if not success:
            return 0.0, 0.0, 0.0

        rot_mat, _ = cv2.Rodrigues(rot_vec)
        angles, _, _, _, _, _ = cv2.RQDecomp3x3(rot_mat)

        # FIX 2: Loại bỏ * 360. OpenCV đã trả về dạng độ (Degrees).
        # Đảo dấu Yaw để thuận logic: Dương = Quay phải, Âm = Quay trái
        pitch = float(angles[0])
        yaw = float(-angles[1]) 
        roll = float(angles[2])
        
        return pitch, yaw, roll