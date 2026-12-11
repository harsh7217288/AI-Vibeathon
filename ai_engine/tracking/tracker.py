
from ultralytics import YOLO
import numpy as np


class ObjectTracker:

    TARGET_CLASSES = [0, 2, 3, 5, 7]

    def __init__(
        self,
        model_path="yolo11n.pt",
        confidence_threshold=0.1,
        image_size=640
    ):
        self.model = YOLO(model_path)
        self.confidence_threshold = confidence_threshold
        self.image_size = image_size

    def track(self, frame: np.ndarray) -> list[dict]:

        if not isinstance(frame, np.ndarray):
            raise TypeError("Frame must be a NumPy array")

        if frame.size == 0:
            raise ValueError("Frame is empty")

        results = self.model.track(
            source=frame,
            persist=True,
            tracker="bytetrack.yaml",
            device="cpu",
            imgsz=self.image_size,
            conf=self.confidence_threshold,
            classes=self.TARGET_CLASSES,
            verbose=False
        )

        output = []

        for result in results:

            boxes = result.boxes

            if boxes is None or len(boxes) == 0:
                continue

            if boxes.id is None:
                continue

            for box, track_id in zip(boxes, boxes.id):

                class_id = int(box.cls.item())

                output.append({
                    "track_id": int(track_id.item()),
                    "class_id": class_id,
                    "class_name": result.names[class_id],
                    "confidence": float(box.conf.item()),
                    "bbox": [
                        float(value)
                        for value in box.xyxy[0].tolist()
                    ]
                })

        return output
