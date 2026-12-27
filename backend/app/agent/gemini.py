"""Real model adapter: Gemini REST `generateContent` through httpx (no Google SDK is installed in this project; adding
one needs the owner's OK). The key is read ONLY from the GEMINI_API_KEY environment variable.

NOT verified against the live API (no key was available): every Gemini-specific field that the official docs did not
confirm is isolated in the two functions marked UNVERIFIED below (`_build_request`, `_parse_response`) and in
`_gemini_schema`. If a live call is rejected, those are the only places to change.

Confirmed in the docs (ai.google.dev / aistudio.google.com, function calling + errors pages):
  * POST https://generativelanguage.googleapis.com/v1beta/models/<model>:generateContent, header x-goog-api-key
  * "tools": [{"functionDeclarations": [{"name", "description", "parameters"}]}]
  * the tool result goes back as a message with role "user" and a part {"functionResponse": {"name", "response"}}
  * 429 RESOURCE_EXHAUSTED (rate limit), 504 DEADLINE_EXCEEDED (timeout), 500/503 server errors
"""
import os
import time
from typing import Optional

import httpx

from .. import config

RETRYABLE_STATUS = {429, 500, 503, 504}
RETRY_WAIT_SECONDS = 1.0                                       # 500, 504 and network failures: one retry
BACKOFF_STATUS = {429, 503}                                    # rate limit / overloaded: two retries with backoff
BACKOFF_SECONDS = (2.0, 5.0)
MAX_TOTAL_WAIT_SECONDS = 15.0


class GeminiError(Exception):
    """A Gemini failure with a safe message (never contains the key or the prompt)."""

    def __init__(self, message: str, status: Optional[int] = None, retry_after: Optional[float] = None):
        super().__init__(message)
        self.status = status
        self.retry_after = retry_after


def _retry_after_seconds(headers) -> Optional[float]:
    """Retry-After given as a number of seconds. The HTTP-date form is ignored (our own backoff is used)."""
    try:
        seconds = float(headers.get("retry-after"))
    except (TypeError, ValueError):
        return None
    return seconds if seconds >= 0 else None


def _retry_wait(error: GeminiError, attempt: int) -> Optional[float]:
    """Seconds to wait before retrying after failed attempt number `attempt`, or None to give up."""
    if error.status in BACKOFF_STATUS:
        if attempt > len(BACKOFF_SECONDS):
            return None
        return BACKOFF_SECONDS[attempt - 1] if error.retry_after is None else error.retry_after
    if error.status in RETRYABLE_STATUS and attempt == 1:
        return RETRY_WAIT_SECONDS
    return None


def gemini_api_key() -> Optional[str]:
    return os.environ.get("GEMINI_API_KEY") or None


# Keys of the OpenAPI schema subset we send. Everything else Pydantic emits (title, default, additionalProperties,
# $defs, maxLength, ...) is dropped. UNVERIFIED: the docs only say "a subset of OpenAPI is supported".
_SCHEMA_KEYS = {"type", "format", "description", "nullable", "enum", "items", "properties", "required",
                "minimum", "maximum", "minItems", "maxItems"}


def _gemini_schema(schema):
    if isinstance(schema, list):
        return [_gemini_schema(s) for s in schema]
    if not isinstance(schema, dict):
        return schema
    schema = dict(schema)
    options = schema.pop("anyOf", None)                       # Pydantic's Optional[X] -> anyOf [X, null]
    if options:
        non_null = [o for o in options if o.get("type") != "null"]
        if len(non_null) == 1:
            schema = {**non_null[0], **schema, "nullable": True}
    out = {}
    for key, value in schema.items():
        if key == "properties" and isinstance(value, dict):
            out[key] = {name: _gemini_schema(prop) for name, prop in value.items()}
        elif key in _SCHEMA_KEYS:
            out[key] = _gemini_schema(value)
    return out


def _declaration(decl: dict) -> dict:
    out = {"name": decl["name"], "description": decl.get("description", "")}
    params = _gemini_schema(decl.get("parameters") or {})
    if params.get("properties"):                              # UNVERIFIED: an empty properties object may be rejected,
        out["parameters"] = params                            # so a tool without arguments is sent without "parameters"
    return out


def _build_request(messages: list, declarations: list, system_instruction: Optional[str]) -> dict:
    """UNVERIFIED fields: "systemInstruction" (camelCase REST name, {"parts": [{"text": ...}]}). toolConfig is NOT sent:
    the docs say AUTO is the default when only function declarations are given."""
    body = {"contents": messages}
    if system_instruction:
        body["systemInstruction"] = {"parts": [{"text": system_instruction}]}
    decls = [_declaration(d) for d in declarations]
    if decls:
        body["tools"] = [{"functionDeclarations": decls}]
    return body


def _parse_response(data: dict) -> dict:
    """UNVERIFIED: the exact response JSON is inferred from the SDK docs: candidates[0].content.parts[], a tool call is
    {"functionCall": {"id"?, "name", "args"}}. PARALLEL calls (several functionCall parts in one turn) are not handled:
    only the first call is used and the raw content is cut down to that one part, so history and result stay paired."""
    candidates = data.get("candidates") or []
    if not candidates:
        raise GeminiError("empty response (no candidates)")
    content = candidates[0].get("content") or {}
    parts = content.get("parts") or []
    for part in parts:
        call = part.get("functionCall") if isinstance(part, dict) else None
        if call:
            kept = {**content, "role": "model", "parts": [part]}
            return {"text": None, "content": kept,
                    "tool_call": {"name": call.get("name", ""), "args": call.get("args") or {}, "id": call.get("id")}}
    text = "".join(p.get("text", "") for p in parts if isinstance(p, dict) and not p.get("thought"))
    return {"text": text, "tool_call": None, "content": None}


class GeminiModel:
    def __init__(self, api_key: str, model: Optional[str] = None, timeout: Optional[float] = None):
        self.api_key = api_key
        self.model = model or config.AGENT_GEMINI_MODEL
        self.timeout = timeout if timeout is not None else config.AGENT_GEMINI_TIMEOUT_SECONDS

    def _post(self, body: dict) -> dict:
        url = "https://generativelanguage.googleapis.com/v1beta/models/%s:generateContent" % self.model
        resp = httpx.post(url, json=body, headers={"x-goog-api-key": self.api_key}, timeout=self.timeout)
        if resp.status_code != 200:
            raise GeminiError("Gemini returned HTTP %d" % resp.status_code, resp.status_code,
                              _retry_after_seconds(resp.headers))
        return resp.json()

    def next_turn(self, messages, declarations, system_instruction=None) -> dict:
        body = _build_request(messages, declarations, system_instruction)
        waited = 0.0
        for attempt in range(1, len(BACKOFF_SECONDS) + 2):
            try:
                return _parse_response(self._post(body))
            except GeminiError as exc:
                wait = _retry_wait(exc, attempt)
                if wait is None or waited + wait > MAX_TOTAL_WAIT_SECONDS:
                    raise
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                wait = RETRY_WAIT_SECONDS
                if attempt > 1:
                    raise GeminiError("Gemini could not be reached") from exc
            except ValueError as exc:                            # body was not JSON
                raise GeminiError("Gemini returned an unreadable response") from exc
            waited += wait
            time.sleep(wait)
        raise GeminiError("Gemini request failed")               # not reached
