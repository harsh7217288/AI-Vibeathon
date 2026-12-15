"""
Essential tests for the post-session Gemini analysis.

EVERY Gemini call here is MOCKED (a fake transport). Passing these tests
does not prove a real Gemini request works; see the manual validation steps.
"""

import hashlib
import importlib
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from ai_engine.alerts.alert_manager import AlertManager
from ai_engine.analysis import session_analyzer as sa
from ai_engine.analysis.gemini_client import (
    GeminiAPIError,
    GeminiClient,
    GeminiConfigError,
    GeminiResponseError,
)
from ai_engine.events.event_manager import EventManager
from ai_engine.tests._helpers import run_pipeline_module

ROOT = Path(__file__).resolve().parents[2]
KEY = "AIzaSyFAKE_KEY_FOR_TESTS_0123456789abcd"


# ---------------------------------------------------------------- helpers
class FakeTransport:
    """Stands in for the SDK. `script` items: Exception or response."""

    def __init__(self, script):
        self.script = list(script)
        self.calls = []

    def generate(self, model, system_instruction, parts):
        self.calls.append((model, system_instruction, parts))
        item = self.script.pop(0)

        if isinstance(item, Exception):
            raise item

        return item


def reply(payload, usage=True):
    text = payload if isinstance(payload, str) else json.dumps(payload)
    return SimpleNamespace(
        text=text,
        usage_metadata=SimpleNamespace(
            prompt_token_count=11, candidates_token_count=22,
            total_token_count=33,
        ) if usage else None,
        candidates=[SimpleNamespace(finish_reason="STOP")],
        prompt_feedback=None,
    )


class FakeAPIError(Exception):
    """Duck-typed like google.genai.errors.APIError (name + .code)."""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


FakeAPIError.__name__ = "APIError"


def make_client(script, **kwargs):
    transport = FakeTransport(script)
    sleeps = []
    seen = {}

    def factory(api_key, timeout_ms):
        seen.update(api_key=api_key, timeout_ms=timeout_ms)
        return transport

    client = GeminiClient(
        api_key=KEY, client_factory=factory, sleep=sleeps.append, **kwargs
    )
    return client, transport, sleeps, seen


def good_analysis(submitted_ids, **overrides):
    return {
        "session_summary": "Two candidate detections were reviewed.",
        "incidents": [
            {
                "event_id": event_id,
                "event_type": "WRONG-TYPE",       # model error: must be fixed
                "incident_timestamp_seconds": -1,  # model error: must be fixed
                "evidence_image_reviewed": True,
                "visual_observations": ["A person stands near a doorway."],
                "assessment": "Image does not clearly show a weapon.",
                "false_positive_likelihood": "possible",
                "uncertainty_and_false_positive_indicators": ["Low light"],
                "human_review_recommendations": ["Review original footage"],
            }
            for event_id in submitted_ids
        ],
        "overall_limitations": ["Single still frames only"],
        **overrides,
    }


def event(event_id, event_type, t, frame, with_image=True, **details):
    record = {
        "event_id": event_id,
        "event_type": event_type,
        "track_id": 7,
        "timestamp_seconds": t,
        "detected_at_utc": "2026-12-15T17:02:58+00:00",
        "details": details,
        "evidence": {"frame_index": frame, "reference_point": [10.5, 20.5]},
    }

    if with_image:
        record["evidence"]["image_path"] = f"evidence/{event_id}.jpg"

    return record


EVENTS = [
    event("EVT-000001", "rapid_hand_movement", 108.297, 3250,
          peak_wrist_speed=2.07),
    event("EVT-000002", "weapon_detected", 125.953, 3780, confidence=0.81),
    event("EVT-000003", "potential_fighting_motion", 140.922, 4230),
    event("EVT-000004", "restricted_zone_intrusion", 141.0, 4235),
    event("EVT-000005", "weapon_detected", 300.0, 9000, with_image=False),
]


class SessionFixture(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name) / "session"
        (self.dir / "evidence").mkdir(parents=True)

        for e in EVENTS:
            if "image_path" in e["evidence"] and e["event_id"] != "EVT-000004":
                (self.dir / e["evidence"]["image_path"]).write_bytes(
                    b"\xff\xd8\xff\xe0FAKEJPEG" + e["event_id"].encode()
                )

        self.events_file = self.dir / "unified_events.json"
        self.events_file.write_text(json.dumps({
            "source_video": "C:\\private\\videos\\cam1.mp4",
            "video_metadata": {"fps": 25.0, "width": 854, "height": 480},
            "processing": {"processed_frames": 1343, "frame_stride": 5},
            "total_events": len(EVENTS),
            "event_counts": {"weapon_detected": 2},
            "events": EVENTS,
        }), encoding="utf-8")

    def snapshot(self):
        return {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in [self.events_file, *(self.dir / "evidence").iterdir()]
        }

    def settings(self, **kw):
        return {**sa.DEFAULT_GEMINI_CONFIG, "enabled": True, **kw}

    def submitted_ids(self, transport):
        text = " ".join(p[1] for p in transport.calls[0][2] if p[0] == "text")
        return [e["event_id"] for e in EVENTS if f"EVENT {e['event_id']}" in text]


# ------------------------------------------------- 1. client init / API key
class ClientInitTests(unittest.TestCase):
    def test_missing_api_key(self):
        with mock.patch.dict(os.environ):
            os.environ.pop("GEMINI_API_KEY", None)
            with self.assertRaises(GeminiConfigError) as ctx:
                GeminiClient(client_factory=lambda *a: None)
        self.assertIn("GEMINI_API_KEY", str(ctx.exception))

    def test_blank_key_rejected_and_key_never_exposed(self):
        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "   "}):
            with self.assertRaises(GeminiConfigError):
                GeminiClient(client_factory=lambda *a: None)

        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": KEY}):
            client, _, _, seen = make_client([])
            fresh = GeminiClient(client_factory=lambda *a: None)

        self.assertEqual(seen["api_key"], KEY)
        self.assertEqual(seen["timeout_ms"], 120000)
        self.assertNotIn(KEY, repr(client))
        self.assertNotIn(KEY, repr(fresh))

    def test_default_model_is_documented_flash(self):
        client, *_ = make_client([])
        self.assertEqual(client.model, "gemini-3.8-flash")


# --------------------------- 2. event JSON + evidence loading (read-only)
class LoadingTests(SessionFixture):
    def test_selection_priority_cap_and_order(self):
        report, digest = sa.load_session(self.events_file)
        self.assertEqual(len(digest), 64)

        chosen, omitted = sa.select_events(
            report["events"], list(sa.DEFAULT_EVENT_TYPES), 10)
        self.assertEqual([e["event_id"] for e in chosen],
                         ["EVT-000001", "EVT-000002", "EVT-000003",
                          "EVT-000005"])  # chronological, intrusion excluded
        self.assertEqual(omitted, [])

        chosen, omitted = sa.select_events(
            report["events"], list(sa.DEFAULT_EVENT_TYPES), 2)
        self.assertEqual([e["event_id"] for e in chosen],
                         ["EVT-000002", "EVT-000005"])  # weapons first
        self.assertEqual(omitted, ["EVT-000003", "EVT-000001"])

    def test_bom_prefixed_json_loads(self):
        # Windows PowerShell 5.1 "Set-Content -Encoding utf8" adds a BOM.
        raw = self.events_file.read_bytes()
        bom_file = self.dir / "bom.json"
        bom_file.write_bytes(b"\xef\xbb\xbf" + raw)
        report, _ = sa.load_session(bom_file)
        self.assertEqual(len(report["events"]), len(EVENTS))

    def test_evidence_resolution_and_safety(self):
        ok = sa.resolve_evidence(EVENTS[1], self.dir.resolve())
        self.assertEqual((ok[0].name, ok[1], ok[2]),
                         ("EVT-000002.jpg", "image/jpeg", None))
        self.assertEqual(sa.resolve_evidence(
            EVENTS[4], self.dir.resolve())[2], "evidence image file not found")

        outside = Path(self._tmp.name) / "secret.jpg"
        outside.write_bytes(b"x")
        for bad in ("../secret.jpg", str(outside)):
            hostile = event("EVT-X", "weapon_detected", 1, 1)
            hostile["evidence"]["image_path"] = bad
            self.assertIn("outside", sa.resolve_evidence(
                hostile, self.dir.resolve())[2])

    def test_request_contains_events_images_and_no_private_data(self):
        prepared = sa.prepare_request(self.dir, self.settings())
        kinds = [p[0] for p in prepared["parts"]]
        self.assertEqual(kinds.count("image"), 3)  # EVT-5 has no image
        text = " ".join(p[1] for p in prepared["parts"] if p[0] == "text")
        self.assertIn("EVENT EVT-000002", text)
        self.assertIn("confidence", text)
        self.assertIn("cam1.mp4", text)
        self.assertNotIn("C:\\private", text)
        self.assertNotIn(str(self.dir), text)
        missing = [s for s in prepared["submitted"]
                   if s["event_id"] == "EVT-000005"][0]
        self.assertFalse(missing["evidence_image_included"])

    def test_dry_run_needs_no_key_or_network(self):
        lines = []
        with mock.patch.dict(os.environ):
            os.environ.pop("GEMINI_API_KEY", None)
            code = sa.main([str(self.dir), "--dry-run"], out=lines.append)
        self.assertEqual(code, 0)
        self.assertIn("Would send 4 event(s)", "\n".join(lines))


# ------------------------------ 3. successful response, 5. report generation
class SuccessTests(SessionFixture):
    def test_report_is_generated_and_originals_untouched(self):
        before = self.snapshot()
        client, transport, _, _ = make_client([])
        ids = ["EVT-000001", "EVT-000002", "EVT-000003", "EVT-000005"]
        transport.script = [reply(good_analysis(ids))]

        path = sa.analyze_session(
            self.dir, self.settings(), client=client, out=lambda *_: None)

        self.assertEqual(path, self.dir.resolve() / "gemini_analysis.json")
        self.assertEqual(self.snapshot(), before)  # events + images unchanged

        doc = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(doc["status"], "completed")
        self.assertIn("NOT proof", doc["disclaimer"])
        self.assertEqual(doc["model"], "gemini-3.8-flash")
        self.assertEqual(doc["source"]["events_sha256"],
                         before["unified_events.json"])
        self.assertEqual(doc["usage"]["total_token_count"], 33)
        self.assertNotIn(KEY, path.read_text(encoding="utf-8"))
        self.assertEqual(len(doc["request"]["events_submitted"]), 4)

        incidents = {i["event_id"]: i for i in doc["analysis"]["incidents"]}
        weapon = incidents["EVT-000002"]
        self.assertEqual(weapon["event_type"], "weapon_detected")  # recorded
        self.assertEqual(weapon["incident_timestamp_seconds"], 125.953)
        self.assertTrue(weapon["evidence_image_reviewed"])
        self.assertTrue(
            any("differed" in w for w in doc["validation_warnings"]))

        # no image supplied -> observations discarded, flagged unreviewed
        no_image = incidents["EVT-000005"]
        self.assertFalse(no_image["evidence_image_reviewed"])
        self.assertEqual(no_image["visual_observations"], [])

        # what was actually sent: 3 images, system prompt forbids invention
        _, system, parts = transport.calls[0]
        self.assertEqual([p[0] for p in parts].count("image"), 3)
        self.assertIn("Never invent", system)
        self.assertIn("Never treat it as proof", system)

    def test_fenced_json_and_unknown_event_ids(self):
        client, transport, _, _ = make_client([])
        payload = good_analysis(["EVT-000002", "GHOST-1"])
        transport.script = [reply("```json\n" + json.dumps(payload) + "\n```")]
        path = sa.analyze_session(
            self.dir, self.settings(event_types=["weapon_detected"]),
            client=client, out=lambda *_: None)
        doc = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual([i["event_id"] for i in doc["analysis"]["incidents"]],
                         ["EVT-000002"])
        self.assertTrue(
            any("GHOST-1" in w for w in doc["validation_warnings"]))
        self.assertTrue(any("EVT-000005" in w and "no analysis" in w
                            for w in doc["validation_warnings"]))

    def test_no_relevant_events_makes_no_api_call(self):
        client, transport, _, _ = make_client([])
        result = sa.analyze_session(
            self.dir, self.settings(event_types=["loitering"]),
            client=client, out=lambda *_: None)
        self.assertIsNone(result)
        self.assertEqual(transport.calls, [])


# ----------------------- 4. API failure and invalid response handling
class FailureTests(SessionFixture):
    def test_retry_then_success_and_backoff(self):
        client, transport, sleeps, _ = make_client(
            [FakeAPIError(429, "slow down"), OSError("reset"),
             reply({"ok": True})], backoff_seconds=2.0)
        self.assertEqual(client.generate_json("s", [("text", "x")]).data,
                         {"ok": True})
        self.assertEqual(len(transport.calls), 3)
        self.assertEqual(sleeps, [2.0, 4.0])

    def test_quota_exhausted_after_retries(self):
        client, transport, sleeps, _ = make_client(
            [FakeAPIError(429, f"quota for key {KEY}")] * 4, max_retries=3)
        with self.assertRaises(GeminiAPIError) as ctx:
            client.generate_json("s", [("text", "x")])
        self.assertEqual(ctx.exception.kind, "quota_or_rate_limit")
        self.assertEqual(len(transport.calls), 4)
        self.assertNotIn(KEY, str(ctx.exception))  # key scrubbed

    def test_auth_and_model_errors_not_retried(self):
        for code, kind in ((403, "authentication"), (404, "model_not_found")):
            client, transport, sleeps, _ = make_client(
                [FakeAPIError(code, "nope")])
            with self.assertRaises(GeminiAPIError) as ctx:
                client.generate_json("s", [("text", "x")])
            self.assertEqual((ctx.exception.kind, len(transport.calls), sleeps),
                             (kind, 1, []))

    def test_network_failure(self):
        client, transport, _, _ = make_client(
            [ConnectionError("offline")] * 2, max_retries=1)
        with self.assertRaises(GeminiAPIError) as ctx:
            client.generate_json("s", [("text", "x")])
        self.assertEqual(ctx.exception.kind, "network")
        self.assertEqual(len(transport.calls), 2)

    @unittest.skipUnless(importlib.util.find_spec("google.genai"),
                         "google-genai not installed")
    def test_real_sdk_error_objects_are_classified(self):
        from google.genai import errors
        client, *_ = make_client([errors.ClientError(
            429, {"error": {"message": "quota", "status": "RESOURCE_EXHAUSTED"}}
        )], max_retries=0)
        with self.assertRaises(GeminiAPIError) as ctx:
            client.generate_json("s", [("text", "x")])
        self.assertEqual(ctx.exception.kind, "quota_or_rate_limit")

    def test_invalid_responses(self):
        for bad in ("not json at all", "", "[1, 2]"):
            client, *_ = make_client([reply(bad)], max_retries=0)
            with self.assertRaises(GeminiResponseError):
                result = client.generate_json("s", [("text", "x")])
                sa.validate_analysis(result.data, [])

        with self.assertRaises(GeminiResponseError):  # valid JSON, wrong shape
            sa.validate_analysis({"session_summary": "x"}, [])

    def test_failure_writes_error_report_only_and_keeps_originals(self):
        before = self.snapshot()
        client, transport, _, _ = make_client([reply("garbage")])
        with self.assertRaises(GeminiResponseError):
            sa.analyze_session(self.dir, self.settings(), client=client,
                               out=lambda *_: None)
        self.assertFalse((self.dir / "gemini_analysis.json").exists())
        err = json.loads((self.dir / "gemini_analysis_error.json")
                         .read_text(encoding="utf-8"))
        self.assertEqual(err["status"], "failed")
        self.assertEqual(self.snapshot(), before)

        # a later failure must not clobber an earlier successful report
        client, transport, _, _ = make_client([])
        transport.script = [reply(good_analysis(["EVT-000002"]))]
        sa.analyze_session(self.dir, self.settings(event_types=["weapon_detected"]),
                           client=client, out=lambda *_: None)
        report = (self.dir / "gemini_analysis.json").read_bytes()
        client, *_ = make_client([FakeAPIError(500, "boom")], max_retries=0)
        with self.assertRaises(GeminiAPIError):
            sa.analyze_session(self.dir, self.settings(), client=client,
                               out=lambda *_: None)
        self.assertEqual(
            (self.dir / "gemini_analysis.json").read_bytes(), report)

    def test_hook_never_raises(self):
        lines = []
        with mock.patch.object(sa, "analyze_session",
                               side_effect=RuntimeError(f"boom {KEY}")):
            self.assertIsNone(sa.run_post_session_analysis(
                self.dir, {"enabled": True}, out=lines.append))
        self.assertIn("WARNING", lines[0])
        self.assertNotIn(KEY, lines[0])

        with mock.patch.dict(os.environ):  # missing key -> warning, no raise
            os.environ.pop("GEMINI_API_KEY", None)
            self.assertIsNone(sa.run_post_session_analysis(
                self.dir, {"enabled": True}, out=lines.append))
        self.assertIn("GEMINI_API_KEY", lines[-1])

    def test_config_validation(self):
        for bad in ({"bogus": 1}, {"max_events": 0}, {"event_types": []},
                    {"timeout_seconds": 0}, {"model": " "}, "x"):
            with self.assertRaises(ValueError):
                sa.parse_gemini_config(bad)
        self.assertFalse(sa.parse_gemini_config(None)["enabled"])


# ---------- 6. isolation: Gemini cannot affect the alarm or the pipeline
class Recorder:
    def __init__(self, block=False):
        self.calls, self.block = [], block
        self.started, self.release = threading.Event(), threading.Event()

    def __call__(self, frequency, duration_ms):
        self.calls.append((frequency, duration_ms))
        self.started.set()
        if self.block:
            self.release.wait(5)


class IsolationTests(SessionFixture):
    def test_imports_are_isolated(self):
        code = (
            "import sys\n"
            "import ai_engine.alerts.alert_manager\n"
            "assert not [m for m in sys.modules if m.startswith('ai_engine.analysis')]\n"
            "import ai_engine.analysis.session_analyzer\n"
            "bad=[m for m in ('google.genai','cv2','ultralytics','torch') "
            "if m in sys.modules]\n"
            "bad+=[m for m in sys.modules if m.startswith(('ai_engine.pipeline',"
            "'ai_engine.tracking','ai_engine.detection','ai_engine.rules'))]\n"
            "assert not bad, bad\n"
        )
        proc = subprocess.run([sys.executable, "-c", code], cwd=ROOT,
                              capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_alarm_and_recording_work_while_gemini_fails(self):
        raw = [{"event_type": "weapon_detected", "track_id": 3}]

        def record(alarm):
            manager = EventManager()
            recorded = manager.add_events([dict(r) for r in raw], 1, 1.0)
            if alarm:
                alarm.handle_events(recorded)
            return [{k: v for k, v in e.items() if k != "detected_at_utc"}
                    for e in manager.get_events()]

        baseline = record(None)
        player = Recorder(block=True)
        alarm = AlertManager(player=player)

        self.assertEqual(record(alarm), baseline)
        self.assertTrue(player.started.wait(2))

        # Gemini analysis fails (offline) while the beep is still playing.
        client, *_ = make_client([OSError("offline")] * 2, max_retries=1)
        with self.assertRaises(GeminiAPIError):
            sa.analyze_session(self.dir, self.settings(), client=client,
                               out=lambda *_: None)
        # ...and with no key / no SDK at all.
        with mock.patch.dict(os.environ):
            os.environ.pop("GEMINI_API_KEY", None)
            with self.assertRaises(GeminiConfigError):
                sa.analyze_session(self.dir, self.settings(),
                                   out=lambda *_: None)

        self.assertEqual(player.calls, [(1000, 2500)])  # alarm unaffected
        player.release.set()
        self.assertEqual(record(None), baseline)

    def test_post_session_hook_in_run_pipeline(self):
        order = []
        config = {"model_path": "x.pt",
                  "alerts": {"enabled": False},
                  "gemini": {"enabled": True, "max_events": 3}}

        with run_pipeline_module() as rp:
            pipeline_cls = mock.MagicMock()
            pipeline_cls.return_value.run.side_effect = (
                lambda **kw: order.append("pipeline.run"))

            with mock.patch.object(rp, "load_config", return_value=dict(config)), \
                    mock.patch.object(rp, "VideoAnalysisPipeline", pipeline_cls), \
                    mock.patch.object(
                    rp, "run_post_session_analysis",
                    side_effect=lambda *a, **k: order.append("gemini")) as hook:
                rp.main(["video.mp4", "--config", "c.json",
                         "--output-dir", "out"])

            # constructor got neither alerts nor gemini; analysis ran last
            pipeline_cls.assert_called_once_with(model_path="x.pt")
            self.assertEqual(order, ["pipeline.run", "gemini"])
            self.assertEqual(hook.call_args.args[0], "out")
            self.assertTrue(hook.call_args.args[1]["enabled"])
            self.assertIsInstance(
                pipeline_cls.return_value.alert_manager, AlertManager)

    def test_gemini_crash_or_disabled_never_affects_pipeline(self):
        with run_pipeline_module() as rp:
            for gemini, boom in (({"enabled": True}, True), (None, False)):
                pipeline_cls = mock.MagicMock()
                config = {"model_path": "x.pt"}
                if gemini:
                    config["gemini"] = gemini

                with mock.patch.object(rp, "load_config", return_value=config), \
                        mock.patch.object(rp, "VideoAnalysisPipeline", pipeline_cls), \
                        mock.patch.object(
                        sa, "analyze_session",
                        side_effect=RuntimeError("boom")) as analyze, \
                        mock.patch("builtins.print"):
                    rp.main(["video.mp4", "--config", "c.json"])  # no raise

                pipeline_cls.return_value.run.assert_called_once()
                self.assertEqual(analyze.called, boom)  # disabled -> untouched

            # a typo in the gemini block fails fast, before any pipeline work
            pipeline_cls = mock.MagicMock()
            with mock.patch.object(rp, "load_config",
                                       return_value={"gemini": {"bogus": 1}}), \
                    mock.patch.object(rp, "VideoAnalysisPipeline", pipeline_cls):
                with self.assertRaises(ValueError):
                    rp.main(["video.mp4", "--config", "c.json"])
            pipeline_cls.assert_not_called()


if __name__ == "__main__":
    unittest.main()
