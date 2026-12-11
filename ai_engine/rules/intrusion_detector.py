
from datetime import datetime, timezone

from ai_engine.rules.zone import is_inside_zone


class IntrusionDetector:

    def __init__(
        self,
        restricted_zone,
        track_timeout_seconds=5.0
    ):

        self.restricted_zone = restricted_zone

        self.track_timeout_seconds = track_timeout_seconds

        self.track_states = {}
        self.last_seen = {}

    def process(self, tracks, timestamp_seconds):

        events = []

        # 1. Process currently visible tracks
        for obj in tracks:

            track_id = obj["track_id"]

            if obj["class_name"] != "person":
                continue

            x1, y1, x2, y2 = obj["bbox"]

            reference_point = (
                (x1 + x2) / 2,
                y2
            )

            current_state = is_inside_zone(
                reference_point,
                self.restricted_zone
            )

            previous_state = self.track_states.get(
                track_id,
                False
            )

            # 2. Generate event on outside -> inside
            if not previous_state and current_state:

                events.append({
                    "event_type": "restricted_zone_intrusion",
                    "track_id": track_id,
                    "timestamp_seconds": timestamp_seconds,
                    "reference_point": reference_point,
                    "detected_at": datetime.now(
                        timezone.utc
                    ).isoformat()
                })

            # 3. Update track information
            self.track_states[track_id] = current_state
            self.last_seen[track_id] = timestamp_seconds

        # 4. Remove expired track information
        expired_ids = []

        for track_id, last_seen_time in self.last_seen.items():

            elapsed = timestamp_seconds - last_seen_time

            if elapsed > self.track_timeout_seconds:
                expired_ids.append(track_id)

        for track_id in expired_ids:

            self.track_states.pop(track_id, None)
            self.last_seen.pop(track_id, None)

        return events
