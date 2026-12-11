
import cv2
import json
import time

from pathlib import Path
from collections import Counter

from ai_engine.video.video_reader import VideoReader
from ai_engine.detection.detector import ObjectDetector


# Project paths
PROJECT_ROOT = Path(__file__).resolve().parent.parent

VIDEO_PATH = PROJECT_ROOT / "sample_videos" / "sample_cctv.mp4"
OUTPUT_DIR = PROJECT_ROOT / "outputs"

OUTPUT_DIR.mkdir(exist_ok=True)

JSON_PATH = OUTPUT_DIR / "detections.json"
VIDEO_OUTPUT_PATH = OUTPUT_DIR / "annotated_video.mp4"

FRAME_STRIDE = 5


def main():

    print("\n========== FULL VIDEO YOLO TEST ==========\n")

    # 1. Load YOLO
    detector = ObjectDetector(
        model_path="yolo11n.pt",
        confidence_threshold=0.35,
        image_size=640
    )

    all_results = []
    class_counts = Counter()

    processed_frames = 0
    total_inference_time = 0.0

    writer = None

    try:

        # 2. Open video
        with VideoReader(
            video_path=str(VIDEO_PATH),
            target_width=854,
            target_height=480,
            frame_stride=FRAME_STRIDE
        ) as video:

            metadata = video.get_metadata()

            output_fps = metadata["fps"] / FRAME_STRIDE

            print("\nOriginal video metadata:")
            print(metadata)

            print(f"\nFrame stride: {FRAME_STRIDE}")
            print(f"Output FPS: {output_fps:.2f}")

            # 3. Process selected frames
            for item in video.frames():

                frame = item["frame"]

                frame_index = item["frame_index"]
                timestamp = item["timestamp_seconds"]

                start_time = time.perf_counter()

                detections = detector.detect(frame)

                inference_time = (
                    time.perf_counter() - start_time
                )

                total_inference_time += inference_time
                processed_frames += 1

                # 4. Prepare annotation
                annotated_frame = frame.copy()

                for detection in detections:

                    x1, y1, x2, y2 = map(
                        int, detection["bbox"]
                    )

                    class_name = detection["class_name"]
                    confidence = detection["confidence"]

                    class_counts[class_name] += 1

                    label = (
                        f"{class_name} {confidence:.2f}"
                    )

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

                # 5. Initialize video writer once
                if writer is None:

                    height, width = annotated_frame.shape[:2]

                    fourcc = cv2.VideoWriter_fourcc(
                        *"mp4v"
                    )

                    writer = cv2.VideoWriter(
                        str(VIDEO_OUTPUT_PATH),
                        fourcc,
                        output_fps,
                        (width, height)
                    )

                    if not writer.isOpened():
                        raise RuntimeError(
                            "Could not create output video"
                        )

                writer.write(annotated_frame)

                # 6. Store structured detections
                all_results.append({
                    "frame_index": frame_index,
                    "timestamp_seconds": round(
                        timestamp, 3
                    ),
                    "detections": detections
                })

                if processed_frames % 10 == 0:
                    print(
                        f"Processed: {processed_frames} "
                        f"| Frame: {frame_index} "
                        f"| Detections: {len(detections)} "
                        f"| Inference: {inference_time:.2f}s"
                    )

        # 7. Save JSON
        with open(
            JSON_PATH,
            "w",
            encoding="utf-8"
        ) as file:

            json.dump(
                all_results,
                file,
                indent=4
            )

        # 8. Performance summary
        average_time = (
            total_inference_time / processed_frames
            if processed_frames else 0
        )

        total_detections = sum(class_counts.values())

        print("\n========== PERFORMANCE SUMMARY ==========")

        print("Frames processed:", processed_frames)

        print("Total detections:", total_detections)

        print("Class counts:", dict(class_counts))

        print(
            "Total inference time:",
            round(total_inference_time, 2),
            "seconds"
        )

        print(
            "Average inference time per frame:",
            round(average_time, 3),
            "seconds"
        )

        print(
            "Inference FPS:",
            round(1 / average_time, 2)
            if average_time > 0 else 0
        )

        print("\nJSON saved:", JSON_PATH)
        print("Video saved:", VIDEO_OUTPUT_PATH)

        print("\n========== TEST COMPLETED ==========\n")

    finally:

        if writer is not None:
            writer.release()


if __name__ == "__main__":
    main()
