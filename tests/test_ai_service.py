"""
Unit tests for the AI provider integration in ai_service.py.

These mock the Anthropic client entirely - no real API key or network
call is ever made in the test suite. The goal is to verify our own
logic (prompt building, response parsing, error handling, fallback
triggering), not Anthropic's API itself.

We mock by replacing anthropic.Anthropic (the whole constructor) with
a small fake class, rather than patching internals like `.messages` -
the real SDK's internal structure (class attribute vs. instance
attribute set in __init__) varies across versions, so patching around
the public constructor is more robust than patching around internals.
"""
import json
from types import SimpleNamespace

import anthropic
import pytest

from app.services import ai_service


def _fake_response(payload: dict):
    """Builds a fake Anthropic response object shaped like the real SDK's."""
    text_block = SimpleNamespace(type="text", text=json.dumps(payload))
    return SimpleNamespace(content=[text_block])


class _FakeAnthropicClient:
    """
    Stands in for anthropic.Anthropic(...). create_fn receives the same
    kwargs client.messages.create(...) would and returns a fake response.
    """
    def __init__(self, create_fn, **kwargs):
        self.messages = SimpleNamespace(create=create_fn)


def _patch_anthropic_client(monkeypatch, create_fn):
    monkeypatch.setattr(
        ai_service.anthropic,
        "Anthropic",
        lambda **kwargs: _FakeAnthropicClient(create_fn, **kwargs),
    )


def test_no_api_key_raises_immediately(monkeypatch):
    monkeypatch.setattr(ai_service.settings, "AI_PROVIDER_API_KEY", "")
    with pytest.raises(ai_service.AIServiceError, match="No AI API key"):
        ai_service._call_ai_provider("some document text")


def test_successful_ai_call_returns_summary_and_category(monkeypatch):
    monkeypatch.setattr(ai_service.settings, "AI_PROVIDER_API_KEY", "fake-key-for-test")

    def fake_create(*args, **kwargs):
        return _fake_response({"summary": "Patient has diabetes.", "category": "Lab Report"})

    _patch_anthropic_client(monkeypatch, fake_create)

    result = ai_service._call_ai_provider("Patient diagnosed with diabetes.")
    assert result == {"summary": "Patient has diabetes.", "category": "Lab Report"}


def test_invalid_category_from_ai_falls_back(monkeypatch):
    monkeypatch.setattr(ai_service.settings, "AI_PROVIDER_API_KEY", "fake-key-for-test")

    def fake_create(*args, **kwargs):
        return _fake_response({"summary": "Some summary.", "category": "Not A Real Category"})

    _patch_anthropic_client(monkeypatch, fake_create)

    with pytest.raises(ai_service.AIServiceError, match="invalid category"):
        ai_service._call_ai_provider("some text")


def test_unparseable_ai_response_raises(monkeypatch):
    monkeypatch.setattr(ai_service.settings, "AI_PROVIDER_API_KEY", "fake-key-for-test")

    def fake_create(*args, **kwargs):
        text_block = SimpleNamespace(type="text", text="not valid json at all")
        return SimpleNamespace(content=[text_block])

    _patch_anthropic_client(monkeypatch, fake_create)

    with pytest.raises(ai_service.AIServiceError, match="unparseable"):
        ai_service._call_ai_provider("some text")


def test_generate_summary_and_category_falls_back_when_ai_fails(monkeypatch):
    """
    End-to-end through the public function: if the AI key isn't set
    (the default/out-of-the-box state), we should get the exact same
    rule-based fallback behavior as before this integration existed.
    """
    monkeypatch.setattr(ai_service.settings, "AI_PROVIDER_API_KEY", "")
    result = ai_service.generate_summary_and_category(
        "Patient shows signs of diabetes and elevated blood glucose."
    )
    assert result["source"] == "fallback"
    assert result["category"] == "Lab Report"  # matched via keyword "glucose"
    assert result["summary"]


def test_generate_summary_and_category_uses_ai_when_available(monkeypatch):
    monkeypatch.setattr(ai_service.settings, "AI_PROVIDER_API_KEY", "fake-key-for-test")

    def fake_create(*args, **kwargs):
        return _fake_response({"summary": "AI generated summary.", "category": "Radiology"})

    _patch_anthropic_client(monkeypatch, fake_create)

    result = ai_service.generate_summary_and_category("Chest x-ray shows no abnormality.")
    assert result["source"] == "ai"
    assert result["summary"] == "AI generated summary."
    assert result["category"] == "Radiology"
