"""LiteLLM-based provider — single interface to 100+ models."""
from __future__ import annotations
import asyncio
from typing import AsyncIterator
import litellm
from straw_hats.core.logging import get_logger
from straw_hats.providers.base import BaseProvider, CompletionRequest, CompletionChunk
from straw_hats.config.settings import ProviderConfig

log = get_logger("straw_hats.providers.litellm")


class LiteLLMProvider(BaseProvider):
    """Wraps LiteLLM for all LLM calls with retry and streaming."""

    def __init__(self, config: ProviderConfig) -> None:
        self.config = config
        self._models = config.models
        # Set API key/endpoint for this provider
        if config.api_key:
            litellm.api_key = config.api_key
        if config.endpoint:
            litellm.api_base = config.endpoint

    async def complete(self, request: CompletionRequest) -> AsyncIterator[CompletionChunk]:
        """Stream completion chunks from LLM with 3-retry exponential backoff."""
        messages = [m.model_dump(exclude_none=True) for m in request.messages]
        retries = 3
        for attempt in range(retries):
            try:
                response = await litellm.acompletion(
                    model=request.model,
                    messages=messages,
                    temperature=request.temperature,
                    max_tokens=request.max_tokens,
                    stream=request.stream,
                    tools=request.tools,
                    api_key=self.config.api_key,
                    api_base=self.config.endpoint,
                )
                if request.stream:
                    async for chunk in response:
                        delta = chunk.choices[0].delta
                        yield CompletionChunk(
                            delta=delta.content or "",
                            finish_reason=chunk.choices[0].finish_reason,
                            tool_calls=getattr(delta, "tool_calls", None),
                        )
                else:
                    content = response.choices[0].message.content or ""
                    yield CompletionChunk(delta=content, finish_reason="stop")
                return  # success — exit retry loop
            except Exception as e:
                log.warning(f"LLM call attempt {attempt+1}/{retries} failed: {e}")
                if attempt < retries - 1:
                    await asyncio.sleep(2 ** attempt)  # exponential backoff
                else:
                    log.error(f"LLM call failed after {retries} attempts: {e}")
                    yield CompletionChunk(delta=f"[Error: {e}]", finish_reason="error")

    async def test_connection(self) -> bool:
        """Quick health check — send a tiny prompt."""
        try:
            response = await litellm.acompletion(
                model=self._models[0] if self._models else "gpt-3.5-turbo",
                messages=[{"role": "user", "content": "ping"}],
                max_tokens=5,
                api_key=self.config.api_key,
                api_base=self.config.endpoint,
            )
            return True
        except Exception as e:
            log.error(f"Connection test failed for {self.config.name}: {e}")
            return False

    def list_models(self) -> list[str]:
        return self._models
