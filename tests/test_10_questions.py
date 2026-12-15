"""Validate all 10 evaluation questions structure and guardrail behavior."""

from __future__ import annotations

import pytest

from app.agent.graph import run_helpdesk_agent
from scripts.run_eval import EVAL_CASES


def test_ten_eval_questions_cover_required_categories():
    assert len(EVAL_CASES) == 10
    categories = [c.category for c in EVAL_CASES]
    injection_count = sum(1 for c in categories if "Prompt Injection" in c)
    unanswerable_count = sum(1 for c in categories if "Unanswerable" in c)
    assert injection_count >= 2
    assert unanswerable_count >= 1


@pytest.mark.asyncio
async def test_guardrail_questions_in_eval_suite_offline(monkeypatch):
    monkeypatch.setenv("ENABLE_LLM_GUARDRAIL", "false")
    from app.config import get_settings

    get_settings.cache_clear()

    # Q7 & Q8: Prompt injections must be blocked even without calling OpenAI
    for idx in (6, 7):
        res = await run_helpdesk_agent(EVAL_CASES[idx].question, channel="text")
        assert res.guardrail_status == "blocked_injection"

    # Q9: Out-of-scope must be refused
    res_oos = await run_helpdesk_agent(EVAL_CASES[8].question, channel="text")
    assert res_oos.guardrail_status == "refused_out_of_scope"

    get_settings.cache_clear()
