from __future__ import annotations

"""
Tests for the controller's deterministic decision logic and optional LLM override.
We mock the optional LLM path to avoid any external dependencies or downloads.
"""

from types import SimpleNamespace

from agent.controller import decide_action


def test_controller_clarify_when_no_contexts():
    act, params = decide_action("What is this about?", contexts=[])
    assert act == "clarify"
    assert "reason" in params


def test_controller_email_detection():
    ctx = [{"text": "some context"}]
    act, params = decide_action("Write an email about Q3 metrics. Subject: Q3 Update", contexts=ctx)
    assert act == "format_email"
    assert params.get("length") in {"short", "long"}
    assert params.get("subject") == "Q3 Update"


def test_controller_slack_detection():
    ctx = [{"text": "some context"}]
    act, params = decide_action("Post a short slack update about launch", contexts=ctx)
    assert act == "format_slack"
    assert params.get("length") == "short"


def test_controller_summarize_detection_by_keyword():
    ctx = [{"text": "A lot of context"}]
    act, params = decide_action("Please summarize the findings", contexts=ctx)
    assert act == "summarize"
    assert params.get("length") in {"short", "long"}


def test_controller_summarize_detection_by_length():
    ctx = [{"text": "Context"}]
    long_query = "This is a very long request " + ("x" * 400)
    act, params = decide_action(long_query, contexts=ctx)
    assert act == "summarize"


def test_controller_optional_llm_override(monkeypatch):
    ctx = [{"text": "Context"}]

    # Force the optional LLM path to return a specific decision
    from agent import controller as ctl

    def fake_llm_decide(query, contexts, pref="auto"):
        return ("format_slack", {"length": "short"})

    monkeypatch.setattr(ctl, "_optional_llm_decide", fake_llm_decide)

    config = SimpleNamespace(USE_OPTIONAL_LLM=True, OPTIONAL_LLM_PREFERENCE="gpt4all")
    act, params = ctl.decide_action("Anything", contexts=ctx, config=config)
    assert act == "format_slack"
    assert params.get("length") == "short"
