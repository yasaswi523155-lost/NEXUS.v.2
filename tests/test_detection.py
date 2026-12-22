import unittest
from types import SimpleNamespace

import numpy as np

from detection.blink_detection import BlinkDetector
from detection.calibration import EARCalibrator
from detection.drowsiness_detection import DrowsinessAnalyzer
from detection.eye_detection import EyeEARProcessor
from detection.privacy_filter import (
    LEFT_EYE_CONTOUR,
    RIGHT_EYE_CONTOUR,
    blur_frame,
    eyes_only_preview,
)
from detection.yolo_face_detector import YOLOFaceDetector


class YOLOFaceDetectorTests(unittest.TestCase):
    def test_detector_reports_unconfigured_without_local_weights(self):
        detector = YOLOFaceDetector(model_path="")
        result = detector.detect(None)
        self.assertEqual(result["status"], "NOT_CONFIGURED")
        self.assertIsNone(result["face_count"])

    def test_detector_reports_missing_local_model(self):
        detector = YOLOFaceDetector(model_path="missing-yolo-face-model.pt")
        self.assertEqual(detector.detect(None)["status"], "MODEL_FILE_NOT_FOUND")


class EyeEARTests(unittest.TestCase):
    def test_smoothed_ear_uses_both_eyes(self):
        processor = EyeEARProcessor(smoothing_samples=3)
        first = processor.smooth(0.30, 0.30)
        second = processor.smooth(0.20, 0.20)
        self.assertEqual(first, 0.30)
        self.assertEqual(second, 0.25)

    def test_invalid_eye_value_is_smoothed_as_unknown(self):
        processor = EyeEARProcessor()
        self.assertEqual(processor.smooth(0.0, 0.30), 0.0)


class BlinkAndDrowsinessTests(unittest.TestCase):
    def test_normal_blink_is_classified_as_blink_not_drowsiness(self):
        analyzer = DrowsinessAnalyzer(
            ear_threshold=0.21,
            warning_seconds=0.8,
            drowsy_seconds=1.5,
        )
        closed = analyzer.analyze(0.12, True, now=10.0)
        open_result = analyzer.analyze(0.30, True, now=10.25)
        self.assertTrue(open_result["blink_detected"])
        self.assertEqual(closed["eye_status"], "CLOSED")
        self.assertEqual(open_result["status"], "NORMAL")

    def test_prolonged_closure_is_warning_then_drowsy(self):
        analyzer = DrowsinessAnalyzer(
            ear_threshold=0.21,
            warning_seconds=0.8,
            drowsy_seconds=1.5,
        )
        warning = analyzer.analyze(0.12, True, now=20.0)
        warning = analyzer.analyze(0.12, True, now=20.9)
        drowsy = analyzer.analyze(0.12, True, now=21.6)
        self.assertEqual(warning["status"], "WARNING")
        self.assertEqual(drowsy["status"], "DROWSY")

    def test_face_not_detected_after_consecutive_failures(self):
        analyzer = DrowsinessAnalyzer()
        analyzer.analyze(0.0, False, now=1.0)
        analyzer.analyze(0.0, False, now=1.1)
        result = analyzer.analyze(0.0, False, now=1.2)
        self.assertEqual(result["status"], "FACE_NOT_DETECTED")

    def test_blink_detector_rejects_too_short_or_too_long_closure(self):
        detector = BlinkDetector()
        detector.update(True, now=1.0)
        self.assertFalse(detector.update(False, now=1.02))
        detector.update(True, now=2.0)
        self.assertFalse(detector.update(False, now=3.1))


class CalibrationTests(unittest.TestCase):
    def test_calibration_returns_ratio_of_open_eye_baseline(self):
        calibrator = EARCalibrator(sample_count=3)
        calibrator.add_open_ear_sample(0.30)
        calibrator.add_open_ear_sample(0.31)
        calibrator.add_open_ear_sample(0.29)
        threshold = calibrator.calibrated_threshold()
        self.assertAlmostEqual(threshold, 0.216, places=3)


class PrivacyFilterTests(unittest.TestCase):
    def test_only_eye_regions_remain_unblurred_for_one_face(self):
        frame = np.indices((120, 160)).sum(axis=0).astype(np.uint8)
        frame = np.repeat(frame[:, :, None], 3, axis=2)
        landmarks = [SimpleNamespace(x=0.5, y=0.5) for _ in range(478)]
        for indices, center_x in ((LEFT_EYE_CONTOUR, 0.38), (RIGHT_EYE_CONTOUR, 0.62)):
            for offset, index in enumerate(indices):
                landmarks[index] = SimpleNamespace(
                    x=center_x + ((offset % 4) - 1.5) * 0.01,
                    y=0.45 + ((offset % 3) - 1) * 0.008,
                )

        preview = eyes_only_preview(frame, [landmarks])
        blurred = blur_frame(frame)
        unchanged = np.all(preview == frame, axis=2)
        self.assertTrue(np.any(unchanged))
        self.assertTrue(np.all(preview[~unchanged] == blurred[~unchanged]))

    def test_missing_or_multiple_faces_get_fully_blurred(self):
        frame = np.indices((120, 160)).sum(axis=0).astype(np.uint8)
        frame = np.repeat(frame[:, :, None], 3, axis=2)
        face = [SimpleNamespace(x=0.5, y=0.5) for _ in range(478)]

        self.assertTrue(np.array_equal(eyes_only_preview(frame), blur_frame(frame)))
        self.assertTrue(np.array_equal(
            eyes_only_preview(frame, [face, face]),
            blur_frame(frame),
        ))


if __name__ == "__main__":
    unittest.main()
