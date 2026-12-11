
from ultralytics import YOLO
import numpy as np


class ObjectDetector:
    """
    Pretrained YOLO object detector.

    Runs inference on CPU and returns structured detections.
    """

    # COCO class IDs
    TARGET_CLASSES = {
        0: "person",
        2: "car",
        3: "motorcycle",
        5: "bus",
        7: "truck"
    }

    def __init__(
        self,
        model_path: str = "yolo11n.pt",
        confidence_threshold: float = 0.35,
        image_size: int = 640
    ):
        if not 0 < confidence_threshold <= 1:
            raise ValueError(
                "Confidence threshold must be between 0 and 1"
            )

        self.confidence_threshold = confidence_threshold
        self.image_size = image_size

        print(f"Loading model: {model_path}")

        self.model = YOLO(model_path)

        print("YOLO model loaded successfully.")

    def detect(self, frame: np.ndarray) -> list[dict]:
        """
        Detect selected objects in one image frame.
        """

        if not isinstance(frame, np.ndarray):
            raise TypeError("Frame must be a NumPy array")

        if frame.size == 0:
            raise ValueError("Frame is empty")

        results = self.model.predict(
            source=frame,
            device="cpu",
            imgsz=self.image_size,
            conf=self.confidence_threshold,
            classes=list(self.TARGET_CLASSES.keys()),
            verbose=False
        )

        detections = []

        for result in results:

            boxes = result.boxes

            if boxes is None:
                continue

            for box in boxes:

                xyxy = box.xyxy[0].tolist()

                class_id = int(box.cls[0].item())
                confidence = float(box.conf[0].item())

                detections.append({
                    "class_id": class_id,
                    "class_name": self.TARGET_CLASSES[class_id],
                    "confidence": confidence,
                    "bbox": [
                        round(float(coordinate), 2)
                        for coordinate in xyxy
                    ]
                })

        return detections
