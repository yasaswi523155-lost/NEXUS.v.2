def vehicle_status(model_path: str | None = None) -> dict:
    if not model_path:
        return {
            "status": "NOT_CONFIGURED",
            "detections": [],
            "model": None,
            "confidence_supported": False,
        }
    return {
        "status": "MODEL_CONFIGURED",
        "detections": [],
        "model": model_path,
        "confidence_supported": True,
    }
