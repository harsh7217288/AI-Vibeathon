from tkinter import NONE

import cv2
import numpy as np
import warnings

from pathlib import Path
from ultralytics import YOLO

from ai_engine.video.video_reader import VideoReader
from ai_engine.tracking.tracker import ObjectTracker

from ai_engine.rules.intrusion_detector import IntrusionDetector
from ai_engine.rules.line_crossing_detector import LineCrossingDetector
from ai_engine.rules.unattended_object_detector import UnattendedObjectDetector
from ai_engine.rules.loitering_detector import LoiteringDetector
from ai_engine.rules.wrong_way_detector import WrongWayDetector
from ai_engine.rules.crowd_density_detector import CrowdDensityDetector

from ai_engine.rules.weapon_detector import WeaponDetectionModule
from ai_engine.rules.hand_movement_detector import HandMovementDetector

from ai_engine.events.event_manager import EventManager


class VideoAnalysisPipeline:
    """
    Orchestrates video reading, object tracking, rule detection,
    event management and annotated video generation.

    Assumes one stable camera view per processing session.

    All rule detectors share the output of a single tracker call per
    sampled frame. The intrusion, line-crossing and unattended-object
    rules are enabled by default. The loitering, wrong-way and crowd
    rules are enabled when their configuration is supplied.

    Weapon detection and hand movement analysis are also enabled only
    when configured. They run their own models on the shared frame and
    tracks. If their weight file is missing or unreadable, that module is
    skipped with a warning and the other modules keep running.
    """

    
    alert_manager=NONE
    
    FEATURES = (
        "intrusion",
        "line_crossing",
        "unattended_object",
        "loitering",
        "wrong_way",
        "crowd",
        "weapon_detection",
        "hand_movement",
    )

    def __init__(
        self,
        normalized_zone=None,
        normalized_line=None,
        model_path="yolo11n.pt",
        frame_stride=5,
        target_width=854,
        target_height=480,
        confidence_threshold=0.1,
        loitering=None,
        wrong_way=None,
        crowd=None,
        enabled_features=None,
        weapon=None,
        hand_movement=None,
    ):
        """
        Args:
            loitering: dict with "zone" plus optional LoiteringDetector
                settings.
            wrong_way: dict with "allowed_direction" plus optional "zone"
                and WrongWayDetector settings.
            crowd: dict with "zone" plus optional CrowdDensityDetector
                settings.
            weapon: dict with "model_path" (specialised weapon weights)
                plus optional WeaponDetectionModule settings.
            hand_movement: dict with optional "pose_model_path" (default
                "yolo11n-pose.pt") and HandMovementDetector settings.
            enabled_features: dict of feature name to bool, overriding
                the defaults.
        """
        overrides = dict(enabled_features or {})
        unknown = set(overrides) - set(self.FEATURES)

        if unknown:
            raise ValueError(f"Unknown features: {sorted(unknown)}")

        self.enabled_features = {
            "intrusion": True,
            "line_crossing": True,
            "unattended_object": True,
            "loitering": loitering is not None,
            "wrong_way": wrong_way is not None,
            "crowd": crowd is not None,
            **overrides,
        }

        # The new keys appear only when used, so reports produced from
        # six-feature configurations keep their previous contents.
        for feature, config in (
            ("weapon_detection", weapon),
            ("hand_movement", hand_movement),
        ):
            if config is not None:
                self.enabled_features.setdefault(feature, True)
            elif not self.enabled_features.get(feature, False):
                self.enabled_features.pop(feature, None)

        required = {
            "intrusion": normalized_zone,
            "line_crossing": normalized_line,
            "loitering": loitering,
            "wrong_way": wrong_way,
            "crowd": crowd,
            "weapon_detection": weapon,
            "hand_movement": hand_movement,
        }

        for feature, config in required.items():
            if self.enabled_features.get(feature) and config is None:
                raise ValueError(
                    f"Feature '{feature}' is enabled but not configured"
                )

        if (
            self.enabled_features["line_crossing"]
            and len(normalized_line) != 2
        ):
            raise ValueError("normalized_line must contain two points")

        self.loitering_config = loitering
        self.wrong_way_config = wrong_way
        self.crowd_config = crowd

        self.weapon_settings = dict(weapon or {})
        self.hand_settings = dict(hand_movement or {})
        self.weapon_model_path = self.weapon_settings.pop("model_path", None)
        self.pose_model_path = self.hand_settings.pop(
            "pose_model_path", "yolo11n-pose.pt"
        )
        self.weapon_model = None
        self.pose_model = None
        self.unavailable_features = {}

        if (
            self.enabled_features.get("weapon_detection")
            and not self.weapon_model_path
        ):
            raise ValueError("weapon requires a 'model_path'")

        self.normalized_zone = normalized_zone
        self.normalized_line = normalized_line

        self.model_path = model_path
        self.frame_stride = frame_stride
        self.target_width = target_width
        self.target_height = target_height
        self.confidence_threshold = confidence_threshold

        # Fail on invalid rule settings before loading the model.
        self.initialize_rules(1000, 1000)
        self.clear_rules()

        self.tracker = ObjectTracker(
            model_path=model_path,
            confidence_threshold=confidence_threshold,
        )

        self.load_optional_models()

        self.event_manager = EventManager()

    def load_optional_models(self):
        """Load each optional model once; skip modules without weights."""
        for feature, path in (
            ("weapon_detection", self.weapon_model_path),
            ("hand_movement", self.pose_model_path),
        ):
            if not self.enabled_features.get(feature):
                continue

            try:
                # Checked first so Ultralytics never downloads implicitly.
                if not Path(path).is_file():
                    raise FileNotFoundError(f"Model file not found: {path}")

                model = YOLO(str(path))
            except Exception as error:
                warnings.warn(
                    f"Feature '{feature}' is NOT running: {error}",
                    RuntimeWarning,
                )
                self.enabled_features[feature] = False
                self.unavailable_features[feature] = str(error)
                continue

            if feature == "weapon_detection":
                # Fail loudly on a model with the wrong classes.
                WeaponDetectionModule(model=model, **self.weapon_settings)
                self.weapon_model = model
            else:
                HandMovementDetector(model=model, **self.hand_settings)
                self.pose_model = model

    def clear_rules(self):
        """Discard all rule detectors and their state."""
        self.intrusion_detector = None
        self.line_detector = None
        self.unattended_detector = None
        self.loitering_detector = None
        self.wrong_way_detector = None
        self.crowd_detector = None
        self.weapon_detector = None
        self.hand_detector = None

    def active_detectors(self):
        """Return the initialized detectors in processing order."""
        detectors = (
            self.intrusion_detector,
            self.line_detector,
            self.unattended_detector,
            self.loitering_detector,
            self.wrong_way_detector,
            self.crowd_detector,
            self.weapon_detector,
            self.hand_detector,
        )

        return [detector for detector in detectors if detector is not None]

    @staticmethod
    def normalized_point_to_pixel(point, width, height):
        x, y = point

        return (
            round(x * (width - 1)),
            round(y * (height - 1)),
        )

    def initialize_rules(self, width, height):
        """Convert normalized configuration into frame coordinates."""

        self.clear_rules()

        if self.enabled_features["intrusion"]:
            self.intrusion_detector = IntrusionDetector.from_normalized_zone(
                normalized_zone=self.normalized_zone,
                frame_width=width,
                frame_height=height,
            )

        if self.enabled_features["line_crossing"]:
            line_start = self.normalized_point_to_pixel(
                self.normalized_line[0], width, height
            )

            line_end = self.normalized_point_to_pixel(
                self.normalized_line[1], width, height
            )

            self.line_detector = LineCrossingDetector(
                line_start=line_start,
                line_end=line_end,
            )

        if self.enabled_features["unattended_object"]:
            self.unattended_detector = UnattendedObjectDetector()

        if self.enabled_features["loitering"]:
            settings = dict(self.loitering_config)

            self.loitering_detector = LoiteringDetector.from_normalized_zone(
                settings.pop("zone"), width, height, **settings
            )

        if self.enabled_features["wrong_way"]:
            self.wrong_way_detector = WrongWayDetector.from_normalized_config(
                frame_width=width,
                frame_height=height,
                **self.wrong_way_config,
            )

        if self.enabled_features["crowd"]:
            settings = dict(self.crowd_config)

            self.crowd_detector = CrowdDensityDetector.from_normalized_zone(
                settings.pop("zone"), width, height, **settings
            )

        # The models are None while __init__ only validates settings.
        if self.enabled_features.get("weapon_detection"):
            self.weapon_detector = WeaponDetectionModule(
                model=self.weapon_model, **self.weapon_settings
            )

        if self.enabled_features.get("hand_movement"):
            self.hand_detector = HandMovementDetector(
                model=self.pose_model, **self.hand_settings
            )

    def draw_configuration(self, frame):
        """Draw the configuration of every enabled rule."""

        if self.weapon_detector is not None:
            for detection in self.weapon_detector.visible:
                x1, y1, x2, y2 = map(int, detection["bbox"])
                cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 0, 255), 2)
                cv2.putText(
                    frame,
                    f'{detection["class_name"]}? '
                    f'{detection["confidence"]:.2f}',
                    (x1, max(20, y1 - 8)),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.45,
                    (0, 0, 255),
                    2,
                )

        if self.intrusion_detector is not None:
            zone = np.array(
                self.intrusion_detector.restricted_zone,
                dtype=np.int32,
            )

            cv2.polylines(
                frame,
                [zone],
                True,
                (0, 255, 0),
                2,
            )

            zone_label_position = tuple(zone[0])

            cv2.putText(
                frame,
                "RESTRICTED ZONE",
                zone_label_position,
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                (0, 255, 0),
                2,
            )

        if self.line_detector is not None:
            start = self.line_detector.line_start
            end = self.line_detector.line_end

            cv2.line(
                frame,
                start,
                end,
                (255, 0, 0),
                2,
            )

            cv2.putText(
                frame,
                "VIRTUAL LINE",
                (start[0], max(20, start[1] - 10)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                (255, 0, 0),
                2,
            )

        if self.loitering_detector is not None:
            self.draw_zone(
                frame,
                self.loitering_detector.zone,
                "LOITERING ZONE",
                (0, 165, 255),
            )

        if self.crowd_detector is not None:
            self.draw_zone(
                frame,
                self.crowd_detector.zone,
                f"CROWD: {self.crowd_detector.current_count}",
                (255, 0, 255),
            )

        if self.wrong_way_detector is not None:
            detector = self.wrong_way_detector

            if detector.zone is not None:
                self.draw_zone(
                    frame, detector.zone, "VEHICLE ZONE", (255, 255, 0)
                )

            height, width = frame.shape[:2]
            direction_x, direction_y = detector.allowed_direction
            start = (width - 70, height - 60)
            end = (
                round(start[0] + 40 * direction_x),
                round(start[1] + 40 * direction_y),
            )

            cv2.arrowedLine(frame, start, end, (255, 255, 0), 2, tipLength=0.3)
            cv2.putText(
                frame,
                "ALLOWED",
                (width - 100, height - 10),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.45,
                (255, 255, 0),
                1,
            )

    @staticmethod
    def draw_zone(frame, zone, label, color):
        """Draw one labelled polygon."""
        points = np.array(zone, dtype=np.int32)

        cv2.polylines(frame, [points], True, color, 2)

        x, y = points[0]
        cv2.putText(
            frame,
            label,
            (int(x), max(15, int(y) + 15)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            color,
            2,
        )

    @staticmethod
    def draw_tracks(frame, tracks):
        """Draw bounding boxes and tracker IDs."""

        for obj in tracks:
            x1, y1, x2, y2 = map(int, obj["bbox"])

            label = (
                f'{obj["class_name"]} '
                f'ID:{obj["track_id"]} '
                f'{obj["confidence"]:.2f}'
            )

            cv2.rectangle(
                frame,
                (x1, y1),
                (x2, y2),
                (0, 255, 255),
                2,
            )

            cv2.putText(
                frame,
                label,
                (x1, max(20, y1 - 8)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.45,
                (0, 255, 255),
                2,
            )

    @staticmethod
    def draw_alerts(frame, events):
        """Display alerts generated on the current frame."""

        if not events:
            return

        alert_text = " | ".join(
            event["event_type"].upper()
            for event in events
        )

        cv2.rectangle(
            frame,
            (0, 0),
            (frame.shape[1], 45),
            (0, 0, 180),
            -1,
        )

        cv2.putText(
            frame,
            alert_text[:100],
            (10, 30),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            (255, 255, 255),
            2,
        )

    @staticmethod
    def save_event_evidence(frame, frame_events, evidence_dir):
        """
        Save one annotated JPEG snapshot for every event
        generated on the current frame.
        """

        evidence_dir.mkdir(parents=True, exist_ok=True)

        for event in frame_events:

            event_id = event["event_id"]
            evidence_path = evidence_dir / f"{event_id}.jpg"

            evidence_frame = frame.copy()

            # Highlight the event's reference point.
            reference_point = event["evidence"].get(
                "reference_point"
            )

            if reference_point is not None:
                point = tuple(
                    int(value) for value in reference_point
                )

                cv2.circle(
                    evidence_frame,
                    point,
                    8,
                    (0, 0, 255),
                    -1,
                )

            success = cv2.imwrite(
                str(evidence_path),
                evidence_frame,
            )

            if not success:
                raise RuntimeError(
                    f"Failed to save evidence: {evidence_path}"
                )

            # Store a relative path in the event record.
            event["evidence"]["image_path"] = (
                f"evidence/{event_id}.jpg"
            )

    def process_frame(self, frame, timestamp_seconds):
        """
        Run tracking and all rule detectors on one frame.

        Returns:
            tracks: tracked objects
            events: standardized events generated on this frame
        """

        tracks = self.tracker.track(frame)

        raw_events = []

        for detector in self.active_detectors():
            if getattr(detector, "requires_frame", False):
                raw_events.extend(
                    detector.process(tracks, timestamp_seconds, frame)
                )
            else:
                raw_events.extend(
                    detector.process(tracks, timestamp_seconds)
                )

        return tracks, raw_events

    def run(self, video_path, output_dir="outputs"):
        """Process the complete video and export results."""

        video_path = Path(video_path)
        output_dir = Path(output_dir)

        output_dir.mkdir(parents=True, exist_ok=True)

        evidence_dir = output_dir / "evidence"
        evidence_dir.mkdir(parents=True, exist_ok=True)

        # Remove snapshots left by a previous analysis in this directory.
        for old_snapshot in evidence_dir.glob("EVT-*.jpg"):
            old_snapshot.unlink()

        video_output = output_dir / "unified_analysis.mp4"
        json_output = output_dir / "unified_events.json"

        # Reset event history for each run.
        self.event_manager = EventManager()

        # Reset tracker and rule states for each run.
        self.tracker.reset()
        self.clear_rules()

        writer = None
        processed_frames = 0
        frame_size = None

        try:
            with VideoReader(
                video_path=str(video_path),
                target_width=self.target_width,
                target_height=self.target_height,
                frame_stride=self.frame_stride,
            ) as reader:

                metadata = reader.get_metadata()

                source_fps = metadata["fps"]

                if source_fps <= 0:
                    raise RuntimeError("Invalid source video FPS")

                output_fps = source_fps / self.frame_stride

                for frame_data in reader.frames():

                    frame = frame_data["frame"].copy()

                    frame_index = frame_data["frame_index"]
                    timestamp = frame_data["timestamp_seconds"]

                    height, width = frame.shape[:2]
                    current_size = (width, height)

                    if frame_size is None:
                        frame_size = current_size

                        self.initialize_rules(
                            width,
                            height,
                        )

                        fourcc = cv2.VideoWriter_fourcc(
                            *"mp4v"
                        )

                        writer = cv2.VideoWriter(
                            str(video_output),
                            fourcc,
                            output_fps,
                            frame_size,
                        )

                        if not writer.isOpened():
                            raise RuntimeError(
                                "Could not initialize output video writer"
                            )

                    elif current_size != frame_size:
                        raise RuntimeError(
                            "Frame dimensions changed during processing. "
                            "A single output video requires consistent dimensions."
                        )

                    # 1. Tracking and rule detection.
                    tracks, raw_events = self.process_frame(
                        frame,
                        timestamp,
                    )

                    # 2. Centralized event management.
                    frame_events = self.event_manager.add_events(
                        events=raw_events,
                        frame_index=frame_index,
                        timestamp_seconds=timestamp,
                    )
                    
                    # 2b. Independent local alarm (reads recorded events only).
                    if self.alert_manager is not None:
                        self.alert_manager.handle_events(frame_events)
                    
                    
                    

                    # 3. Draw the analysis results.
                    self.draw_configuration(frame)
                    self.draw_tracks(frame, tracks)
                    self.draw_alerts(frame, frame_events)

                    # Save evidence snapshots for generated events.
                    self.save_event_evidence(
                        frame,
                        frame_events,
                        evidence_dir,
                    )

                    # 4. Save annotated frame.
                    writer.write(frame)

                    processed_frames += 1

                    if processed_frames % 10 == 0:
                        print(
                            f"Processed: {processed_frames} frames | "
                            f"Events: {len(self.event_manager.events)}"
                        )

                if processed_frames == 0:
                    raise RuntimeError(
                        "No frames were extracted from the video"
                    )

        finally:
            if writer is not None:
                writer.release()

        # 5. Generate and save final event report.
        summary = self.event_manager.get_summary(
            source_video=video_path,
            video_metadata=metadata,
            processed_frames=processed_frames,
            frame_stride=self.frame_stride,
        )

        summary["enabled_features"] = dict(self.enabled_features)

        if self.unavailable_features:
            summary["unavailable_features"] = dict(self.unavailable_features)

        self.event_manager.save_json(
            json_output,
            summary,
        )

        print("\n========== PIPELINE COMPLETE ==========")
        print("Frames processed:", processed_frames)
        print("Total events:", summary["total_events"])
        print("Event counts:", summary["event_counts"])
        print("Annotated video:", video_output)
        print("Events JSON:", json_output)

        return summary


# import cv2


# import numpy as np

# from pathlib import Path

# from ai_engine.video.video_reader import VideoReader
# from ai_engine.tracking.tracker import ObjectTracker

# from ai_engine.rules.intrusion_detector import IntrusionDetector
# from ai_engine.rules.line_crossing_detector import LineCrossingDetector
# from ai_engine.rules.unattended_object_detector import UnattendedObjectDetector
# from ai_engine.rules.loitering_detector import LoiteringDetector
# from ai_engine.rules.wrong_way_detector import WrongWayDetector
# from ai_engine.rules.crowd_density_detector import CrowdDensityDetector

# from ai_engine.events.event_manager import EventManager


# class VideoAnalysisPipeline:
#     """
#     Orchestrates video reading, object tracking, rule detection,
#     event management and annotated video generation.

#     Assumes one stable camera view per processing session.

#     All rule detectors share the output of a single tracker call per
#     sampled frame. The intrusion, line-crossing and unattended-object
#     rules are enabled by default. The loitering, wrong-way and crowd
#     rules are enabled when their configuration is supplied.
#     """

#     FEATURES = (
#         "intrusion",
#         "line_crossing",
#         "unattended_object",
#         "loitering",
#         "wrong_way",
#         "crowd",
#     )

#     def __init__(
#         self,
#         normalized_zone=None,
#         normalized_line=None,
#         model_path="yolo11n.pt",
#         frame_stride=5,
#         target_width=854,
#         target_height=480,
#         confidence_threshold=0.1,
#         loitering=None,
#         wrong_way=None,
#         crowd=None,
#         enabled_features=None,
#     ):
#         """
#         Args:
#             loitering: dict with "zone" plus optional LoiteringDetector
#                 settings.
#             wrong_way: dict with "allowed_direction" plus optional "zone"
#                 and WrongWayDetector settings.
#             crowd: dict with "zone" plus optional CrowdDensityDetector
#                 settings.
#             enabled_features: dict of feature name to bool, overriding
#                 the defaults.
#         """
#         overrides = dict(enabled_features or {})
#         unknown = set(overrides) - set(self.FEATURES)

#         if unknown:
#             raise ValueError(f"Unknown features: {sorted(unknown)}")

#         self.enabled_features = {
#             "intrusion": True,
#             "line_crossing": True,
#             "unattended_object": True,
#             "loitering": loitering is not None,
#             "wrong_way": wrong_way is not None,
#             "crowd": crowd is not None,
#             **overrides,
#         }

#         required = {
#             "intrusion": normalized_zone,
#             "line_crossing": normalized_line,
#             "loitering": loitering,
#             "wrong_way": wrong_way,
#             "crowd": crowd,
#         }

#         for feature, config in required.items():
#             if self.enabled_features[feature] and config is None:
#                 raise ValueError(
#                     f"Feature '{feature}' is enabled but not configured"
#                 )

#         if (
#             self.enabled_features["line_crossing"]
#             and len(normalized_line) != 2
#         ):
#             raise ValueError("normalized_line must contain two points")

#         self.loitering_config = loitering
#         self.wrong_way_config = wrong_way
#         self.crowd_config = crowd

#         self.normalized_zone = normalized_zone
#         self.normalized_line = normalized_line

#         self.model_path = model_path
#         self.frame_stride = frame_stride
#         self.target_width = target_width
#         self.target_height = target_height
#         self.confidence_threshold = confidence_threshold

#         # Fail on invalid rule settings before loading the model.
#         self.initialize_rules(1000, 1000)
#         self.clear_rules()

#         self.tracker = ObjectTracker(
#             model_path=model_path,
#             confidence_threshold=confidence_threshold,
#         )

#         self.event_manager = EventManager()

#     def clear_rules(self):
#         """Discard all rule detectors and their state."""
#         self.intrusion_detector = None
#         self.line_detector = None
#         self.unattended_detector = None
#         self.loitering_detector = None
#         self.wrong_way_detector = None
#         self.crowd_detector = None

#     def active_detectors(self):
#         """Return the initialized detectors in processing order."""
#         detectors = (
#             self.intrusion_detector,
#             self.line_detector,
#             self.unattended_detector,
#             self.loitering_detector,
#             self.wrong_way_detector,
#             self.crowd_detector,
#         )

#         return [detector for detector in detectors if detector is not None]

#     @staticmethod
#     def normalized_point_to_pixel(point, width, height):
#         x, y = point

#         return (
#             round(x * (width - 1)),
#             round(y * (height - 1)),
#         )

#     def initialize_rules(self, width, height):
#         """Convert normalized configuration into frame coordinates."""

#         self.clear_rules()

#         if self.enabled_features["intrusion"]:
#             self.intrusion_detector = IntrusionDetector.from_normalized_zone(
#                 normalized_zone=self.normalized_zone,
#                 frame_width=width,
#                 frame_height=height,
#             )

#         if self.enabled_features["line_crossing"]:
#             line_start = self.normalized_point_to_pixel(
#                 self.normalized_line[0], width, height
#             )

#             line_end = self.normalized_point_to_pixel(
#                 self.normalized_line[1], width, height
#             )

#             self.line_detector = LineCrossingDetector(
#                 line_start=line_start,
#                 line_end=line_end,
#             )

#         if self.enabled_features["unattended_object"]:
#             self.unattended_detector = UnattendedObjectDetector()

#         if self.enabled_features["loitering"]:
#             settings = dict(self.loitering_config)

#             self.loitering_detector = LoiteringDetector.from_normalized_zone(
#                 settings.pop("zone"), width, height, **settings
#             )

#         if self.enabled_features["wrong_way"]:
#             self.wrong_way_detector = WrongWayDetector.from_normalized_config(
#                 frame_width=width,
#                 frame_height=height,
#                 **self.wrong_way_config,
#             )

#         if self.enabled_features["crowd"]:
#             settings = dict(self.crowd_config)

#             self.crowd_detector = CrowdDensityDetector.from_normalized_zone(
#                 settings.pop("zone"), width, height, **settings
#             )

#     def draw_configuration(self, frame):
#         """Draw the configuration of every enabled rule."""

#         if self.intrusion_detector is not None:
#             zone = np.array(
#                 self.intrusion_detector.restricted_zone,
#                 dtype=np.int32,
#             )

#             cv2.polylines(
#                 frame,
#                 [zone],
#                 True,
#                 (0, 255, 0),
#                 2,
#             )

#             zone_label_position = tuple(zone[0])

#             cv2.putText(
#                 frame,
#                 "RESTRICTED ZONE",
#                 zone_label_position,
#                 cv2.FONT_HERSHEY_SIMPLEX,
#                 0.5,
#                 (0, 255, 0),
#                 2,
#             )

#         if self.line_detector is not None:
#             start = self.line_detector.line_start
#             end = self.line_detector.line_end

#             cv2.line(
#                 frame,
#                 start,
#                 end,
#                 (255, 0, 0),
#                 2,
#             )

#             cv2.putText(
#                 frame,
#                 "VIRTUAL LINE",
#                 (start[0], max(20, start[1] - 10)),
#                 cv2.FONT_HERSHEY_SIMPLEX,
#                 0.5,
#                 (255, 0, 0),
#                 2,
#             )

#         if self.loitering_detector is not None:
#             self.draw_zone(
#                 frame,
#                 self.loitering_detector.zone,
#                 "LOITERING ZONE",
#                 (0, 165, 255),
#             )

#         if self.crowd_detector is not None:
#             self.draw_zone(
#                 frame,
#                 self.crowd_detector.zone,
#                 f"CROWD: {self.crowd_detector.current_count}",
#                 (255, 0, 255),
#             )

#         if self.wrong_way_detector is not None:
#             detector = self.wrong_way_detector

#             if detector.zone is not None:
#                 self.draw_zone(
#                     frame, detector.zone, "VEHICLE ZONE", (255, 255, 0)
#                 )

#             height, width = frame.shape[:2]
#             direction_x, direction_y = detector.allowed_direction
#             start = (width - 70, height - 60)
#             end = (
#                 round(start[0] + 40 * direction_x),
#                 round(start[1] + 40 * direction_y),
#             )

#             cv2.arrowedLine(frame, start, end, (255, 255, 0), 2, tipLength=0.3)
#             cv2.putText(
#                 frame,
#                 "ALLOWED",
#                 (width - 100, height - 10),
#                 cv2.FONT_HERSHEY_SIMPLEX,
#                 0.45,
#                 (255, 255, 0),
#                 1,
#             )

#     @staticmethod
#     def draw_zone(frame, zone, label, color):
#         """Draw one labelled polygon."""
#         points = np.array(zone, dtype=np.int32)

#         cv2.polylines(frame, [points], True, color, 2)

#         x, y = points[0]
#         cv2.putText(
#             frame,
#             label,
#             (int(x), max(15, int(y) + 15)),
#             cv2.FONT_HERSHEY_SIMPLEX,
#             0.5,
#             color,
#             2,
#         )

#     @staticmethod
#     def draw_tracks(frame, tracks):
#         """Draw bounding boxes and tracker IDs."""

#         for obj in tracks:
#             x1, y1, x2, y2 = map(int, obj["bbox"])

#             label = (
#                 f'{obj["class_name"]} '
#                 f'ID:{obj["track_id"]} '
#                 f'{obj["confidence"]:.2f}'
#             )

#             cv2.rectangle(
#                 frame,
#                 (x1, y1),
#                 (x2, y2),
#                 (0, 255, 255),
#                 2,
#             )

#             cv2.putText(
#                 frame,
#                 label,
#                 (x1, max(20, y1 - 8)),
#                 cv2.FONT_HERSHEY_SIMPLEX,
#                 0.45,
#                 (0, 255, 255),
#                 2,
#             )

#     @staticmethod
#     def draw_alerts(frame, events):
#         """Display alerts generated on the current frame."""

#         if not events:
#             return

#         alert_text = " | ".join(
#             event["event_type"].upper()
#             for event in events
#         )

#         cv2.rectangle(
#             frame,
#             (0, 0),
#             (frame.shape[1], 45),
#             (0, 0, 180),
#             -1,
#         )

#         cv2.putText(
#             frame,
#             alert_text[:100],
#             (10, 30),
#             cv2.FONT_HERSHEY_SIMPLEX,
#             0.55,
#             (255, 255, 255),
#             2,
#         )

#     @staticmethod
#     def save_event_evidence(frame, frame_events, evidence_dir):
#         """
#         Save one annotated JPEG snapshot for every event
#         generated on the current frame.
#         """

#         evidence_dir.mkdir(parents=True, exist_ok=True)

#         for event in frame_events:

#             event_id = event["event_id"]
#             evidence_path = evidence_dir / f"{event_id}.jpg"

#             evidence_frame = frame.copy()

#             # Highlight the event's reference point.
#             reference_point = event["evidence"].get(
#                 "reference_point"
#             )

#             if reference_point is not None:
#                 point = tuple(
#                     int(value) for value in reference_point
#                 )

#                 cv2.circle(
#                     evidence_frame,
#                     point,
#                     8,
#                     (0, 0, 255),
#                     -1,
#                 )

#             success = cv2.imwrite(
#                 str(evidence_path),
#                 evidence_frame,
#             )

#             if not success:
#                 raise RuntimeError(
#                     f"Failed to save evidence: {evidence_path}"
#                 )

#             # Store a relative path in the event record.
#             event["evidence"]["image_path"] = (
#                 f"evidence/{event_id}.jpg"
#             )

#     def process_frame(self, frame, timestamp_seconds):
#         """
#         Run tracking and all rule detectors on one frame.

#         Returns:
#             tracks: tracked objects
#             events: standardized events generated on this frame
#         """

#         tracks = self.tracker.track(frame)

#         raw_events = []

#         for detector in self.active_detectors():
#             raw_events.extend(
#                 detector.process(tracks, timestamp_seconds)
#             )

#         return tracks, raw_events

#     def run(self, video_path, output_dir="outputs"):
#         """Process the complete video and export results."""

#         video_path = Path(video_path)
#         output_dir = Path(output_dir)

#         output_dir.mkdir(parents=True, exist_ok=True)

#         evidence_dir = output_dir / "evidence"
#         evidence_dir.mkdir(parents=True, exist_ok=True)

#         # Remove snapshots left by a previous analysis in this directory.
#         for old_snapshot in evidence_dir.glob("EVT-*.jpg"):
#             old_snapshot.unlink()

#         video_output = output_dir / "unified_analysis.mp4"
#         json_output = output_dir / "unified_events.json"

#         # Reset event history for each run.
#         self.event_manager = EventManager()

#         # Reset tracker and rule states for each run.
#         self.tracker.reset()
#         self.clear_rules()

#         writer = None
#         processed_frames = 0
#         frame_size = None

#         try:
#             with VideoReader(
#                 video_path=str(video_path),
#                 target_width=self.target_width,
#                 target_height=self.target_height,
#                 frame_stride=self.frame_stride,
#             ) as reader:

#                 metadata = reader.get_metadata()

#                 source_fps = metadata["fps"]

#                 if source_fps <= 0:
#                     raise RuntimeError("Invalid source video FPS")

#                 output_fps = source_fps / self.frame_stride

#                 for frame_data in reader.frames():

#                     frame = frame_data["frame"].copy()

#                     frame_index = frame_data["frame_index"]
#                     timestamp = frame_data["timestamp_seconds"]

#                     height, width = frame.shape[:2]
#                     current_size = (width, height)

#                     if frame_size is None:
#                         frame_size = current_size

#                         self.initialize_rules(
#                             width,
#                             height,
#                         )

#                         fourcc = cv2.VideoWriter_fourcc(
#                             *"mp4v"
#                         )

#                         writer = cv2.VideoWriter(
#                             str(video_output),
#                             fourcc,
#                             output_fps,
#                             frame_size,
#                         )

#                         if not writer.isOpened():
#                             raise RuntimeError(
#                                 "Could not initialize output video writer"
#                             )

#                     elif current_size != frame_size:
#                         raise RuntimeError(
#                             "Frame dimensions changed during processing. "
#                             "A single output video requires consistent dimensions."
#                         )

#                     # 1. Tracking and rule detection.
#                     tracks, raw_events = self.process_frame(
#                         frame,
#                         timestamp,
#                     )

#                     # 2. Centralized event management.
#                     frame_events = self.event_manager.add_events(
#                         events=raw_events,
#                         frame_index=frame_index,
#                         timestamp_seconds=timestamp,
#                     )

#                     # 3. Draw the analysis results.
#                     self.draw_configuration(frame)
#                     self.draw_tracks(frame, tracks)
#                     self.draw_alerts(frame, frame_events)

#                     # Save evidence snapshots for generated events.
#                     self.save_event_evidence(
#                         frame,
#                         frame_events,
#                         evidence_dir,
#                     )

#                     # 4. Save annotated frame.
#                     writer.write(frame)

#                     processed_frames += 1

#                     if processed_frames % 10 == 0:
#                         print(
#                             f"Processed: {processed_frames} frames | "
#                             f"Events: {len(self.event_manager.events)}"
#                         )

#                 if processed_frames == 0:
#                     raise RuntimeError(
#                         "No frames were extracted from the video"
#                     )

#         finally:
#             if writer is not None:
#                 writer.release()

#         # 5. Generate and save final event report.
#         summary = self.event_manager.get_summary(
#             source_video=video_path,
#             video_metadata=metadata,
#             processed_frames=processed_frames,
#             frame_stride=self.frame_stride,
#         )

#         summary["enabled_features"] = dict(self.enabled_features)

#         self.event_manager.save_json(
#             json_output,
#             summary,
#         )

#         print("\n========== PIPELINE COMPLETE ==========")
#         print("Frames processed:", processed_frames)
#         print("Total events:", summary["total_events"])
#         print("Event counts:", summary["event_counts"])
#         print("Annotated video:", video_output)
#         print("Events JSON:", json_output)

#         return summary
