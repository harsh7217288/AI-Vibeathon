"""
Thin, isolated wrapper around the official ``google-genai`` SDK.

Nothing here is imported by the detection pipeline or by AlertManager. The
SDK itself is imported lazily, so the project (and the local beep alarm)
works with the package absent, offline, or without an API key.

The API key is read from the GEMINI_API_KEY environment variable only. It is
never logged, never stored in reports, and is scrubbed from error messages.
"""

import json
import os
import re
import time

API_KEY_ENV = "GEMINI_API_KEY"

# Verified against https://ai.google.dev/gemini-api/docs/models (stable Flash).
DEFAULT_MODEL = "gemini-3.8-flash"

RETRYABLE_STATUS = frozenset({408, 429, 500, 502, 503, 504})
NETWORK_ERROR_NAMES = {"TransportError", "TimeoutException", "NetworkError"}

_KEY_PATTERN = re.compile(r"AIza[0-9A-Za-z_\-]{20,}")


class AnalysisError(Exception):
    """Base class: any expected failure of the post-session analysis."""


class GeminiConfigError(AnalysisError):
    """Missing API key, missing SDK, or invalid client settings."""


class GeminiAPIError(AnalysisError):
    """The API call failed (quota, auth, network, server...)."""

    def __init__(self, message, kind="api_error", status_code=None,
                 retryable=False):
        super().__init__(message)
        self.kind = kind
        self.status_code = status_code
        self.retryable = retryable


class GeminiResponseError(AnalysisError):
    """Gemini answered, but not with usable JSON."""


def redact(text, api_key=None):
    """Remove the API key (and anything shaped like one) from text."""
    text = str(text)

    if api_key:
        text = text.replace(api_key, "[REDACTED]")

    return _KEY_PATTERN.sub("[REDACTED]", text)


class GeminiResult:
    def __init__(self, data, model, usage, attempts):
        self.data = data
        self.model = model
        self.usage = usage
        self.attempts = attempts


class _SdkTransport:
    """The only place that touches google-genai types."""

    def __init__(self, sdk_client, types):
        self._sdk = sdk_client
        self._types = types

    def generate(self, model, system_instruction, parts):
        types = self._types
        contents = [
            types.Part.from_text(text=part[1])
            if part[0] == "text"
            else types.Part.from_bytes(data=part[1], mime_type=part[2])
            for part in parts
        ]
        config = types.GenerateContentConfig(
            system_instruction=system_instruction,
            response_mime_type="application/json",
            temperature=0.2,
            max_output_tokens=16384,
        )
        return self._sdk.models.generate_content(
            model=model, contents=contents, config=config
        )


def _sdk_transport_factory(api_key, timeout_ms):
    try:
        from google import genai
        from google.genai import types
    except ImportError as error:
        raise GeminiConfigError(
            "The 'google-genai' package is not installed. "
            "Run: pip install google-genai"
        ) from error

    sdk_client = genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(timeout=timeout_ms),
    )
    return _SdkTransport(sdk_client, types)


class GeminiClient:
    """Sends text + image parts to Gemini and returns parsed JSON.

    parts: list of ("text", str) or ("image", bytes, mime_type) tuples.
    """

    def __init__(
        self,
        api_key=None,
        model=DEFAULT_MODEL,
        timeout_seconds=120.0,
        max_retries=3,
        backoff_seconds=2.0,
        max_backoff_seconds=30.0,
        sleep=time.sleep,
        client_factory=None,
    ):
        key = api_key if api_key is not None else os.environ.get(
            API_KEY_ENV, ""
        )
        key = (key or "").strip()

        if not key:
            raise GeminiConfigError(
                f"{API_KEY_ENV} environment variable is not set"
            )

        if not model or not str(model).strip():
            raise GeminiConfigError("Gemini model name cannot be empty")

        if timeout_seconds <= 0 or max_retries < 0:
            raise GeminiConfigError("Invalid timeout or retry settings")

        self.model = str(model).strip()
        self.max_retries = int(max_retries)
        self._api_key = key  # never exposed in repr, reports or logs
        self._backoff = float(backoff_seconds)
        self._max_backoff = float(max_backoff_seconds)
        self._sleep = sleep
        self._transport = (client_factory or _sdk_transport_factory)(
            key, int(timeout_seconds * 1000)
        )

    def __repr__(self):
        return f"GeminiClient(model={self.model!r})"

    # ------------------------------------------------------------------
    def generate_json(self, system_instruction, parts):
        attempts = self.max_retries + 1

        for attempt in range(attempts):
            try:
                response = self._transport.generate(
                    self.model, system_instruction, parts
                )
            except Exception as exc:  # converted; never leaks the key
                error = self._classify(exc)

                if not error.retryable or attempt == attempts - 1:
                    raise error from None

                self._sleep(
                    min(self._backoff * 2 ** attempt, self._max_backoff)
                )
                continue

            return self._parse(response, attempt + 1)

    # ------------------------------------------------------------------
    def _classify(self, exc):
        names = {cls.__name__ for cls in type(exc).__mro__}
        code = getattr(exc, "code", None)
        detail = redact(
            str(getattr(exc, "message", None) or exc)[:300], self._api_key
        )

        if "APIError" in names and isinstance(code, int):
            if code == 429:
                kind = "quota_or_rate_limit"
            elif code in (401, 403):
                kind = "authentication"
            elif code == 404:
                kind = "model_not_found"
                detail += " (check the model name; use --model/gemini.model)"
            elif code == 400:
                kind = "bad_request"
            elif code >= 500:
                kind = "server_error"
            else:
                kind = "api_error"

            return GeminiAPIError(
                f"Gemini API error {code} [{kind}]: {detail}",
                kind=kind,
                status_code=code,
                retryable=code in RETRYABLE_STATUS,
            )

        if isinstance(exc, OSError) or names & NETWORK_ERROR_NAMES:
            return GeminiAPIError(
                f"Network error reaching Gemini: {type(exc).__name__}: "
                f"{detail}",
                kind="network",
                retryable=True,
            )

        return GeminiAPIError(
            f"Unexpected Gemini client error: {type(exc).__name__}: "
            f"{detail}",
            kind="unexpected",
        )

    def _parse(self, response, attempts):
        try:
            text = getattr(response, "text", None)
        except Exception:
            text = None

        reason = self._finish_reason(response)

        if not text or not str(text).strip():
            raise GeminiResponseError(
                f"Gemini returned no text ({reason})"
            )

        return GeminiResult(
            data=self._loads(str(text), reason),
            model=self.model,
            usage=self._usage(response),
            attempts=attempts,
        )

    @staticmethod
    def _loads(text, reason):
        cleaned = text.strip()

        if cleaned.startswith("```"):
            cleaned = re.sub(r"^```[a-zA-Z]*\s*", "", cleaned)
            cleaned = re.sub(r"\s*```$", "", cleaned)

        try:
            return json.loads(cleaned)
        except json.JSONDecodeError:
            start, end = cleaned.find("{"), cleaned.rfind("}")

            if 0 <= start < end:
                try:
                    return json.loads(cleaned[start:end + 1])
                except json.JSONDecodeError:
                    pass

        raise GeminiResponseError(
            f"Gemini response was not valid JSON ({reason})"
        )

    @staticmethod
    def _finish_reason(response):
        try:
            block = getattr(
                getattr(response, "prompt_feedback", None),
                "block_reason", None,
            )

            if block:
                return f"blocked: {block}"

            return f"finish_reason={response.candidates[0].finish_reason}"
        except Exception:
            return "finish_reason=unknown"

    @staticmethod
    def _usage(response):
        usage = getattr(response, "usage_metadata", None)

        return {
            name: getattr(usage, name, None)
            for name in (
                "prompt_token_count",
                "candidates_token_count",
                "total_token_count",
            )
        }