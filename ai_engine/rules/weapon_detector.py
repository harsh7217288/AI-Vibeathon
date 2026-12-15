"""
Weapon-like object candidate detection with a specialised YOLO model.

A detection only becomes an event after it has been seen several times in
about the same place. Events are candidates that need human verification.
"""

from collections import deque

from ai_engine.rules.geometry import box_center, box_iou


class WeaponDetectionModule:

    # Tells the pipeline to pass the frame to process().
    requires_frame = True

    def __init__(
        self,
        model=None,
        classes=("knife", "pistol", "rifle"),
        confidence_threshold=0.5,
        image_size=640,
        inference_interval_seconds=0.5,
        confirmation_frames=3,
        confirmation_window_seconds=3.0,
        match_iou=0.3,
        match_distance=1.0,
        clear_seconds=5.0,
    ):
        """
        Args:
            model: loaded Ultralytics detection model (None only to
                validate settings).
            match_distance: largest movement between two sightings of one
                object, in multiples of its box diagonal.
            clear_seconds: a candidate unseen for this long is forgotten,
                after which it may raise a new event.
        """
        if not classes:
            raise ValueError("classes cannot be empty")

        if not 0 < confidence_threshold <= 1:
            raise ValueError("confidence_threshold must be between 0 and 1")

        if image_size < 32:
            raise ValueError("image_size must be at least 32")

        if confirmation_frames < 1:
            raise ValueError("confirmation_frames must be at least 1")

        if confirmation_window_seconds <= 0 or clear_seconds <= 0:
            raise ValueError("Window and clear times must be positive")

        if inference_interval_seconds < 0 or match_distance < 0:
            raise ValueError("Interval and distance cannot be negative")

        needed = (confirmation_frames - 1) * inference_interval_seconds

        if needed > confirmation_window_seconds:
            raise ValueError(
                "confirmation_window_seconds is too short for "
                "confirmation_frames at this inference interval"
            )

        self.model = model
        self.classes = tuple(str(name).lower() for name in classes)
        self.confidence_threshold = confidence_threshold
        self.image_size = image_size
        self.inference_interval_seconds = inference_interval_seconds
        self.confirmation_frames = confirmation_frames
        self.confirmation_window_seconds = confirmation_window_seconds
        self.match_iou = match_iou
        self.match_distance = match_distance
        self.clear_seconds = clear_seconds

        self.class_ids = (
            self.resolve_class_ids(model, self.classes)
            if model is not None else []
        )
        self.candidates = []
        self.last_inference = None
        self.visible = []

    @staticmethod
    def resolve_class_ids(model, classes):
        """Map requested class names to the model's own class IDs."""
        if getattr(model, "task", "detect") != "detect":
            raise ValueError("The weapon model must be a detection model")

        available = {
            str(name).lower(): class_id
            for class_id, name in model.names.items()
        }
        missing = [name for name in classes if name not in available]

        if missing:
            raise ValueError(
                f"Weapon model has no classes {missing}; "
                f"it provides {sorted(available)}"
            )

        return [available[name] for name in classes]

    def _detect(self, frame):
        results = self.model.predict(
            source=frame,
            device="cpu",
            imgsz=self.image_size,
            conf=self.confidence_threshold,
            classes=self.class_ids,
            verbose=False,
        )
        detections = []

        for result in results:
            for box in (result.boxes if result.boxes is not None else []):
                class_id = int(box.cls.item())
                confidence = float(box.conf.item())

                if (
                    class_id not in self.class_ids
                    or confidence < self.confidence_threshold
                ):
                    continue

                detections.append({
                    "class_name": str(result.names[class_id]).lower(),
                    "confidence": confidence,
                    "bbox": [float(v) for v in box.xyxy[0].tolist()],
                })

        return sorted(detections, key=lambda d: -d["confidence"])

    def _match(self, detection, used):
        """Find the unused candidate that this detection continues."""
        x1, y1, x2, y2 = detection["bbox"]
        limit = self.match_distance * ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5
        cx, cy = box_center(detection["bbox"])
        best, best_score = None, None

        for candidate in self.candidates:
            if (
                id(candidate) in used
                or candidate["class_name"] != detection["class_name"]
            ):
                continue

            ox, oy = box_center(candidate["bbox"])
            distance = ((cx - ox) ** 2 + (cy - oy) ** 2) ** 0.5
            iou = box_iou(detection["bbox"], candidate["bbox"])

            if iou < self.match_iou and distance > limit:
                continue

            score = (iou, -distance)

            if best_score is None or score > best_score:
                best, best_score = candidate, score

        return best

    @staticmethod
    def _nearby_person(point, tracks):
        """Track ID of the closest person whose widened box holds point."""
        x, y = point
        found = []

        for obj in tracks:
            if obj["class_name"] != "person":
                continue

            x1, y1, x2, y2 = obj["bbox"]
            margin = 0.25 * (x2 - x1)

            if x1 - margin <= x <= x2 + margin and y1 <= y <= y2:
                cx, cy = box_center(obj["bbox"])
                found.append(((x - cx) ** 2 + (y - cy) ** 2, obj["track_id"]))

        return min(found)[1] if found else None

    def process(self, tracks, timestamp_seconds, frame=None):
        if frame is None or self.model is None:
            raise ValueError("WeaponDetectionModule needs a model and frames")

        self.candidates = [
            c for c in self.candidates
            if timestamp_seconds - c["last_seen"] <= self.clear_seconds
        ]

        if (
            self.last_inference is not None
            and timestamp_seconds - self.last_inference
            < self.inference_interval_seconds - 1e-9
        ):
            return []

        self.last_inference = timestamp_seconds
        self.visible = self._detect(frame)
        events, used = [], set()

        for detection in self.visible:
            candidate = self._match(detection, used)

            if candidate is None:
                candidate = {
                    "class_name": detection["class_name"],
                    "hits": deque(),
                    "event_emitted": False,
                }
                self.candidates.append(candidate)

            used.add(id(candidate))
            candidate["bbox"] = detection["bbox"]
            candidate["last_seen"] = timestamp_seconds
            hits = candidate["hits"]
            hits.append(timestamp_seconds)

            while (
                timestamp_seconds - hits[0]
                > self.confirmation_window_seconds + 1e-9
            ):
                hits.popleft()

            if (
                candidate["event_emitted"]
                or len(hits) < self.confirmation_frames
            ):
                continue

            candidate["event_emitted"] = True
            point = box_center(detection["bbox"])
            events.append({
                "event_type": "weapon_detected",
                "timestamp_seconds": timestamp_seconds,
                "weapon_class": detection["class_name"],
                "confidence": round(detection["confidence"], 4),
                "bbox": [round(v, 2) for v in detection["bbox"]],
                "confirmations": len(hits),
                "nearby_person_track_id": self._nearby_person(point, tracks),
                "verification_status": "candidate_requires_human_review",
                "reference_point": point,
            })

        return events
