"""Test helper: import ai_engine.run_pipeline even without ML packages."""

import contextlib
import importlib
import importlib.util
import sys
from unittest import mock

HEAVY = ("ultralytics", "cv2", "numpy", "torch")
PIPELINE_PREFIXES = (
    "ai_engine.pipeline", "ai_engine.tracking", "ai_engine.detection",
    "ai_engine.rules", "ai_engine.video",
)


def _pipeline_modules():
    return [
        name for name in sys.modules
        if name == "ai_engine.run_pipeline"
        or name.startswith(PIPELINE_PREFIXES)
    ]


@contextlib.contextmanager
def run_pipeline_module():
    """Yield ai_engine.run_pipeline. Missing heavy packages are stubbed and
    removed afterwards; real packages are never touched (unlike
    mock.patch.dict(sys.modules), which would un-import them)."""
    stubbed = [
        name for name in HEAVY
        if name not in sys.modules and importlib.util.find_spec(name) is None
    ]
    saved = {}

    for name in stubbed:
        sys.modules[name] = mock.MagicMock()

    if stubbed:
        for name in _pipeline_modules():
            saved[name] = sys.modules.pop(name)

    try:
        yield importlib.import_module("ai_engine.run_pipeline")
    finally:
        if stubbed:
            for name in stubbed:
                sys.modules.pop(name, None)

            for name in _pipeline_modules():
                sys.modules.pop(name, None)

            sys.modules.update(saved)
