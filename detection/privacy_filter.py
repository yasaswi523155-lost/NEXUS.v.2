from __future__ import annotations

import cv2
import numpy as np


LEFT_EYE_CONTOUR = (33, 7, 163, 144, 145, 153, 154, 155, 133, 246, 161, 160, 159, 158, 157, 173)
RIGHT_EYE_CONTOUR = (263, 249, 390, 373, 374, 380, 381, 382, 362, 466, 388, 387, 386, 385, 384, 398)


def blur_frame(frame):
    height, width = frame.shape[:2]
    kernel = max(31, (min(height, width) // 5) | 1)
    return cv2.GaussianBlur(frame, (kernel, kernel), 0)


def eyes_only_preview(frame, faces=()):
    blurred = blur_frame(frame)
    try:
        faces = list(faces)
        if len(faces) != 1:
            return blurred
        height, width = frame.shape[:2]
        mask = np.zeros((height, width), dtype=np.uint8)
        landmarks = faces[0]
        for contour in (LEFT_EYE_CONTOUR, RIGHT_EYE_CONTOUR):
            points = np.array([
                (
                    max(0, min(width - 1, int(landmarks[index].x * width))),
                    max(0, min(height - 1, int(landmarks[index].y * height))),
                )
                for index in contour
            ], dtype=np.int32)
            hull = cv2.convexHull(points)
            padding = max(3, int(width * 0.008))
            cv2.fillConvexPoly(mask, hull, 255)
            kernel_size = padding * 2 + 1
            mask = cv2.dilate(
                mask,
                cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (kernel_size, kernel_size)),
            )
        return np.where(mask[:, :, None] > 0, frame, blurred)
    except Exception:
        return blur_frame(frame)
