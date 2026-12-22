
import cv2

from detection.alarm import AlarmController
from detection.calibration import EARCalibrator
from detection.drowsiness_detection import DrowsinessAnalyzer
from detection.eye_detection import EyeEARProcessor, calculate_ear
from detection.face_detection import MediaPipeFaceDetector


EAR_THRESHOLD = 0.21
DROWSY_SECONDS = 1.5
CALIBRATION_SECONDS = 3.0


def main() -> int:
    camera = cv2.VideoCapture(0)
    if not camera.isOpened():
        print("ERROR: Camera not detected.")
        return 1

    alarm = AlarmController()
    analyzer = DrowsinessAnalyzer(
        ear_threshold=EAR_THRESHOLD,
        drowsy_seconds=DROWSY_SECONDS,
    )
    ear_processor = EyeEARProcessor(smoothing_samples=5)
    calibrator = EARCalibrator(sample_count=30)

    print("NEXUS - Drowsiness Test Started")
    print("Look directly at the camera for calibration, then blink normally.")
    print("Press Q to quit.")

    with MediaPipeFaceDetector() as detector:
        try:
            while True:
                success, frame = camera.read()
                if not success:
                    print("Unable to read camera.")
                    break

                frame = cv2.flip(frame, 1)
                height, width = frame.shape[:2]
                landmarks = detector.process(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))

                ear = 0.0
                if landmarks:
                    left_ear, left_points = calculate_ear(
                        landmarks,
                        detector.LEFT_EYE,
                        width,
                        height,
                    )
                    right_ear, right_points = calculate_ear(
                        landmarks,
                        detector.RIGHT_EYE,
                        width,
                        height,
                    )
                    ear = ear_processor.smooth(left_ear, right_ear)
                    calibrated = analyzer.ear_threshold
                    if not calibrator.is_complete():
                        calibrator.add_open_ear_sample(ear)
                        threshold = calibrator.calculate_threshold()
                        analyzer.configure(ear_threshold=threshold)
                    else:
                        threshold = calibrator.calibrated_threshold()
                        if threshold is not None:
                            analyzer.configure(ear_threshold=threshold)

                    for point in left_points + right_points:
                        cv2.circle(frame, point, 2, (0, 255, 0), -1)

                result = analyzer.analyze(ear, landmarks is not None)
                status = result["status"]

                if status == "DROWSY":
                    color = (0, 0, 255)
                    alarm.start()
                elif status in {"WARNING", "POSSIBLE_DROWSINESS"}:
                    color = (0, 165, 255)
                else:
                    color = (0, 255, 0)
                    alarm.stop()

                if status == "FACE_NOT_DETECTED":
                    alarm.stop()
                    ear_processor.reset()

                cv2.putText(
                    frame,
                    f"EAR: {ear:.3f}",
                    (20, 40),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7,
                    (255, 255, 255),
                    2,
                )
                cv2.putText(
                    frame,
                    status,
                    (20, 85),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7,
                    color,
                    2,
                )
                cv2.putText(
                    frame,
                    f"Calibration: {calibrator.progress * 100:.0f}%"
                    if not calibrator.is_complete()
                    else "Calibrated",
                    (20, 125),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.55,
                    (255, 255, 255),
                    1,
                )

                cv2.imshow("NEXUS - Drowsiness Detection", frame)
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break
        finally:
            alarm.close()
            camera.release()
            cv2.destroyAllWindows()

    print("Camera test stopped.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())