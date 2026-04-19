from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from app.services import ai_service as ai_service_module
from app.services.ai_service import AIPlan, AIService


class _FakeResponses:
    def __init__(self, raw_text: str) -> None:
        self._raw_text = raw_text
        self.calls: list[dict] = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return SimpleNamespace(output_text=self._raw_text)


class _FakeOpenAI:
    last_instance: "_FakeOpenAI | None" = None

    def __init__(self, *, api_key: str, timeout: float) -> None:
        self.api_key = api_key
        self.timeout = timeout
        self.responses = _FakeResponses(self.__class__._next_raw_text)
        _FakeOpenAI.last_instance = self


def _install_fake_openai(monkeypatch: pytest.MonkeyPatch, raw_text: str) -> type[_FakeOpenAI]:
    _FakeOpenAI._next_raw_text = raw_text  # type: ignore[attr-defined]
    monkeypatch.setattr(ai_service_module, "OpenAI", _FakeOpenAI)
    return _FakeOpenAI


def test_enabled_flag_depends_on_api_key(make_settings, monkeypatch):
    _install_fake_openai(monkeypatch, raw_text="{}")

    disabled = AIService(settings=make_settings(openai_api_key=None))
    enabled = AIService(settings=make_settings(openai_api_key="sk-test"))

    assert disabled.enabled is False
    assert enabled.enabled is True


def test_plan_response_parses_valid_json(make_settings, monkeypatch):
    raw = json.dumps(
        {
            "assistant_message": "Ок",
            "actions": [
                {
                    "type": "generate_chart",
                    "chart_type": "bar",
                    "x_column": "month",
                    "y_column": "sales",
                }
            ],
        },
        ensure_ascii=False,
    )
    _install_fake_openai(monkeypatch, raw_text=raw)

    service = AIService(settings=make_settings(openai_api_key="sk-test"))
    plan = service.plan_response(
        conversation_messages=[],
        user_text="построй график",
        active_file=None,
        active_file_context=None,
    )

    assert isinstance(plan, AIPlan)
    assert plan.assistant_message == "Ок"
    assert plan.actions == [
        {
            "type": "generate_chart",
            "chart_type": "bar",
            "x_column": "month",
            "y_column": "sales",
        }
    ]


def test_plan_response_filters_unknown_actions_and_chart_types(make_settings, monkeypatch):
    raw = "```json\n" + json.dumps(
        {
            "assistant_message": "",
            "actions": [
                {"type": "drop_db"},
                {"type": "generate_chart", "chart_type": "pie", "x_column": " ", "y_column": "sales"},
                {"type": "generate_report"},
                {"type": "preview"},
                {"type": "analyze"},
                {"type": "save_summary"},
            ],
        },
        ensure_ascii=False,
    ) + "\n```"
    _install_fake_openai(monkeypatch, raw_text=raw)

    service = AIService(settings=make_settings(openai_api_key="sk-test"))
    plan = service.plan_response(
        conversation_messages=[],
        user_text="",
        active_file=None,
        active_file_context=None,
    )

    types = [action["type"] for action in plan.actions]
    assert "drop_db" not in types
    assert len(plan.actions) <= 4

    chart_actions = [a for a in plan.actions if a["type"] == "generate_chart"]
    assert chart_actions, "chart action should be kept with normalized chart_type"
    assert chart_actions[0]["chart_type"] == "bar"
    assert chart_actions[0]["x_column"] is None
    assert chart_actions[0]["y_column"] == "sales"

    assert plan.assistant_message
