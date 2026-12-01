"""Bring-your-own-LLM client.

Supported providers (set LLM_PROVIDER in .env):
  * openai_compatible – OpenAI, Groq, OpenRouter, Together, DeepSeek, Mistral, LM Studio, Ollama …
  * gemini            – Google Gemini REST API
  * none              – disabled; callers fall back to extractive answers
"""
from __future__ import annotations

import json
import logging
import re

import httpx

from ..config import settings

log = logging.getLogger(__name__)


class LLMError(RuntimeError):
    pass


def is_enabled() -> bool:
    return settings.llm_enabled


def describe() -> dict:
    return {
        "enabled": settings.llm_enabled,
        "provider": settings.LLM_PROVIDER,
        "model": settings.LLM_MODEL if settings.llm_enabled else None,
        "base_url": settings.LLM_BASE_URL if settings.LLM_PROVIDER == "openai_compatible" else None,
    }


def chat(system: str, user: str, max_tokens: int | None = None, temperature: float | None = None, json_mode: bool = False) -> str:
    if not settings.llm_enabled:
        raise LLMError("No LLM configured. Set LLM_PROVIDER / LLM_API_KEY in backend/.env")
    max_tokens = max_tokens or settings.LLM_MAX_TOKENS
    temperature = settings.LLM_TEMPERATURE if temperature is None else temperature
    if settings.LLM_PROVIDER == "gemini":
        return _gemini(system, user, max_tokens, temperature, json_mode)
    return _openai_compatible(system, user, max_tokens, temperature, json_mode)


def _openai_compatible(system, user, max_tokens, temperature, json_mode) -> str:
    url = f"{settings.LLM_BASE_URL}/chat/completions"
    headers = {"Content-Type": "application/json"}
    if settings.LLM_API_KEY:
        headers["Authorization"] = f"Bearer {settings.LLM_API_KEY}"
    body = {
        "model": settings.LLM_MODEL,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if json_mode:
        body["response_format"] = {"type": "json_object"}
    try:
        r = httpx.post(url, headers=headers, json=body, timeout=120)
        if r.status_code == 400 and json_mode:  # some servers don't support response_format
            body.pop("response_format", None)
            r = httpx.post(url, headers=headers, json=body, timeout=120)
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"] or ""
    except httpx.HTTPStatusError as e:
        raise LLMError(f"LLM HTTP {e.response.status_code}: {e.response.text[:300]}") from e
    except Exception as e:
        raise LLMError(f"LLM request failed: {e}") from e


def _gemini(system, user, max_tokens, temperature, json_mode) -> str:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{settings.LLM_MODEL}:generateContent"
    gen_cfg = {"temperature": temperature, "maxOutputTokens": max_tokens}
    if json_mode:
        gen_cfg["responseMimeType"] = "application/json"
    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": [{"text": user}]}],
        "generationConfig": gen_cfg,
    }
    try:
        r = httpx.post(url, params={"key": settings.LLM_API_KEY}, json=body, timeout=120)
        r.raise_for_status()
        parts = r.json()["candidates"][0]["content"]["parts"]
        return "".join(p.get("text", "") for p in parts)
    except httpx.HTTPStatusError as e:
        raise LLMError(f"Gemini HTTP {e.response.status_code}: {e.response.text[:300]}") from e
    except Exception as e:
        raise LLMError(f"Gemini request failed: {e}") from e


def chat_json(system: str, user: str, max_tokens: int | None = None) -> dict:
    raw = chat(system, user + "\n\nRespond with valid JSON only.", max_tokens=max_tokens, temperature=0.2, json_mode=True)
    raw = raw.strip()
    raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw)
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", raw, re.S)
        if m:
            return json.loads(m.group(0))
        raise LLMError("LLM did not return valid JSON")
