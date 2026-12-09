"""A minimal client for any OpenAI-compatible `/chat/completions` endpoint, with tool calling.

No SDK: one `httpx` call, so switching provider is changing `LLM_BASE_URL`.
"""

import asyncio
from typing import Any

import httpx
from config import settings

_http = httpx.AsyncClient(timeout=httpx.Timeout(60, connect=10))


class LLMError(Exception):
    """The model could not be reached or answered with an error."""


async def chat(
    messages: list[dict[str, Any]], tools: list[dict[str, Any]] | None = None
) -> dict[str, Any]:
    """Return the assistant message (`content` and/or `tool_calls`). Retries once on 429/5xx/timeouts."""
    body: dict[str, Any] = {
        "model": settings.llm_model,
        "messages": messages,
        "temperature": 0.3,
    }
    if tools:
        body["tools"] = tools
    headers = (
        {"Authorization": f"Bearer {settings.llm_api_key}"}
        if settings.llm_api_key
        else {}
    )
    last: Exception | None = None
    for attempt in range(2):
        try:
            response = await _http.post(
                f"{settings.llm_base_url}/chat/completions", json=body, headers=headers
            )
            if response.status_code in (429, 500, 502, 503, 504) and attempt == 0:
                await asyncio.sleep(1.5)
                continue
            response.raise_for_status()
            return response.json()["choices"][0]["message"]
        except (httpx.HTTPError, KeyError, IndexError, ValueError) as e:
            last = e
            if attempt == 0:
                await asyncio.sleep(1.5)
    raise LLMError(f"LLM request failed: {last}")
