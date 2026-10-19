"""Map provider exceptions to short user-facing text. Never echoes the provider's message (it can carry request data)."""

import openai
from langchain_typesafe.client import (
    TypeSafeAPIConnectionError,
    TypeSafeAPIError,
    TypeSafeAPITimeoutError,
    TypeSafeAuthenticationError,
    TypeSafeError,
    TypeSafePermissionDeniedError,
    TypeSafeRateLimitError,
)

KEY = "OpenRouter rejected the API key. Check OPENROUTER_API_KEY in .env and restart the app."
DENIED = (
    "OpenRouter refused this model for your key (guardrail or account setting). Pick another answer model in the sidebar, "
    "or change the model settings in .env and restart the app."
)
UNAVAILABLE = (
    "The configured model is not available for your OpenRouter key (blocked, unknown or without endpoint). "
    "Pick another answer model in the sidebar, or check ANSWER_MODEL, HELPER_MODEL and DECISION_MODEL in .env "
    "and restart the app."
)
RATE = "OpenRouter's rate limit was reached. Wait a minute and try again."
CREDITS = "The OpenRouter credits are used up. Top up the key or use another one."
TIMEOUT = "The model did not answer in time. Please try again."
OFFLINE = "Cannot reach OpenRouter. Check your internet connection and try again."
SERVER = "OpenRouter had a server error. Please try again in a moment."


def describe_error(error: BaseException) -> str:
    """For diagnostics shown in the UI (RAG steps): provider errors become friendly text, because their messages can
    carry request data; our own exceptions keep type and message, which is what makes them useful."""
    if isinstance(error, (openai.APIError, TypeSafeError)):
        return friendly_error(error)
    return f"{type(error).__name__}: {error}"


def is_model_unavailable(error: BaseException) -> bool:
    """A blocked, withdrawn or unknown model (#55): only then is the fallback answer model worth a try. Rate limits,
    timeouts, credits and server errors would fail the same way on the next model, or cost twice. Narrower than the
    DENIED/UNAVAILABLE messages: a moderation 403 or a context-length 400 is about the input, and re-sending that input
    to another provider would be wrong (final review 7.10)."""
    if not isinstance(error, openai.APIStatusError):
        return False
    text = str(getattr(error, "message", "")).lower()
    if error.status_code == 404:
        return True
    if error.status_code == 403:
        return not any(word in text for word in ("moderation", "flagged"))
    if error.status_code == 400:
        return any(word in text for word in ("not a valid model", "model_not_found", "no endpoints", "is not available"))
    return False


def friendly_error(error: BaseException) -> str:
    # Timeouts subclass connection errors in both SDKs, so they come first.
    if isinstance(error, (openai.APITimeoutError, TypeSafeAPITimeoutError)):
        return TIMEOUT
    if isinstance(error, (openai.APIConnectionError, TypeSafeAPIConnectionError)):
        return OFFLINE
    if isinstance(error, (openai.AuthenticationError, TypeSafeAuthenticationError)):
        return KEY
    if isinstance(error, (openai.PermissionDeniedError, TypeSafePermissionDeniedError)):
        return DENIED
    if isinstance(error, (openai.RateLimitError, TypeSafeRateLimitError)):
        return RATE
    if isinstance(error, (openai.APIStatusError, TypeSafeAPIError)):
        status = getattr(error, "status_code", None) or getattr(error, "status", None)
        # OpenRouter: 404 for a model that is blocked or has no endpoint, 400 for an invalid model id.
        if status == 404 or (status == 400 and "model" in str(getattr(error, "message", "")).lower()):
            return UNAVAILABLE
        if status == 402:
            return CREDITS
        if status and status >= 500:
            return SERVER
    return f"Something went wrong while answering ({type(error).__name__}). Please try again."
