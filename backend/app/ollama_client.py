"""Ollama HTTP client — the ONLY outbound network target.

Direct ``httpx`` calls to ``settings.ollama_base_url``. Model tags always come
from settings (never hardcoded). Every function is module-level so tests can
monkeypatch them without a live server.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import httpx

from .config import settings

# Reasonable timeouts: fast connect, generous read for streaming generation.
_CONNECT_TIMEOUT = 5.0
_READ_TIMEOUT = 300.0


class OllamaModelMissing(Exception):
    """Raised when a required model is not present on the Ollama server."""


def _base_url() -> str:
    return settings.ollama_base_url.rstrip("/")


def check_connectivity() -> dict[str, Any]:
    """GET /api/tags. Never raises — returns ``reachable=False`` on any error."""
    result: dict[str, Any] = {
        "reachable": False,
        "models": [],
        "gen_present": False,
        "embed_present": False,
    }
    try:
        with httpx.Client(timeout=_CONNECT_TIMEOUT) as client:
            resp = client.get(f"{_base_url()}/api/tags")
            resp.raise_for_status()
            data = resp.json()
    except Exception:
        return result

    names = [m.get("name", "") for m in data.get("models", [])]
    # Ollama tags may include an implicit ":latest"; compare loosely.
    bare = {n.split(":")[0] for n in names}
    result["reachable"] = True
    result["models"] = names
    result["gen_present"] = _model_matches(settings.gen_model, names, bare)
    result["embed_present"] = _model_matches(settings.embed_model, names, bare)
    return result


def _model_matches(wanted: str, names: list[str], bare: set[str]) -> bool:
    if wanted in names:
        return True
    if ":" not in wanted and wanted in bare:
        return True
    # wanted has a tag but server may list "name:latest" for a bare pull.
    if wanted.split(":")[0] in bare:
        return True
    return False


def require_models() -> None:
    """Raise :class:`OllamaModelMissing` listing any missing configured model."""
    info = check_connectivity()
    if not info["reachable"]:
        raise OllamaModelMissing("Ollama is not reachable at " + _base_url())
    missing = []
    if not info["gen_present"]:
        missing.append(settings.gen_model)
    if not info["embed_present"]:
        missing.append(settings.embed_model)
    if missing:
        raise OllamaModelMissing("missing model(s): " + ", ".join(missing))


def embed(texts: list[str]) -> list[list[float]]:
    """Embed a batch of texts with ``settings.embed_model``.

    Tries the newer ``/api/embed`` endpoint first, falling back to the older
    ``/api/embeddings`` (one request per text) for compatibility.
    """
    if not texts:
        return []
    url_new = f"{_base_url()}/api/embed"
    url_old = f"{_base_url()}/api/embeddings"
    with httpx.Client(timeout=httpx.Timeout(_READ_TIMEOUT, connect=_CONNECT_TIMEOUT)) as client:
        try:
            resp = client.post(
                url_new, json={"model": settings.embed_model, "input": texts}
            )
            resp.raise_for_status()
            data = resp.json()
            if "embeddings" in data:
                return data["embeddings"]
        except httpx.HTTPStatusError:
            pass  # fall back to legacy endpoint

        embeddings: list[list[float]] = []
        for text in texts:
            resp = client.post(
                url_old, json={"model": settings.embed_model, "prompt": text}
            )
            resp.raise_for_status()
            embeddings.append(resp.json()["embedding"])
        return embeddings


def generate(
    messages: list[dict[str, str]] | None = None,
    prompt: str | None = None,
    options: dict[str, Any] | None = None,
) -> str:
    """Non-streaming completion via /api/chat (used by intent + edit rewrite)."""
    payload = _chat_payload(messages, prompt, options, stream=False)
    with httpx.Client(timeout=httpx.Timeout(_READ_TIMEOUT, connect=_CONNECT_TIMEOUT)) as client:
        resp = client.post(f"{_base_url()}/api/chat", json=payload)
        resp.raise_for_status()
        data = resp.json()
    return data.get("message", {}).get("content", "")


def generate_stream(
    messages: list[dict[str, str]] | None = None,
    prompt: str | None = None,
    options: dict[str, Any] | None = None,
) -> Iterator[str]:
    """Stream token deltas via /api/chat with ``stream=true``."""
    import json as _json

    payload = _chat_payload(messages, prompt, options, stream=True)
    with httpx.Client(timeout=httpx.Timeout(_READ_TIMEOUT, connect=_CONNECT_TIMEOUT)) as client:
        with client.stream("POST", f"{_base_url()}/api/chat", json=payload) as resp:
            resp.raise_for_status()
            for line in resp.iter_lines():
                if not line:
                    continue
                try:
                    obj = _json.loads(line)
                except ValueError:
                    continue
                delta = obj.get("message", {}).get("content", "")
                if delta:
                    yield delta
                if obj.get("done"):
                    break


def _chat_payload(
    messages: list[dict[str, str]] | None,
    prompt: str | None,
    options: dict[str, Any] | None,
    stream: bool,
) -> dict[str, Any]:
    if messages is None:
        if prompt is None:
            raise ValueError("either messages or prompt is required")
        messages = [{"role": "user", "content": prompt}]
    payload: dict[str, Any] = {
        "model": settings.gen_model,
        "messages": messages,
        "stream": stream,
    }
    if options:
        payload["options"] = options
    return payload
