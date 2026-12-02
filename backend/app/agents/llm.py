"""
LangChain chat-model factory.

Provider is chosen from environment variables, in this order:
  AGENT_LLM_PROVIDER=openai|anthropic|nvidia (optional explicit choice)
  OPENAI_API_KEY        -> langchain_openai.ChatOpenAI (model: OPENAI_CHAT_MODEL, default gpt-4o-mini)
  ANTHROPIC_API_KEY     -> langchain_anthropic.ChatAnthropic (model: ANTHROPIC_CHAT_MODEL)
  NVIDIA_API_KEY        -> OpenAI-compatible NVIDIA NIM endpoint (model: NVIDIA_CHAT_MODEL, e.g. a Nemotron model)

If no key is configured or the package is missing, returns None and every agent
falls back to deterministic, evidence-only behaviour (no fabricated text).
"""

from __future__ import annotations

import os
from typing import Any, Optional


def _key(name: str) -> str:
    v = os.getenv(name, "").strip()
    return "" if (not v or v.startswith("your_")) else v


def get_chat_model(model_override: Optional[str] = None, temperature: float = 0.2) -> Optional[Any]:
    provider = os.getenv("AGENT_LLM_PROVIDER", "").strip().lower()
    try:
        if provider in ("", "openai") and _key("OPENAI_API_KEY"):
            from langchain_openai import ChatOpenAI
            return ChatOpenAI(model=model_override or os.getenv("OPENAI_CHAT_MODEL", "gpt-4o-mini"),
                              temperature=temperature, timeout=30, max_retries=2, api_key=_key("OPENAI_API_KEY"))
        if provider in ("", "anthropic") and _key("ANTHROPIC_API_KEY"):
            from langchain_anthropic import ChatAnthropic  # optional dependency
            return ChatAnthropic(model=model_override or os.getenv("ANTHROPIC_CHAT_MODEL", "claude-sonnet-5-5"),
                                 temperature=temperature, timeout=30, max_retries=2, api_key=_key("ANTHROPIC_API_KEY"))
        if provider in ("", "nvidia") and _key("NVIDIA_API_KEY"):
            from langchain_openai import ChatOpenAI
            return ChatOpenAI(model=model_override or os.getenv("NVIDIA_CHAT_MODEL", "nvidia/llama-3.3-nemotron-super-49b-v1"),
                              base_url=os.getenv("NVIDIA_BASE_URL", "https://integrate.api.nvidia.com/v1"),
                              temperature=temperature, timeout=45, max_retries=2, api_key=_key("NVIDIA_API_KEY"))
    except Exception as exc:
        print(f"[agents.llm] chat model unavailable: {exc}")
    return None


def llm_status() -> dict:
    m = get_chat_model()
    return {
        "configured": m is not None,
        "provider_class": type(m).__name__ if m is not None else None,
        "model": getattr(m, "model_name", None) or getattr(m, "model", None),
    }
