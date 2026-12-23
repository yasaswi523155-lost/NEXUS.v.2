def people_animals_status(model_path: str | None = None) -> dict:
    if not model_path:
        return {
            "status": "NOT_CONFIGURED",
            "supported_classes": ["person", "dog", "cat"],
            "detections": [],
            "identity_tracking": False,
        }
    return {
        "status": "MODEL_CONFIGURED",
        "supported_classes": ["person", "dog", "cat"],
        "detections": [],
        "identity_tracking": False,
    }
