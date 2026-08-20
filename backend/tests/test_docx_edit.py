"""End-to-end DOCX edit-and-download test (the critical §6 flow), Ollama mocked."""

from __future__ import annotations

from io import BytesIO

from app import db, intent
from app.models import IntentResult


def _upload_docx(client, docx_bytes, name="policy.docx"):
    resp = client.post(
        "/ingest",
        files=[("files", (name, docx_bytes, "application/octet-stream"))],
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body[0]["ok"], body
    return body[0]["document"]["id"]


def test_docx_edit_and_regenerate_flow(client, docx_bytes, monkeypatch):
    doc_id = _upload_docx(client, docx_bytes)

    # Original on disk (byte-identical) — capture for later comparison.
    row = db.get_document(doc_id)
    with open(row["stored_path"], "rb") as fh:
        original_bytes = fh.read()
    assert original_bytes == docx_bytes

    instruction = "change every 2025 to 2026 and rewrite the introduction"

    def _fake_classify(message, documents, history):
        return IntentResult(
            intent="EDIT_REQUEST", target_document=doc_id, instruction=instruction
        )

    monkeypatch.setattr(intent, "classify", _fake_classify)

    # 1) Plan the edit -> diff + job id, original untouched.
    resp = client.post("/chat", json={"message": instruction})
    assert resp.status_code == 200, resp.text
    plan = resp.json()
    assert plan["type"] == "edit_plan"
    assert plan["diff_text"] and plan["diff_text"] != "(no textual changes detected)"
    job_id = plan["job_id"]

    with open(row["stored_path"], "rb") as fh:
        assert fh.read() == original_bytes, "original must remain unchanged after planning"

    # 2) Confirm -> download URL.
    resp = client.post("/chat", json={"confirm_job_id": job_id})
    assert resp.status_code == 200, resp.text
    confirmed = resp.json()
    assert confirmed["type"] == "edit_confirmed"
    assert confirmed["download_url"] == f"/download/{job_id}"

    # 3) Download -> a valid, edited DOCX.
    resp = client.get(f"/download/{job_id}")
    assert resp.status_code == 200, resp.text
    import docx

    document = docx.Document(BytesIO(resp.content))
    full_text = "\n".join(p.text for p in document.paragraphs)
    assert "2025" not in full_text
    assert "2026" in full_text
    # Structure preserved: headings still present.
    headings = [p.text for p in document.paragraphs if (p.style.name or "").startswith("Heading")]
    assert any("Introduction" in h for h in headings)

    # Original still intact after the whole flow.
    with open(row["stored_path"], "rb") as fh:
        assert fh.read() == original_bytes
