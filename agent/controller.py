"""
What was failing previously: No controller existed to decide which tool to use, leading to ad-hoc flows and unclear behavior.
What this file provides: A deterministic, Windows-friendly controller that chooses summarize/format_email/format_slack/clarify based on rules, with an optional LLM override if available and configured.
Commands to test this file: `pytest -q tests/test_controller.py`

Explain like I'm 12:
This is a traffic cop: it reads your request and points it to the right helper—summarize, email, slack, or ask for more info.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


# NOTE: We avoid importing a real Config to keep this module standalone for now.
# Later, config.py will provide this dataclass. We mirror key flags here.
@dataclass
class _ConfigLike:
    USE_OPTIONAL_LLM: bool = False
    OPTIONAL_LLM_PREFERENCE: str = "auto"  # "gpt4all" | "llama_cpp" | "auto"


def _contains_any(text: str, keywords: List[str]) -> bool:
    t = text.lower()
    return any(k in t for k in keywords)


def _extract_subject(query: str) -> Optional[str]:
    """Naively extract an email subject if the query includes a subject hint.

    WHY naive: Fast and dependency-free; enough for test/demo. Later we can
    upgrade to a proper parser. If not found, return None.
    """
    m = re.search(r"subject\s*:\s*(.+)$", query, flags=re.IGNORECASE)
    return m.group(1).strip() if m else None


def _detect_length(query: str) -> str:
    qs = query.lower()
    if any(w in qs for w in ["short", "brief", "tl;dr", "tldr", "quick"]):
        return "short"
    if any(w in qs for w in ["long", "detailed", "comprehensive", "thorough"]):
        return "long"
    return "short"


def _rule_based_decision(query: str, contexts: List[Dict]) -> Tuple[str, Dict]:
    """Primary, deterministic decision logic.

    Priority:
    - If contexts empty: clarify.
    - Email triggers: "email", "subject", "write an email" -> format_email
    - Slack triggers: "slack", "short slack", "dm" -> format_slack
    - Summarize triggers: "summarize" or long query
    - Default: summarize (if contexts present), else clarify
    """
    q = query.strip()
    ql = q.lower()

    has_contexts = any((c.get("text") or "").strip() for c in contexts)
    if not has_contexts:
        # WHY: Without context, most tools produce low-value output. Ask to clarify.
        return "clarify", {"reason": "No retrieved context available"}

    # Email
    if _contains_any(ql, ["email", "subject", "write an email", "draft an email", "compose an email"]):
        subject = _extract_subject(q)
        length = _detect_length(q)
        return "format_email", {"subject": subject, "length": length}

    # Slack
    if _contains_any(ql, ["slack", "short slack", "dm", "standup update", "status update"]):
        length = _detect_length(q)
        return "format_slack", {"length": length}

    # Summarize
    if "summarize" in ql or len(q) > 200:
        length = _detect_length(q)
        return "summarize", {"length": length}

    # Default fallback
    return "summarize", {"length": "short"}


def _optional_llm_decide(query: str, contexts: List[Dict], pref: str = "auto") -> Optional[Tuple[str, Dict]]:
    """Try a tiny LLM-based decision if the optional backend is available.

    Important: The rule-based path remains primary. This is only used if
    enabled and imports succeed. If unavailable, returns None.
    """
    prompt = (
        "Decide the best action for the user request. Options: summarize, format_email, format_slack, clarify.\n"
        f"User query: {query}\n"
        f"Has contexts: {bool(contexts)}\n"
        "Answer with a JSON object {\"action\": <option>, \"params\": {}}."
    )

    def _parse_resp(txt: str) -> Optional[Tuple[str, Dict]]:
        import json

        try:
            data = json.loads(txt.strip())
            act = str(data.get("action", "")).strip()
            params = data.get("params", {}) or {}
            if act in {"summarize", "format_email", "format_slack", "clarify"}:
                return act, params
        except Exception:
            return None
        return None

    # Try preferred backend
    backends = [pref] if pref in {"gpt4all", "llama_cpp"} else ["gpt4all", "llama_cpp"]
    for b in backends:
        try:
            if b == "gpt4all":
                from gpt4all import GPT4All  # type: ignore

                # NOTE: This expects a local model to be available; if not, this will raise.
                model = GPT4All("ggml-gpt4all-j-v1.3-groovy")
                with model.chat_session():
                    resp = model.generate(prompt, max_tokens=128)
                parsed = _parse_resp(resp)
                if parsed:
                    return parsed
            elif b == "llama_cpp":
                from llama_cpp import Llama  # type: ignore

                llm = Llama(model_path="./models/llama.bin")
                out = llm(prompt=prompt, max_tokens=128)
                text = out.get("choices", [{}])[0].get("text", "")
                parsed = _parse_resp(text)
                if parsed:
                    return parsed
        except Exception as exc:
            # WHY: Optional dependency or model missing—log and continue.
            logger.info(
                "Optional LLM backend '%s' unavailable or failed (%s). See optional-requirements.txt and scripts/install_optional_tools.ps1 for help.",
                b,
                exc,
            )
            continue
    return None


def decide_action(query: str, contexts: List[Dict], config: Optional[_ConfigLike] = None) -> Tuple[str, Dict]:
    """Return (action_name, params) for the given query and contexts.

    Primary path is deterministic rule-based logic. If `config.USE_OPTIONAL_LLM`
    is True and an optional backend is importable, a small LLM can be consulted.
    """
    # 1) Rule-based decision (deterministic, fast, zero-cost)
    action, params = _rule_based_decision(query, contexts)

    # 2) Optional LLM override if explicitly enabled
    if config and getattr(config, "USE_OPTIONAL_LLM", False):
        preference = getattr(config, "OPTIONAL_LLM_PREFERENCE", "auto")
        llm_choice = _optional_llm_decide(query, contexts, pref=preference)
        if llm_choice:
            return llm_choice

    return action, params


__all__ = ["decide_action"]
