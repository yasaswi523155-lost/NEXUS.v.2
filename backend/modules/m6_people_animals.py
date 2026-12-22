import importlib.util


def module_status(model_path: str | None = None) -> dict:
    cv2_available = importlib.util.find_spec("cv2") is not None
    if not cv2_available:
        return {"status": "NOT CONFIGURED", "reason": "OpenCV is not installed.", "detections": []}
    if not model_path:
        return {"status": "NOT CONFIGURED", "reason": "No object detection model path configured.", "detections": []}
    return {"status": "MODEL CONFIGURED", "reason": "Camera preview is not started.", "detections": []}
