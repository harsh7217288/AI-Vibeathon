"""
Command-line entry point for the unified surveillance pipeline.

Usage:
    python -m ai_engine.run_pipeline VIDEO --config CONFIG.json
    python -m ai_engine.run_pipeline --source webcam --camera-index 0 \
        --config CONFIG.json
"""

import argparse
import json
import os

from ai_engine.alerts.alert_manager import AlertManager
from ai_engine.analysis.gemini_client import API_KEY_ENV
from ai_engine.analysis.session_analyzer import (
    parse_gemini_config,
    run_post_session_analysis,
)
from ai_engine.pipeline.live_session import run_webcam
from ai_engine.pipeline.video_analysis_pipeline import VideoAnalysisPipeline


def load_config(config_path):
    with open(config_path, encoding="utf-8") as file:
        return json.load(file)


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="Run the unified surveillance pipeline."
    )
    parser.add_argument(
        "video", nargs="?", help="Input video file (file source only)"
    )
    parser.add_argument("--source", choices=("file", "webcam"), default="file")
    parser.add_argument("--camera-index", type=int, default=None)
    parser.add_argument("--config", required=True, help="JSON configuration")
    parser.add_argument("--output-dir", default="outputs")

    args = parser.parse_args(argv)

    if args.source == "file":
        if not args.video:
            parser.error("a video file is required unless --source webcam")

        if args.camera_index is not None:
            parser.error("--camera-index requires --source webcam")

    else:
        if args.video:
            parser.error("do not pass a video file with --source webcam")

        if args.camera_index is None:
            args.camera_index = 0

        if args.camera_index < 0:
            parser.error("--camera-index cannot be negative")

    return args


def main(argv=None):
    args = parse_args(argv)

    config = load_config(args.config)

    # "alerts" belongs to AlertManager, not to the pipeline constructor.
    alert_config = config.pop("alerts", None)

    # "gemini" (post-session analysis) is validated now so a typo fails
    # before a long session, and is not a pipeline constructor argument.
    gemini_config = parse_gemini_config(config.pop("gemini", None))

    if gemini_config["enabled"] and not os.environ.get(API_KEY_ENV):
        print(
            f"WARNING: gemini.enabled but {API_KEY_ENV} is not set; "
            "post-session analysis will be skipped."
        )

    # Remaining configuration keys are the VideoAnalysisPipeline arguments.
    pipeline = VideoAnalysisPipeline(**config)
    pipeline.alert_manager = AlertManager.from_config(alert_config)

    if args.source == "webcam":
        stats = run_webcam(
            pipeline,
            camera_index=args.camera_index,
            output_dir=args.output_dir,
        )
        session_dir = stats["session_dir"]
    else:
        pipeline.run(video_path=args.video, output_dir=args.output_dir)
        session_dir = args.output_dir

    # Session is finished: optional Gemini analysis (never raises).
    run_post_session_analysis(session_dir, gemini_config)


if __name__ == "__main__":
    main()
