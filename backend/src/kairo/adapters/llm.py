"""LLM narrators behind one OpenAI-compatible client, tried in order, with a disk cache.

The output is validated by core.explain.narrate; a failure anywhere falls back to the template.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import httpx

from kairo.core.explain import evidence_key

SYSTEM = (
    "You narrate business incidents. Use ONLY the facts in the JSON. Do not add metrics, numbers or causes. "
    "Use hedged wording ('consistent with', 'likely') unless confidence is High. Maximum 80 words, plain text."
)


class OpenAICompatExplainer:
    def __init__(self, base_url: str, api_key: str, model: str, timeout: float = 8.0) -> None:
        self.base_url, self.api_key, self.model, self.timeout = base_url.rstrip("/"), api_key, model, timeout

    def narrate(self, evidence: dict[str, Any]) -> str | None:
        r = httpx.post(
            f"{self.base_url}/chat/completions",
            headers={"Authorization": f"Bearer {self.api_key}"},
            json={"model": self.model, "temperature": 0.2, "max_tokens": 200,
                  "messages": [{"role": "system", "content": SYSTEM},
                               {"role": "user", "content": json.dumps(evidence)}]},
            timeout=self.timeout,
        )
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"]


class ChainExplainer:
    """First provider that answers wins; any error moves on to the next."""

    def __init__(self, providers: list[Any]) -> None:
        self.providers = providers

    def narrate(self, evidence: dict[str, Any]) -> str | None:
        for p in self.providers:
            try:
                out = p.narrate(evidence)
                if out:
                    return out
            except Exception:
                continue
        return None


class CachedExplainer:
    """Cache by evidence hash; optional JSON file makes a demo replayable offline."""

    def __init__(self, inner: Any, path: str | Path | None = None) -> None:
        self.inner, self.path = inner, Path(path) if path else None
        self.cache: dict[str, str] = {}
        if self.path and self.path.exists():
            self.cache = json.loads(self.path.read_text(encoding="utf-8"))

    def narrate(self, evidence: dict[str, Any]) -> str | None:
        key = evidence_key(evidence)
        if key in self.cache:
            return self.cache[key]
        out = self.inner.narrate(evidence) if self.inner else None
        if out:
            self.cache[key] = out
            if self.path:
                self.path.write_text(json.dumps(self.cache), encoding="utf-8")
        return out


def explainer_from_env() -> Any | None:
    """Groq -> Gemini (OpenAI-compatible endpoint) -> OpenRouter free. None if no keys are set."""
    providers: list[Any] = []
    if k := os.getenv("GROQ_API_KEY"):
        providers.append(OpenAICompatExplainer("https://api.groq.com/openai/v1", k,
                                               os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")))
    if k := os.getenv("GEMINI_API_KEY"):
        providers.append(OpenAICompatExplainer("https://generativelanguage.googleapis.com/v1beta/openai", k,
                                               os.getenv("GEMINI_MODEL", "gemini-flash-lite-latest")))
    if k := os.getenv("OPENROUTER_API_KEY"):
        providers.append(OpenAICompatExplainer("https://openrouter.ai/api/v1", k,
                                               os.getenv("OPENROUTER_MODEL", "openai/gpt-oss-20b:free")))
    if not providers:
        return None
    return CachedExplainer(ChainExplainer(providers), os.getenv("KAIRO_LLM_CACHE"))
