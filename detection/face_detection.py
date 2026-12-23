from __future__ import annotations

from typing import Iterable

import mediapipe as mp


class MediaPipeFaceDetector:
    LEFT_EYE = (33, 160, 158, 133, 153, 144)
    RIGHT_EYE = (362, 385, 387, 263, 373, 380)

    def __init__(
        self,
        max_num_faces: int = 2,
        min_detection_confidence: float = 0.5,
        min_tracking_confidence: float = 0.5,
    ) -> None:
        self._mesh = mp.solutions.face_mesh.FaceMesh(
            static_image_mode=False,
            max_num_faces=max_num_faces,
            refine_landmarks=True,
            min_detection_confidence=min_detection_confidence,
            min_tracking_confidence=min_tracking_confidence,
        )

    def process(self, rgb_frame):
        faces = self.process_all(rgb_frame)
        if not faces:
            return None
        return faces[0]

    def process_all(self, rgb_frame):
        result = self._mesh.process(rgb_frame)
        if not result.multi_face_landmarks:
            return []
        return [face.landmark for face in result.multi_face_landmarks]

    def close(self) -> None:
        self._mesh.close()

    def eye_landmarks(
        self, landmarks: Iterable, width: int, height: int
    ) -> tuple[list[tuple[int, int]], list[tuple[int, int]]]:
        left = [
            (int(landmarks[index].x * width), int(landmarks[index].y * height))
            for index in self.LEFT_EYE
        ]
        right = [
            (int(landmarks[index].x * width), int(landmarks[index].y * height))
            for index in self.RIGHT_EYE
        ]
        return left, right

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        self.close()
