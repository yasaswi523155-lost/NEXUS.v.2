import importlib.util


def module_status(model_path: str | None = None) -> dict:
    cv2_available = importlib.util.find_spec("cv2") is not None
    if not cv2_available:
        return {"status": "NOT CONFIGURED", "reason": "OpenCV is not installed.", "detections": []}
    if not model_path:
        return {"status": "NOT CONFIGURED", "reason": "No vehicle detection model path configured.", "detections": []}
    return {"status": "MODEL CONFIGURED", "reason": "Model loading and camera preview are not started.", "detections": []}
