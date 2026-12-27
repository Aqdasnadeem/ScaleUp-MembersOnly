"""Gemini 429/503 backoff and safe failure logging. httpx is mocked: the live API is never called."""
import logging
import os
import subprocess
import sys

import httpx
import pytest

from app.agent import gemini
from app.agent.graph import run_agent

OK = (200, {}, {"candidates": [{"content": {"parts": [{"text": "hi"}]}}]})


def _mock(monkeypatch, *responses):
    """Each response is (status, headers, json) or an exception. Returns (calls, sleeps)."""
    queue, calls, sleeps = list(responses), [], []

    def post(url, **kwargs):
        calls.append(url)
        item = queue.pop(0)
        if isinstance(item, Exception):
            raise item
        status, headers, body = item
        return httpx.Response(status, headers=headers, json=body)

    monkeypatch.setattr(gemini.httpx, "post", post)
    monkeypatch.setattr(gemini.time, "sleep", sleeps.append)
    return calls, sleeps


def _fail(status, **headers):
    return (status, headers, {"error": {"message": "SECRET-BODY"}})


@pytest.mark.parametrize("status", [429, 503])
def test_backoff_is_2_then_5_seconds_then_success(monkeypatch, status):
    calls, sleeps = _mock(monkeypatch, _fail(status), _fail(status), OK)
    assert gemini.GeminiModel("k").next_turn([], [])["text"] == "hi"
    assert len(calls) == 3 and sleeps == [2.0, 5.0]


def test_at_most_two_retries(monkeypatch):
    calls, sleeps = _mock(monkeypatch, *[_fail(429)] * 4)
    with pytest.raises(gemini.GeminiError) as err:
        gemini.GeminiModel("k").next_turn([], [])
    assert len(calls) == 3 and sleeps == [2.0, 5.0] and err.value.status == 429


def test_retry_after_header_is_obeyed(monkeypatch):
    calls, sleeps = _mock(monkeypatch, _fail(429, **{"Retry-After": "7"}), OK)
    gemini.GeminiModel("k").next_turn([], [])
    assert sleeps == [7.0]


@pytest.mark.parametrize("values, expected", [(["60"], []), (["9", "9"], [9.0]), (["inf"], [])])
def test_total_wait_never_passes_15_seconds(monkeypatch, values, expected):
    calls, sleeps = _mock(monkeypatch, *[_fail(429, **{"Retry-After": v}) for v in values], OK)
    with pytest.raises(gemini.GeminiError):
        gemini.GeminiModel("k").next_turn([], [])
    assert sleeps == expected and sum(sleeps) <= 15


@pytest.mark.parametrize("value", ["soon", "-3", "nan", "Wed, 21 Oct 2026 07:28:00 GMT"])
def test_unusable_retry_after_falls_back_to_backoff(monkeypatch, value):
    calls, sleeps = _mock(monkeypatch, _fail(503, **{"Retry-After": value}), OK)
    gemini.GeminiModel("k").next_turn([], [])
    assert sleeps == [2.0]


@pytest.mark.parametrize("response, expected", [
    (_fail(403), "error=GeminiError status=403 cause=None"),
    (httpx.ReadTimeout("SECRET-BODY"), "error=GeminiError status=None cause=ReadTimeout"),
])
def test_failure_log_has_status_and_class_only(monkeypatch, caplog, response, expected):
    _mock(monkeypatch, response, response)
    with caplog.at_level(logging.DEBUG, logger="app.agent"):
        result = run_agent(gemini.GeminiModel("SECRET-KEY"), None, "biz-1", "SECRET-QUESTION")
    assert result["status"] == "failed"
    assert expected in caplog.text
    assert "SECRET" not in caplog.text and "SECRET" not in result["answer"]


def test_default_model_and_env_override():
    """Read in a fresh interpreter, so an AGENT_GEMINI_MODEL set on this machine cannot hide the default."""
    code = "from app import config; print(config.AGENT_GEMINI_MODEL)"
    env = {k: v for k, v in os.environ.items() if k != "AGENT_GEMINI_MODEL"}
    run = lambda e: subprocess.check_output([sys.executable, "-c", code], env=e, text=True).strip()
    assert run(env) == "gemini-3.5-flash-lite"
    assert run({**env, "AGENT_GEMINI_MODEL": "other-model"}) == "other-model"
