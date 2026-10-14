"""Map provider exceptions to short user-facing text. Never echoes the provider's message (it can carry request data)."""

import openai
from langchain_typesafe.client import (
    TypeSafeAPIConnectionError,
    TypeSafeAPIError,
    TypeSafeAPITimeoutError,
    TypeSafeAuthenticationError,
    TypeSafePermissionDeniedError,
    TypeSafeRateLimitError,
)

KEY = "OpenRouter rejected the API key. Check OPENROUTER_API_KEY in .env and restart the app."
DENIED = "OpenRouter refused this model for your key (guardrail or account setting). Check the model settings in .env."
RATE = "OpenRouter's rate limit was reached. Wait a minute and try again."
CREDITS = "The OpenRouter credits are used up. Top up the key or use another one."
TIMEOUT = "The model did not answer in time. Please try again."
OFFLINE = "Cannot reach OpenRouter. Check your internet connection and try again."
SERVER = "OpenRouter had a server error. Please try again in a moment."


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
        if status == 402:
            return CREDITS
        if status and status >= 500:
            return SERVER
    return f"Something went wrong while answering ({type(error).__name__}). Please try again."
