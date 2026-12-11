
import cv2
from pathlib import Path

from ai_engine.video.video_reader import VideoReader
from ai_engine.detection.detector import ObjectDetector


PROJECT_ROOT = Path(__file__).resolve().parent.parent

VIDEO_PATH = PROJECT_ROOT / "sample_videos" / "sample_cctv.mp4"
OUTPUT_PATH = PROJECT_ROOT / "outputs" / "yolo_first_detection.jpg"


def main():

    print("\n========== YOLO DETECTION TEST ==========\n")

    # 1. Load YOLO model
    detector = ObjectDetector(
        model_path="yolo11n.pt",
        confidence_threshold=0.35,
        image_size=640
    )

    # 2. Read one frame from video
    with VideoReader(str(VIDEO_PATH)) as video:

        frame_iterator = video.frames()
        first_frame = next(frame_iterator)

        frame = first_frame["frame"]

    print("\nFrame loaded successfully.")
    print("Frame shape:", frame.shape)

    # 3. Run YOLO inference
    print("\nRunning YOLO inference on CPU...")

    detections = detector.detect(frame)

    print(f"\nObjects detected: {len(detections)}")

    # 4. Display detection results
    annotated_frame = frame.copy()

    for detection in detections:

        x1, y1, x2, y2 = map(
            int, detection["bbox"]
        )

        label = (
            f'{detection["class_name"]} '
            f'{detection["confidence"]:.2f}'
        )

        print(detection)

        cv2.rectangle(
            annotated_frame,
            (x1, y1),
            (x2, y2),
            (0, 255, 0),
            2
        )

        cv2.putText(
            annotated_frame,
            label,
            (x1, max(y1 - 10, 15)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (0, 255, 0),
            2
        )

    # 5. Save annotated image
    success = cv2.imwrite(
        str(OUTPUT_PATH),
        annotated_frame
    )

    if not success:
        raise RuntimeError("Could not save annotated image")

    print("\nAnnotated image saved:", OUTPUT_PATH)

    print("\n========== TEST COMPLETED ==========\n")


if __name__ == "__main__":
    main()
