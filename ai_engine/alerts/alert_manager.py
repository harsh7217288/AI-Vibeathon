"""
Independent local beep alarm.

AlertManager only *reads* events that EventManager has already recorded.
It never touches detection, tracking, event storage or evidence, and any
failure inside it is swallowed so the AI pipeline cannot be affected.
"""

import threading
import time

DEFAULT_ALERT_CONFIG = {
    "enabled": True,
    "sound_enabled": True,
    "duration_ms": 2500,
    "cooldown_seconds": 5.0,
    "events": {
        "weapon_detected": True,
        "potential_fighting_motion": True,
        "rapid_hand_movement": False,
    },
}

BEEP_FREQUENCY_HZ = 1000


def windows_beep(frequency_hz, duration_ms):
    """Blocking system beep (Windows). Call from a worker thread only."""
    import winsound

    winsound.Beep(frequency_hz, duration_ms)


class AlertManager:
    def __init__(
        self,
        enabled=True,
        sound_enabled=True,
        duration_ms=2500,
        cooldown_seconds=5.0,
        events=None,
        player=None,
        clock=time.monotonic,
    ):
        if not 1 <= int(duration_ms) <= 60000:
            raise ValueError("alerts.duration_ms must be 1-60000")

        if float(cooldown_seconds) < 0:
            raise ValueError("alerts.cooldown_seconds cannot be negative")

        self.enabled = bool(enabled)
        self.sound_enabled = bool(sound_enabled)
        self.duration_ms = int(duration_ms)
        self.cooldown_seconds = float(cooldown_seconds)
        self.events = {
            **DEFAULT_ALERT_CONFIG["events"],
            **{k: bool(v) for k, v in (events or {}).items()},
        }
        self._player = player
        self._clock = clock
        self._lock = threading.Lock()
        self._playing = False
        self._last_started = None
        self._warned = False

    @classmethod
    def from_config(cls, config=None, **overrides):
        """Build from the optional "alerts" config dict."""
        settings = dict(config or {})
        unknown = set(settings) - set(DEFAULT_ALERT_CONFIG)

        if unknown:
            raise ValueError(f"Unknown alerts settings: {sorted(unknown)}")

        return cls(**settings, **overrides)

    def handle_events(self, events):
        """Beep once if any recorded event is configured as an alarm.

        Returns True when a beep was started. Never raises, never blocks.
        """
        try:
            if not (self.enabled and self.sound_enabled):
                return False

            if not any(
                self.events.get(event.get("event_type"), False)
                for event in events
            ):
                return False

            return self._start_beep()

        except Exception as error:  # the alarm must never break the pipeline
            self._warn(f"alert handling failed: {error}")
            return False

    def _start_beep(self):
        with self._lock:
            now = self._clock()

            if self._playing:
                return False

            if (
                self._last_started is not None
                and now - self._last_started < self.cooldown_seconds
            ):
                return False

            self._playing = True
            self._last_started = now

        try:
            threading.Thread(
                target=self._play, name="nexusvision-alarm", daemon=True
            ).start()
        except Exception as error:
            self._finish()
            self._warn(f"could not start alarm thread: {error}")
            return False

        return True

    def _play(self):
        try:
            player = self._player or windows_beep
            player(BEEP_FREQUENCY_HZ, self.duration_ms)
        except Exception as error:  # ImportError off Windows, no device...
            self._warn(f"alarm playback failed: {error}")
        finally:
            self._finish()

    def _finish(self):
        with self._lock:
            self._playing = False

    def _warn(self, message):
        if not self._warned:  # once, to avoid log spam
            self._warned = True
            print(f"WARNING: {message}")