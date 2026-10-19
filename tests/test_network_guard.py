import asyncio

import httpx
import pytest


def test_unmocked_openrouter_call_fails_loudly(no_model_network):
    """#57 (Sprint 1 review): a forgotten mock must fail the test, not bill a request."""
    with pytest.raises(RuntimeError, match="unmocked network call in an offline test"):
        httpx.Client().get("https://openrouter.ai/api/v1/models")
    assert no_model_network == ["GET openrouter.ai/api/v1/models"]
    no_model_network.clear()  # recorded on purpose; don't fail this test at teardown


async def _async_get():
    async with httpx.AsyncClient() as client:
        await client.get("https://openrouter.ai/api/v1/models")


def test_async_clients_are_guarded_too(no_model_network):
    with pytest.raises(RuntimeError, match="unmocked network call"):
        asyncio.run(_async_get())
    no_model_network.clear()


def test_jev_http_stack_is_guarded_too(no_model_network):
    """Final review 7.10: langchain_typesafe uses httpx2, a separate stack the first guard missed."""
    import httpx2

    with pytest.raises(RuntimeError, match="unmocked network call"):
        httpx2.Client().get("https://openrouter.ai/api/v1/systemone")
    no_model_network.clear()
