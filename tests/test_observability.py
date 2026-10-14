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
