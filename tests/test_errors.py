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
