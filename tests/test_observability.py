from types import SimpleNamespace

import pytest
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, LLMResult

from src import observability as obs


def test_turn_usage_sums_per_model_and_prices_it():
    usage = obs.TurnUsage()
    usage.add("openai/gpt-6-luna", 1000, 200)
    usage.add("openai/gpt-6-luna", 500, 100)
    assert usage.by_model == {"openai/gpt-6-luna": [1500, 300]}
    assert usage.total_tokens == 1800
    inp, out = obs.PRICES_PER_MTOK["openai/gpt-6-luna"]
    assert usage.cost == pytest.approx((1500 * inp + 300 * out) / 1e6)


def test_dated_model_names_match_their_price_and_unknown_models_make_cost_unknown():
    usage = obs.TurnUsage()
    usage.add("openai/gpt-6-luna-2026-09-01", 10, 10)
    assert usage.cost is not None
    usage.add("someone/unknown-model", 10, 10)
    assert usage.cost is None


def test_merge_adds_a_turn_to_the_session():
    session, turn = obs.TurnUsage(), obs.TurnUsage()
    turn.add("openai/gpt-6-luna", 10, 5)
    session.merge(turn)
    session.merge(turn)
    assert session.by_model == {"openai/gpt-6-luna": [20, 10]}


def test_callback_reads_usage_metadata_from_chat_results():
    usage = obs.TurnUsage()
    message = AIMessage(content="x", usage_metadata={"input_tokens": 7, "output_tokens": 3, "total_tokens": 10},
                        response_metadata={"model_name": "openai/gpt-6-luna"})
    obs.UsageCallback(usage).on_llm_end(LLMResult(generations=[[ChatGeneration(message=message)]]))
    assert usage.by_model == {"openai/gpt-6-luna": [7, 3]}


def test_classifier_usage_is_recorded_only_inside_recording():
    response = SimpleNamespace(model="typesafe/jev-1.13", usage=SimpleNamespace(input_tokens=40, output_tokens=2))
    obs.record_classifier(response)  # outside: ignored, no error
    usage = obs.TurnUsage()
    with obs.recording(usage):
        obs.record_classifier(response)
    obs.record_classifier(response)
    assert usage.by_model == {"typesafe/jev-1.13": [40, 2]}


def test_callback_takes_the_model_from_the_call_not_the_merged_stream_metadata():
    """Streamed chunks concatenate response_metadata strings: OpenRouter's model_name arrives doubled."""
    from uuid import uuid4

    usage = obs.TurnUsage()
    callback = obs.UsageCallback(usage)
    run_id = uuid4()
    callback.on_chat_model_start({}, [[]], run_id=run_id, invocation_params={"model": "openai/gpt-6-luna"})
    message = AIMessage(content="x", usage_metadata={"input_tokens": 7, "output_tokens": 3, "total_tokens": 10},
                        response_metadata={"model_name": "openai/gpt-6-lunaopenai/gpt-6-luna"})
    callback.on_llm_end(LLMResult(generations=[[ChatGeneration(message=message)]]), run_id=run_id)
    assert usage.by_model == {"openai/gpt-6-luna": [7, 3]}


def test_log_turn_writes_one_json_line_per_turn(tmp_path):
    import json

    obs.log_turn(tmp_path, turn_id="t1", session_id="s1", outcome="answered", latency_s=1.234, message_chars=20,
                 tools=[{"tool": "search_kb", "duration_s": 0.5, "ok": True}], tokens={"openai/gpt-6-luna": [10, 2]}, cost_usd=0.00001)
    obs.log_turn(tmp_path, turn_id="t2", session_id="s1", outcome="refused_injection", guard={"heuristics": ["override"]})
    lines = (tmp_path / "turns.jsonl").read_text(encoding="utf-8").splitlines()
    first, second = (json.loads(line) for line in lines)
    assert first["outcome"] == "answered" and first["tools"][0]["tool"] == "search_kb" and "ts" in first
    assert second["guard"]["heuristics"] == ["override"]


def test_log_turn_rejects_unknown_fields_so_bodies_cannot_slip_in(tmp_path):
    with pytest.raises(ValueError, match="question"):
        obs.log_turn(tmp_path, turn_id="t1", question="Was ist eine MaLo?")


def test_log_never_contains_the_api_key(tmp_path, api_key_env):
    from src.config import get_settings

    obs.log_turn(tmp_path, turn_id="t1", outcome="error", error_type="AuthenticationError")
    assert get_settings().openrouter_api_key.get_secret_value() not in (tmp_path / "turns.jsonl").read_text(encoding="utf-8")


def test_log_dir_default_is_under_the_project(api_key_env):
    from src.config import PROJECT_ROOT, Settings

    assert Settings(_env_file=None).log_dir == PROJECT_ROOT / "logs"


def test_turn_usage_is_safe_under_parallel_tool_threads():
    """Phase 5 review M4: parallel search_kb calls add usage from LangGraph worker threads."""
    import sys
    from concurrent.futures import ThreadPoolExecutor

    old = sys.getswitchinterval()
    sys.setswitchinterval(1e-6)  # switch threads as often as possible to expose a lost update
    try:
        usage = obs.TurnUsage()
        with ThreadPoolExecutor(8) as pool:
            list(pool.map(lambda _: usage.add("m", 1, 1), range(50000)))
    finally:
        sys.setswitchinterval(old)
    assert usage.by_model["m"] == [50000, 50000]


def test_every_selectable_answer_model_has_a_price(api_key_env):
    from src.config import Settings, answer_model_choices

    for model in answer_model_choices(Settings(_env_file=None)):
        assert obs.price_for(model) is not None, model


def test_every_model_in_a_fallback_order_has_a_price(api_key_env):
    from src.config import Settings, answer_model_choices, answer_models_with_fallback

    s = Settings(_env_file=None)
    for selected in answer_model_choices(s):
        for model in answer_models_with_fallback(s, selected):
            assert obs.price_for(model) is not None, model
