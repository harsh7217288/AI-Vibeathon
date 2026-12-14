"""
Hand-movement analysis from YOLO pose keypoints of tracked people.

Wrist motion is measured relative to the shoulders (so walking does not
count) and in body heights per second (so image scale does not matter).

The events describe movement only. They do not establish violence or intent.
"""

from collections import deque
from statistics import median

from ai_engine.rules.geometry import box_center, box_iou


# COCO keypoint indices: (shoulder, elbow, wrist).
ARMS = {"left": (5, 7, 9), "right": (6, 8, 10)}


def _distance(a, b):
    return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5


class HandMovementDetector:

    # Tells the pipeline to pass the frame to process().
    requires_frame = True

    def __init__(
        self,
        model=None,
        pose_confidence_threshold=0.25,
        keypoint_confidence_threshold=0.5,
        image_size=640,
        inference_interval_seconds=0.0,
        min_match_iou=0.3,
        ambiguity_margin=0.1,
        movement_history_duration=2.0,
        max_gap_seconds=0.6,
        rapid_movement_threshold=1.5,
        minimum_confirmation_frames=3,
        confirmation_window_seconds=1.5,
        repetition_threshold=4,
        repetition_speed=0.8,
        strike_speed=1.8,
        fighting_pattern_threshold=2,
        fighting_window_seconds=3.0,
        require_nearby_person=True,
        proximity_distance=0.8,
        cooldown_seconds=5.0,
        track_timeout_seconds=3.0,
    ):
        """
        Speeds are in body heights per second.

        Args:
            repetition_threshold: wrist direction reversals within the
                history that count as repetitive movement.
            fighting_pattern_threshold: strike-like arm extensions within
                fighting_window_seconds.
            proximity_distance: how close (in body heights, horizontally)
                another person must be for a fighting candidate.
        """
        if not 0 < pose_confidence_threshold <= 1:
            raise ValueError("pose_confidence_threshold must be in (0, 1]")

        if not 0 <= keypoint_confidence_threshold <= 1:
            raise ValueError("keypoint_confidence_threshold must be in [0, 1]")

        if min(rapid_movement_threshold, repetition_speed, strike_speed) <= 0:
            raise ValueError("Speed thresholds must be positive")

        if min(
            minimum_confirmation_frames,
            repetition_threshold,
            fighting_pattern_threshold,
        ) < 1:
            raise ValueError("Confirmation counts must be at least 1")

        if min(
            movement_history_duration,
            max_gap_seconds,
            confirmation_window_seconds,
            fighting_window_seconds,
            track_timeout_seconds,
        ) <= 0:
            raise ValueError("Durations must be positive")

        if inference_interval_seconds < 0 or cooldown_seconds < 0:
            raise ValueError("Interval and cooldown cannot be negative")

        if inference_interval_seconds >= max_gap_seconds:
            raise ValueError(
                "inference_interval_seconds must be below max_gap_seconds"
            )

        if model is not None and getattr(model, "task", "pose") != "pose":
            raise ValueError("The hand movement model must be a pose model")

        self.model = model
        self.pose_confidence_threshold = pose_confidence_threshold
        self.keypoint_confidence_threshold = keypoint_confidence_threshold
        self.image_size = image_size
        self.inference_interval_seconds = inference_interval_seconds
        self.min_match_iou = min_match_iou
        self.ambiguity_margin = ambiguity_margin
        self.movement_history_duration = movement_history_duration
        self.max_gap_seconds = max_gap_seconds
        self.rapid_movement_threshold = rapid_movement_threshold
        self.minimum_confirmation_frames = minimum_confirmation_frames
        self.confirmation_window_seconds = confirmation_window_seconds
        self.repetition_threshold = repetition_threshold
        self.repetition_speed = repetition_speed
        self.strike_speed = strike_speed
        self.fighting_pattern_threshold = fighting_pattern_threshold
        self.fighting_window_seconds = fighting_window_seconds
        self.require_nearby_person = require_nearby_person
        self.proximity_distance = proximity_distance
        self.cooldown_seconds = cooldown_seconds
        self.track_timeout_seconds = track_timeout_seconds

        self.track_states = {}
        self.last_inference = None

    def _extract_poses(self, frame):
        """Return [(bbox, [(x, y, confidence) * 17])] for one frame."""
        results = self.model.predict(
            source=frame,
            device="cpu",
            imgsz=self.image_size,
            conf=self.pose_confidence_threshold,
            verbose=False,
        )
        poses = []

        for result in results:
            if result.boxes is None or result.keypoints is None:
                continue

            boxes = result.boxes.xyxy.tolist()
            keypoints = result.keypoints.data.tolist()
            poses.extend(zip(boxes, keypoints))

        return poses

    def associate(self, poses, people):
        """
        Give each pose the ID of an existing person track, one to one.

        A pose that overlaps two tracks almost equally is skipped rather
        than risk assigning it to the wrong person.
        """
        options = []

        for index, (box, _) in enumerate(poses):
            scores = sorted(
                (
                    (box_iou(box, person["bbox"]), person["track_id"])
                    for person in people
                ),
                reverse=True,
            )

            if not scores or scores[0][0] < self.min_match_iou:
                continue

            if (
                len(scores) > 1
                and scores[0][0] - scores[1][0] < self.ambiguity_margin
            ):
                continue

            options.append((scores[0][0], index, scores[0][1]))

        matches = {}

        for _, index, track_id in sorted(options, reverse=True):
            if track_id not in matches:
                matches[track_id] = poses[index][1]

        return matches

    def _new_state(self):
        return {
            "heights": deque(maxlen=30),
            "arms": {
                side: {"samples": deque(maxlen=120), "extended": False}
                for side in ARMS
            },
            "fast": deque(),
            "strikes": deque(),
            "last_active": {},
        }

    def _measure_arm(self, arm, side, keypoints, height, timestamp):
        """
        Add one observation of one arm.

        Returns the new sample, or None if shoulders or wrist are unreliable.
        """
        threshold = self.keypoint_confidence_threshold
        shoulder, elbow, wrist = (keypoints[i] for i in ARMS[side])
        shoulders = (keypoints[5], keypoints[6])

        if wrist[2] < threshold or any(s[2] < threshold for s in shoulders):
            return None

        origin = [(shoulders[0][i] + shoulders[1][i]) / 2 for i in (0, 1)]
        sample = {
            "time": timestamp,
            "position": (
                (wrist[0] - origin[0]) / height,
                (wrist[1] - origin[1]) / height,
            ),
            "reach": _distance(wrist, shoulder) / height,
            "straightness": None,
            "velocity": None,
            "speed": 0.0,
            "acceleration": 0.0,
        }

        if elbow[2] >= threshold:
            length = _distance(shoulder, elbow) + _distance(elbow, wrist)

            if length > 0:
                sample["straightness"] = _distance(wrist, shoulder) / length

        samples = arm["samples"]

        if samples:
            previous = samples[-1]
            elapsed = timestamp - previous["time"]

            if 0 < elapsed <= self.max_gap_seconds:
                velocity = tuple(
                    (sample["position"][i] - previous["position"][i]) / elapsed
                    for i in (0, 1)
                )
                sample["velocity"] = velocity
                sample["speed"] = _distance(velocity, (0, 0))

                if previous["velocity"] is not None:
                    sample["acceleration"] = _distance(
                        velocity, previous["velocity"]
                    ) / elapsed

        samples.append(sample)

        while timestamp - samples[0]["time"] > self.movement_history_duration:
            samples.popleft()

        return sample

    def _is_strike(self, arm, sample):
        """A fast extension of the arm into a nearly straight position."""
        samples = arm["samples"]

        if sample["straightness"] is None or len(samples) < 2:
            return False

        # The arm must bend again before another strike is counted.
        if sample["straightness"] < 0.75:
            arm["extended"] = False

        previous = samples[-2]

        if (
            arm["extended"]
            or sample["speed"] < self.strike_speed
            or previous["straightness"] is None
            or sample["straightness"] < 0.85
            or sample["straightness"] - previous["straightness"] < 0.15
            or sample["reach"] - previous["reach"] < 0.05
        ):
            return False

        arm["extended"] = True
        return True

    def _reversals(self, samples):
        count, last = 0, None

        for sample in samples:
            if sample["speed"] < self.repetition_speed:
                continue

            velocity = sample["velocity"]

            if last is not None and (
                velocity[0] * last[0] + velocity[1] * last[1]
            ) < 0:
                count += 1

            last = velocity

        return count

    def _person_nearby(self, person, people):
        x, y = box_center(person["bbox"])
        height = person["bbox"][3] - person["bbox"][1]

        for other in people:
            if other["track_id"] == person["track_id"]:
                continue

            ox, oy = box_center(other["bbox"])

            if (
                abs(ox - x) <= self.proximity_distance * height
                and abs(oy - y) <= 0.5 * height
            ):
                return other["track_id"]

        return None

    def _rising_edge(self, state, name, active, timestamp):
        """True once per episode; re-arms after a quiet cooldown."""
        if not active:
            return False

        last = state["last_active"].get(name)
        state["last_active"][name] = timestamp

        return last is None or timestamp - last > self.cooldown_seconds

    def process(self, tracks, timestamp_seconds, frame=None):
        if frame is None or self.model is None:
            raise ValueError("HandMovementDetector needs a model and frames")

        self.track_states = {
            track_id: state
            for track_id, state in self.track_states.items()
            if timestamp_seconds - state["last_seen"]
            <= self.track_timeout_seconds
        }
        people = [t for t in tracks if t["class_name"] == "person"]

        if not people or (
            self.last_inference is not None
            and timestamp_seconds - self.last_inference
            < self.inference_interval_seconds - 1e-9
        ):
            return []

        self.last_inference = timestamp_seconds
        matches = self.associate(self._extract_poses(frame), people)
        events = []

        for person in people:
            track_id = person["track_id"]

            if track_id not in matches:
                continue

            state = self.track_states.get(track_id)

            if state is None:
                state = self.track_states[track_id] = self._new_state()

            state["last_seen"] = timestamp_seconds
            events.extend(self._analyse(
                state, person, matches[track_id], people, timestamp_seconds
            ))

        return events

    def _analyse(self, state, person, keypoints, people, timestamp):
        x1, y1, x2, y2 = person["bbox"]
        state["heights"].append(max(y2 - y1, 1.0))
        height = median(state["heights"])
        peak_speed, peak_acceleration, reversals = 0.0, 0.0, 0

        for side, arm in state["arms"].items():
            sample = self._measure_arm(arm, side, keypoints, height, timestamp)

            if sample is None:
                continue

            peak_speed = max(peak_speed, sample["speed"])
            peak_acceleration = max(
                peak_acceleration, sample["acceleration"]
            )
            reversals = max(reversals, self._reversals(arm["samples"]))

            if self._is_strike(arm, sample):
                state["strikes"].append(timestamp)

        fast, strikes = state["fast"], state["strikes"]

        if peak_speed >= self.rapid_movement_threshold:
            fast.append(timestamp)

        while fast and timestamp - fast[0] > self.confirmation_window_seconds:
            fast.popleft()

        while strikes and timestamp - strikes[0] > self.fighting_window_seconds:
            strikes.popleft()

        other = self._person_nearby(person, people)
        fighting = len(strikes) >= self.fighting_pattern_threshold and (
            other is not None or not self.require_nearby_person
        )
        rapid = len(fast) >= self.minimum_confirmation_frames
        repetitive = reversals >= self.repetition_threshold
        details = {
            "peak_wrist_speed": round(peak_speed, 3),
            "peak_wrist_acceleration": round(peak_acceleration, 3),
            "speed_unit": "body_heights_per_second",
            "verification_status": "candidate_requires_human_review",
        }
        base = {
            "track_id": person["track_id"],
            "timestamp_seconds": timestamp,
            "reference_point": box_center(person["bbox"]),
        }
        events = []

        if self._rising_edge(state, "fighting", fighting, timestamp):
            events.append({
                **base,
                **details,
                "event_type": "potential_fighting_motion",
                "strike_count": len(strikes),
                "nearby_person_track_id": other,
            })

        new_rapid = self._rising_edge(
            state, "rapid", rapid or repetitive, timestamp
        )

        # A fighting event on the same frame already covers this movement.
        if new_rapid and not events:
            events.append({
                **base,
                **details,
                "event_type": "rapid_hand_movement",
                "movement_pattern": "repetitive" if repetitive else "rapid",
                "direction_reversals": reversals,
            })

        return events
