import httpx
import httpx2
import openai
import pytest
from langchain_typesafe.client import (
    TypeSafeAPIConnectionError,
    TypeSafeAPITimeoutError,
    TypeSafeAuthenticationError,
    TypeSafeRateLimitError,
)

from src.errors import friendly_error

REQUEST = httpx.Request("POST", "https://openrouter.ai/api/v1/chat/completions")


def status_error(cls, code):
    return cls(message="boom sk-or-secret", response=httpx.Response(code, request=REQUEST), body=None)


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (status_error(openai.AuthenticationError, 401), "OPENROUTER_API_KEY"),
        (status_error(openai.PermissionDeniedError, 403), "model"),
        (status_error(openai.RateLimitError, 429), "rate limit"),
        (status_error(openai.APIStatusError, 402), "credits"),
        (status_error(openai.InternalServerError, 502), "server error"),
        (openai.APITimeoutError(request=REQUEST), "in time"),
        (openai.APIConnectionError(request=REQUEST), "reach OpenRouter"),
        (TypeSafeAuthenticationError(401, None, httpx2.Headers()), "OPENROUTER_API_KEY"),
        (TypeSafeRateLimitError(429, None, httpx2.Headers()), "rate limit"),
        (TypeSafeAPITimeoutError(5.0), "in time"),
        (TypeSafeAPIConnectionError("c"), "reach OpenRouter"),
        (RuntimeError("x"), "RuntimeError"),
    ],
)
def test_errors_map_to_friendly_text(error, expected):
    text = friendly_error(error)
    assert expected.lower() in text.lower()
    assert "sk-or-secret" not in text  # never echo the provider's message


@pytest.mark.parametrize("error", [
    status_error(openai.NotFoundError, 404),
    openai.BadRequestError(message="no-such/model-xyz is not a valid model ID",
                           response=httpx.Response(400, request=REQUEST), body=None),
])
def test_unavailable_or_invalid_models_name_the_model_settings(error):
    """Final review I2: OpenRouter answers 404 for a blocked or unavailable model and 400 for an invalid id."""
    text = friendly_error(error)
    assert "ANSWER_MODEL" in text and "not available" in text


def test_other_bad_requests_stay_generic():
    error = openai.BadRequestError(message="context length exceeded", response=httpx.Response(400, request=REQUEST), body=None)
    assert "ANSWER_MODEL" not in friendly_error(error)


def test_model_errors_point_at_the_sidebar_switch_too():
    """Phase 6 review minor: with the switcher, the fix may be picking another model in the sidebar."""
    from src.errors import DENIED, UNAVAILABLE

    for text in (DENIED, UNAVAILABLE):
        assert "sidebar" in text and ".env" in text


@pytest.mark.parametrize(
    ("error", "unavailable"),
    [
        (status_error(openai.PermissionDeniedError, 403), True),
        (status_error(openai.NotFoundError, 404), True),
        (openai.BadRequestError(message="openai/gone is not a valid model ID", response=httpx.Response(400, request=REQUEST), body=None), True),
        (status_error(openai.RateLimitError, 429), False),
        (openai.APITimeoutError(request=REQUEST), False),
        (status_error(openai.InternalServerError, 500), False),
        (ValueError("x"), False),
    ],
)
def test_only_model_availability_errors_count_as_unavailable(error, unavailable):
    """#55: the fallback model is tried for a blocked or withdrawn model only, never for outages or limits."""
    from src.errors import is_model_unavailable

    assert is_model_unavailable(error) is unavailable


@pytest.mark.parametrize(
    "error",
    [
        openai.PermissionDeniedError(message="Your chosen model requires moderation and your input was flagged",
                                     response=httpx.Response(403, request=REQUEST), body=None),
        openai.BadRequestError(message="This model's maximum context length is 128000 tokens",
                               response=httpx.Response(400, request=REQUEST), body=None),
    ],
)
def test_content_problems_are_not_model_unavailability(error):
    """Final review 7.10: a flagged or over-long input must not be re-sent to another provider as a 'fallback'."""
    from src.errors import is_model_unavailable

    assert is_model_unavailable(error) is False
