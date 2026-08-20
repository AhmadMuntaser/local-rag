"""Intent classifier: QUESTION vs EDIT_REQUEST.

Calls the LLM (non-streaming) with a strict JSON prompt, robustly parses the
result, and falls back to QUESTION on any parse failure. Target-document
resolution flags ambiguity so the chat router can ask rather than guess.
"""

from __future__ import annotations

import json
import re
from typing import Any

from . import ollama_client
from .models import DocumentOut, IntentResult

_CLASSIFIER_SYSTEM = (
    "You are an intent classifier for a document assistant. "
    "Given the user's message and the list of available documents, decide whether "
    "the user is asking a QUESTION about the documents or requesting an EDIT_REQUEST "
    "(a change to a document such as replacing text or rewriting a section). "
    'Respond with ONLY a JSON object: '
    '{"intent":"QUESTION|EDIT_REQUEST","target_document":"<doc_id or null>",'
    '"instruction":"<what to change, or empty>"}. '
    "Choose target_document from the provided document ids only; use null if unclear."
)

_JSON_OBJ = re.compile(r"\{.*\}", re.DOTALL)


def classify(
    message: str,
    documents: list[DocumentOut],
    history: list[dict[str, Any]] | None = None,
) -> IntentResult:
    """Classify a chat turn into an :class:`IntentResult`."""
    doc_lines = "\n".join(f"- id={d.id} filename={d.filename}" for d in documents) or "(none)"
    messages: list[dict[str, str]] = [{"role": "system", "content": _CLASSIFIER_SYSTEM}]
    for msg in history or []:
        role = msg.get("role", "user")
        if role in ("user", "assistant"):
            messages.append({"role": role, "content": msg.get("content", "")})
    messages.append(
        {
            "role": "user",
            "content": f"Available documents:\n{doc_lines}\n\nMessage: {message}",
        }
    )

    try:
        raw = ollama_client.generate(messages=messages)
        return _parse_intent(raw, message)
    except Exception:
        # Any LLM/parse failure defaults to a safe QUESTION.
        return IntentResult(intent="QUESTION", target_document=None, instruction=message)


def _parse_intent(raw: str, fallback_message: str) -> IntentResult:
    """Extract the first JSON object from model output and validate it."""
    text = raw.strip()
    # Tolerate ```json ... ``` fences.
    if "```" in text:
        text = text.replace("```json", "```")
        parts = text.split("```")
        for part in parts:
            if "{" in part:
                text = part
                break
    match = _JSON_OBJ.search(text)
    if not match:
        return IntentResult(intent="QUESTION", target_document=None, instruction=fallback_message)
    try:
        data = json.loads(match.group(0))
    except ValueError:
        return IntentResult(intent="QUESTION", target_document=None, instruction=fallback_message)

    intent = str(data.get("intent", "QUESTION")).upper()
    if intent not in ("QUESTION", "EDIT_REQUEST"):
        intent = "QUESTION"
    target = data.get("target_document")
    if target in ("null", "", "None"):
        target = None
    instruction = str(data.get("instruction") or "").strip() or fallback_message
    return IntentResult(intent=intent, target_document=target, instruction=instruction)  # type: ignore[arg-type]


def resolve_target(
    intent_result: IntentResult,
    documents: list[DocumentOut],
) -> tuple[str | None, bool]:
    """Resolve the target document id.

    Returns ``(doc_id, ambiguous)``. For an EDIT_REQUEST, if the target is
    null / unresolvable / matches multiple documents, ``ambiguous`` is True so
    the router asks the user rather than guessing.
    """
    if intent_result.intent != "EDIT_REQUEST":
        return None, False

    by_id = {d.id: d for d in documents}
    target = intent_result.target_document

    if target and target in by_id:
        return target, False

    if not documents:
        return None, True

    if len(documents) == 1:
        # Unambiguous: only one document to edit.
        return documents[0].id, False

    # Try a loose filename match from the instruction/target string.
    if target:
        matches = [d.id for d in documents if target.lower() in d.filename.lower()]
        if len(matches) == 1:
            return matches[0], False

    return None, True
