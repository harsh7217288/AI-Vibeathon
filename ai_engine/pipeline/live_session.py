"""
Run an existing VideoAnalysisPipeline on a live camera.

This only drives the pipeline: tracking, detectors, events, drawing and
evidence all come from the pipeline object.
"""

import os
import time

from datetime import datetime
from pathlib import Path

import cv2

from ai_engine.events.event_manager import EventManager
from ai_engine.video.webcam_reader import WebcamReader


WINDOW = "NexusVision Live (press q to quit)"

# Hand movement analysis cannot measure speed across longer gaps.
DEFAULT_HAND_MAX_GAP = 0.6


def memory_mb():
    """Current memory use of this process, or None without psutil."""
    try:
        import psutil
    except ImportError:
        return None

    return psutil.Process().memory_info().rss / (1024 * 1024)


def run_webcam(pipeline, camera_index=0, output_dir="outputs"):
    """Analyse a live camera until q, window close, Ctrl+C or an error."""
    session_dir = Path(output_dir) / datetime.now().strftime(
        "live_%Y%m%d_%H%M%S_%f"
    )
    evidence_dir = session_dir / "evidence"
    json_output = session_dir / "unified_events.json"

    reader = WebcamReader(
        camera_index=camera_index,
        target_width=pipeline.target_width,
        target_height=pipeline.target_height,
        frame_stride=pipeline.frame_stride,
    )

    pipeline.event_manager = EventManager()
    pipeline.tracker.reset()
    pipeline.clear_rules()

    metadata = {"source": f"webcam:{camera_index}"}
    processed = 0
    processing_seconds = 0.0
    frame_size = None
    start_wall = start_cpu = None
    peak_memory = None

    def build_summary():
        metadata["fps"] = round(reader.capture_fps(), 2)
        summary = pipeline.event_manager.get_summary(
            source_video=f"webcam:{camera_index}",
            video_metadata=metadata,
            processed_frames=processed,
            frame_stride=pipeline.frame_stride,
        )
        summary["enabled_features"] = dict(pipeline.enabled_features)

        if pipeline.unavailable_features:
            summary["unavailable_features"] = dict(
                pipeline.unavailable_features
            )

        return summary

    try:
        with reader:
            for frame_data in reader.frames():
                began = time.perf_counter()
                frame = frame_data["frame"]
                timestamp = frame_data["timestamp_seconds"]
                height, width = frame.shape[:2]

                if frame_size is None:
                    frame_size = (width, height)
                    metadata.update(width=width, height=height)
                    pipeline.initialize_rules(width, height)
                    start_wall = time.perf_counter()
                    start_cpu = time.process_time()

                elif (width, height) != frame_size:
                    raise RuntimeError("Camera frame dimensions changed")

                tracks, raw_events = pipeline.process_frame(frame, timestamp)

                events = pipeline.event_manager.add_events(
                    events=raw_events,
                    frame_index=frame_data["frame_index"],
                    timestamp_seconds=timestamp,
                )

                # Independent local alarm (reads recorded events only).


                if pipeline.alert_manager is not None:
                    pipeline.alert_manager.handle_events(events)


                pipeline.draw_configuration(frame)
                pipeline.draw_tracks(frame, tracks)
                pipeline.draw_alerts(frame, events)

                processed += 1

                if events:
                    pipeline.save_event_evidence(frame, events, evidence_dir)
                    # Saved at once, so a crash does not lose alerts.
                    pipeline.event_manager.save_json(
                        json_output, build_summary()
                    )

                cv2.imshow(WINDOW, frame)
                key = cv2.waitKey(1) & 0xFF
                processing_seconds += time.perf_counter() - began

                used = memory_mb()

                if used is not None:
                    peak_memory = max(peak_memory or 0.0, used)

                if key in (ord("q"), ord("Q")):
                    break

                if cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE) < 1:
                    break

    except KeyboardInterrupt:
        print("\nStopped by user.")

    finally:
        reader.close()

        try:
            cv2.destroyAllWindows()
        except cv2.error:
            pass

        if processed:
            pipeline.event_manager.save_json(json_output, build_summary())

    elapsed = time.perf_counter() - start_wall if start_wall else 0.0
    cpu_percent = (
        100 * (time.process_time() - start_cpu)
        / (elapsed * (os.cpu_count() or 1))
        if elapsed > 0 else 0.0
    )
    stats = {
        "session_dir": str(session_dir),
        "captured_frames": reader.captured_frames,
        "processed_frames": processed,
        "capture_fps": round(reader.capture_fps(), 2),
        "processed_fps": round(processed / elapsed, 2) if elapsed else 0.0,
        "average_latency_ms": round(
            1000 * processing_seconds / processed, 1
        ) if processed else 0.0,
        "cpu_percent_of_all_cores": round(cpu_percent, 1),
        "peak_memory_mb": round(peak_memory) if peak_memory else None,
        "total_events": len(pipeline.event_manager.events),
    }

    print("\n========== LIVE SESSION COMPLETE ==========")

    for name, value in stats.items():
        print(f"{name}: {value}")

    max_gap = pipeline.hand_settings.get(
        "max_gap_seconds", DEFAULT_HAND_MAX_GAP
    )

    if (
        pipeline.enabled_features.get("hand_movement")
        and 0 < stats["processed_fps"] < 1 / max_gap
    ):
        print(
            "WARNING: processing was too slow for hand movement analysis "
            f"(needs more than {1 / max_gap:.1f} processed FPS)."
        )

    return stats
