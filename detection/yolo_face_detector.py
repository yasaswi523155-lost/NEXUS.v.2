import logging
import os
from pathlib import Path


logger = logging.getLogger(__name__)
FACE_CLASS_NAMES = {"face", "faces"}


class YOLOFaceDetector:
    """Optional local-only YOLO face detector; it does not identify people."""

    def __init__(self, model_path: str | None = None) -> None:
        configured_path = (
            model_path
            if model_path is not None
            else os.environ.get("NEXUS_YOLO_FACE_MODEL")
        )
        self.model_path = Path(configured_path).expanduser() if configured_path else None
        self.model = None
        self._status = "NOT_CONFIGURED"
        self._error = None
        self._face_class_ids: set[int] = set()
        if self.model_path is not None:
            self._load()

    def _load(self) -> None:
        if self.model_path is None or not self.model_path.is_file():
            self._status = "MODEL_FILE_NOT_FOUND"
            self._error = "Set NEXUS_YOLO_FACE_MODEL to an existing local YOLO face model."
            return
        try:
            from ultralytics import YOLO

            model = YOLO(str(self.model_path))
        except ImportError as error:
            self._status = "DEPENDENCY_NOT_INSTALLED"
            self._error = "Install the optional ultralytics package to use YOLO face detection."
            return
        except Exception as error:
            logger.exception("Could not load configured local YOLO face model")
            self._status = "MODEL_LOAD_ERROR"
            self._error = f"Model load failed: {type(error).__name__}."
            return

        names = model.names
        if isinstance(names, dict):
            self._face_class_ids = {
                int(class_id)
                for class_id, name in names.items()
                if str(name).strip().lower() in FACE_CLASS_NAMES
            }
        elif isinstance(names, (list, tuple)):
            self._face_class_ids = {
                class_id
                for class_id, name in enumerate(names)
                if str(name).strip().lower() in FACE_CLASS_NAMES
            }
        if not self._face_class_ids:
            self._status = "INVALID_MODEL"
            self._error = "Configured model has no class named 'face'; use a face-detection model."
            return
        self.model = model
        self._status = "READY"

    def detect(self, frame) -> dict:
        if self.model is None:
            return {
                "status": self._status,
                "face_count": None,
                "confidence": None,
                "error": self._error,
            }
        try:
            results = self.model.predict(frame, conf=0.5, verbose=False, device="cpu")
            boxes = results[0].boxes
            class_ids = boxes.cls.tolist()
            confidences = boxes.conf.tolist()
            face_confidences = [
                float(confidence)
                for class_id, confidence in zip(class_ids, confidences)
                if int(class_id) in self._face_class_ids
            ]
            return {
                "status": "READY",
                "face_count": len(face_confidences),
                "confidence": max(face_confidences) if face_confidences else None,
                "error": None,
            }
        except Exception as error:
            logger.exception("Local YOLO face inference failed")
            self._status = "INFERENCE_ERROR"
            self._error = f"Face detection failed: {type(error).__name__}."
            return {
                "status": self._status,
                "face_count": None,
                "confidence": None,
                "error": self._error,
            }

    def close(self) -> None:
        self.model = None
