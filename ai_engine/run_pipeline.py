"""
Command-line entry point for the unified surveillance pipeline.

Usage:
    python -m ai_engine.run_pipeline VIDEO --config CONFIG.json
    python -m ai_engine.run_pipeline --source webcam --camera-index 0 \
        --config CONFIG.json
"""

import argparse
import json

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

    # Configuration keys are the VideoAnalysisPipeline arguments.
    pipeline = VideoAnalysisPipeline(**load_config(args.config))

    if args.source == "webcam":
        run_webcam(
            pipeline,
            camera_index=args.camera_index,
            output_dir=args.output_dir,
        )
    else:
        pipeline.run(video_path=args.video, output_dir=args.output_dir)


if __name__ == "__main__":
    main()
