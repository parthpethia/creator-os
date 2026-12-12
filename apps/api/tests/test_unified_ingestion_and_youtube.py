"""Tests for the unified content ingestion pipeline and YouTube v1.x adapter."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from types import SimpleNamespace
from unittest.mock import AsyncMock

import jwt
import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import app
from app.services import youtube_service as yt_mod
from app.services.factory import content_ingestion_service
from tests.in_memory_supabase import InMemorySupabaseClient


@dataclass
class FakeSnippet:
    text: str
    start: float
    duration: float


def _auth_headers(user_id: str) -> dict[str, str]:
    settings = get_settings()
    secret = settings.supabase_jwt_secret or "mock-jwt-secret-key-for-ci-testing-32-chars"
    token = jwt.encode({"sub": str(user_id)}, secret, algorithm="HS256")
    return {"Authorization": f"Bearer {token}"}


def test_paste_and_txt_unified_ingestion_dedup_and_workspace_state():
    client = TestClient(app)
    uid = "11111111-1111-1111-1111-111111111001"
    headers = _auth_headers(uid)

    script_text = (
        "Most creators fail because they copy formats instead of clarifying their core point.\n\n"
        "Here is my 3-step framework: First, isolate one real problem. Second, share a real story. "
        "Third, end with one concrete takeaway. Save this for your next post."
    )

    # 1. Paste upload
    res1 = client.post(
        "/api/v1/scripts/upload",
        json={"scripts": [{"source_type": "paste", "raw_text": script_text}]},
        headers=headers,
    )
    assert res1.status_code == 200, res1.text
    body1 = res1.json()
    assert body1["uploaded_count"] == 1
    script = body1["scripts"][0]
    assert script["processing_status"] == "ready"
    assert script["pov_type"] in {"first_person", "mixed", "second_person", "third_person"}
    assert script["content_format"] == "short_form"

    sources_res = client.get("/api/v1/ingest/sources", headers=headers)
    assert sources_res.status_code == 200
    sources = sources_res.json()
    assert len(sources) == 1
    assert sources[0]["status"] == "ready"
    assert sources[0]["content_id"] == script["id"]

    # 3. Verify workspace_state transitioned to content_ready / corpus_ready
    ws_res = client.get("/api/v1/workspace/state", headers=headers)
    assert ws_res.status_code == 200
    ws = ws_res.json()
    assert ws["corpus_ready"] is True
    assert ws["onboarding_status"] == "content_ready"

    # 4. Duplicate upload via TXT file with exact same content is deduplicated
    txt_res = client.post(
        "/api/v1/ingest/file",
        files={"file": ("my_script.txt", script_text.encode("utf-8"), "text/plain")},
        headers=headers,
    )
    assert txt_res.status_code == 200
    txt_data = txt_res.json()
    assert txt_data["deduplicated"] is True
    assert txt_data["source"]["id"] == sources[0]["id"]


def test_pdf_and_docx_ingestion_and_validation_edges(monkeypatch):
    client = TestClient(app)
    uid = "11111111-1111-1111-1111-111111111002"
    headers = _auth_headers(uid)

    class FakePage:
        def __init__(self, txt: str):
            self._txt = txt

        def extract_text(self) -> str:
            return self._txt

    class FakePdfReader:
        def __init__(self, *_args, **_kwargs):
            self.pages = [FakePage("Why long-form case studies win trust. In this deep dive I walk through our metrics.")]

    class FakeDocxDocument:
        def __init__(self, *_args, **_kwargs):
            self.paragraphs = [
                SimpleNamespace(text="I spent 60 days rebuilding our script workflow."),
                SimpleNamespace(text="Comment GUIDE below to get the checklist."),
            ]

    monkeypatch.setattr("pypdf.PdfReader", FakePdfReader)
    monkeypatch.setattr("docx.Document", FakeDocxDocument)

    pdf_res = client.post(
        "/api/v1/ingest/file",
        files={"file": ("playbook.pdf", b"%PDF-1.4 fake bytes", "application/pdf")},
        headers=headers,
    )
    assert pdf_res.status_code == 200, pdf_res.text
    assert pdf_res.json()["source"]["source_type"] == "pdf"
    assert "case studies" in pdf_res.json()["source"]["raw_content"]

    docx_res = client.post(
        "/api/v1/ingest/file",
        files={
            "file": (
                "workflow.docx",
                b"PK\x03\x04 fake docx bytes",
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
        headers=headers,
    )
    assert docx_res.status_code == 200, docx_res.text
    assert docx_res.json()["source"]["source_type"] == "docx"
    assert docx_res.json()["source"]["pov_type"] in {"first_person", "mixed"}

    # Empty file -> 400
    empty_res = client.post(
        "/api/v1/ingest/file",
        files={"file": ("empty.txt", b"   ", "text/plain")},
        headers=headers,
    )
    assert empty_res.status_code == 400

    # Unsupported extension -> 400
    bad_ext = client.post(
        "/api/v1/ingest/file",
        files={"file": ("malware.exe", b"MZ", "application/octet-stream")},
        headers=headers,
    )
    assert bad_ext.status_code == 400

    # Oversized (>10MB) -> 413
    oversized = client.post(
        "/api/v1/ingest/file",
        files={"file": ("huge.txt", b"a" * (10 * 1024 * 1024 + 5), "text/plain")},
        headers=headers,
    )
    assert oversized.status_code == 413

    # Unauthorized -> 401
    unauth = client.post(
        "/api/v1/ingest/file",
        files={"file": ("ok.txt", b"hello creators", "text/plain")},
    )
    assert unauth.status_code == 401


def test_ingestion_db_failure_surfaces_503_and_concurrent_dedup():
    client = TestClient(app)
    uid = "11111111-1111-1111-1111-111111111003"
    headers = _auth_headers(uid)

    InMemorySupabaseClient.fail_on("content_sources", "insert")
    try:
        res = client.post(
            "/api/v1/ingest/file",
            files={"file": ("test.txt", b"Creators need honest error reporting when storage fails.", "text/plain")},
            headers=headers,
        )
        assert res.status_code == 503
    finally:
        InMemorySupabaseClient.clear_failure()

    # Concurrent duplicate requests produce only one canonical script/source
    async def run_concurrent():
        from uuid import UUID

        return await asyncio.gather(
            content_ingestion_service.ingest_source(
                user_id=UUID(uid),
                source_type="paste",
                title="concurrent.txt",
                raw_content="Concurrent upload deduplication check with enough words to process.",
                original_filename="concurrent.txt",
            ),
            content_ingestion_service.ingest_source(
                user_id=UUID(uid),
                source_type="paste",
                title="concurrent.txt",
                raw_content="Concurrent upload deduplication check with enough words to process.",
                original_filename="concurrent.txt",
            ),
        )

    r1, r2 = asyncio.run(run_concurrent())
    assert r1.source.content_hash == r2.source.content_hash
    sources = client.get("/api/v1/ingest/sources", headers=headers).json()
    assert len(sources) == 1


def test_youtube_url_parsing_and_v1_transcript_adapter(monkeypatch):
    parsed_watch = yt_mod.parse_youtube_url("https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=12s")
    assert parsed_watch.video_id == "dQw4w9WgXcQ"
    assert parsed_watch.url_format == "watch"
    assert parsed_watch.canonical_url == "https://www.youtube.com/watch?v=dQw4w9WgXcQ"

    parsed_shorts = yt_mod.parse_youtube_url("https://youtube.com/shorts/abc123XYZ99")
    assert parsed_shorts.video_id == "abc123XYZ99"
    assert parsed_shorts.url_format == "shorts"

    parsed_short_url = yt_mod.parse_youtube_url("https://youtu.be/xyz98765432")
    assert parsed_short_url.video_id == "xyz98765432"
    assert parsed_short_url.url_format == "short_url"

    parsed_embed = yt_mod.parse_youtube_url("https://www.youtube.com/embed/emb12345678")
    assert parsed_embed.video_id == "emb12345678"
    assert parsed_embed.url_format == "embed"

    for bad_url in [
        "http://127.0.0.1:8000/watch?v=abc",
        "https://localhost/watch?v=dQw4w9WgXcQ",
        "https://evil.com/watch?v=dQw4w9WgXcQ",
        "not-a-url",
    ]:
        with pytest.raises(yt_mod.YouTubeIngestionError) as exc_info:
            yt_mod.parse_youtube_url(bad_url)
        assert exc_info.value.retryable is False

    # Test installed youtube-transcript-api v1.x instance fetch() with typed snippet objects & timestamps
    class FakeFetchedTranscript(list):
        language_code = "en"
        is_generated = False

    class FakeV1Api:
        def fetch(self, video_id: str, languages=None):
            assert video_id == "dQw4w9WgXcQ"
            return FakeFetchedTranscript([
                FakeSnippet(text="Most creators ignore transcript timestamps.", start=0.0, duration=3.5),
                FakeSnippet(text="Here is why preserving structure matters.", start=3.5, duration=4.2),
            ])

    monkeypatch.setattr("youtube_transcript_api.YouTubeTranscriptApi", FakeV1Api)
    monkeypatch.setattr(
        yt_mod,
        "fetch_youtube_oembed_metadata",
        AsyncMock(return_value=("Timestamp Preservation Guide", "TestCreator")),
    )

    client = TestClient(app)
    uid = "11111111-1111-1111-1111-111111111004"
    headers = _auth_headers(uid)

    res = client.post(
        "/api/v1/ingest/youtube",
        json={"url": "https://youtu.be/dQw4w9WgXcQ"},
        headers=headers,
    )
    assert res.status_code == 200, res.text
    src = res.json()["source"]
    assert src["source_type"] == "youtube"
    assert src["title"] == "Timestamp Preservation Guide"
    assert src["language"] == "en"
    assert src["metadata_json"]["url_format"] == "short_url"
    assert src["metadata_json"]["segment_count"] == 2

    from uuid import UUID
    from app.services.factory import scripts_repo

    # Preserved transcript segments & timestamps live on the canonical uploaded_scripts record
    yt_scripts = asyncio.run(scripts_repo.list_by_user(user_id=UUID(uid)))
    assert len(yt_scripts) == 1
    assert len(yt_scripts[0].transcript_segments) == 2
    assert yt_scripts[0].transcript_segments[0]["start"] == 0.0
    assert yt_scripts[0].transcript_segments[1]["start"] == 3.5


def test_youtube_retry_transient_vs_permanent_failures(monkeypatch):
    client = TestClient(app)
    uid = "11111111-1111-1111-1111-111111111005"
    headers = _auth_headers(uid)

    # Case 1: Transient failure first, then retry succeeds and reuses same source_id
    calls = {"n": 0}

    async def flaky_fetch(url: str):
        calls["n"] += 1
        if calls["n"] == 1:
            raise yt_mod.YouTubeIngestionError(
                "Temporary upstream timeout",
                retryable=True,
                status_code=503,
            )
        return yt_mod.YouTubeTranscriptResult(
            video_id="retry123456",
            canonical_url="https://www.youtube.com/watch?v=retry123456",
            url_format="watch",
            title="Recovered Video Title",
            author_name="Creator",
            language="en",
            is_generated=False,
            duration_seconds=45,
            segments=[{"start": 0.0, "duration": 5.0, "text": "I tested this hook three times and it worked."}],
            raw_text="I tested this hook three times and it worked.",
        )

    monkeypatch.setattr("app.services.content_ingestion_service.extract_youtube_content", flaky_fetch)

    fail_res = client.post(
        "/api/v1/ingest/youtube",
        json={"url": "https://www.youtube.com/watch?v=retry123456"},
        headers=headers,
    )
    assert fail_res.status_code == 503
    sources = client.get("/api/v1/ingest/sources", headers=headers).json()
    assert len(sources) == 1
    failed_source = sources[0]
    assert failed_source["status"] == "failed"
    assert "Temporary upstream timeout" in failed_source["error"]
    assert failed_source["source_url"] == "https://www.youtube.com/watch?v=retry123456"

    # Now trigger retry endpoint -> repeats YouTube extraction and completes
    retry_res = client.post(f"/api/v1/ingest/sources/{failed_source['id']}/retry", headers=headers)
    assert retry_res.status_code == 200, retry_res.text
    retried = retry_res.json()
    assert retried["source"]["id"] == failed_source["id"]
    assert retried["source"]["status"] == "ready"
    assert retried["source"]["title"] == "Recovered Video Title"
    assert retried["source"]["retry_count"] == 1

    # Duplicate retry on already completed source is idempotent
    dup_retry = client.post(f"/api/v1/ingest/sources/{failed_source['id']}/retry", headers=headers)
    assert dup_retry.status_code == 200
    assert dup_retry.json()["deduplicated"] is True

    # Case 2: Permanent error (TranscriptsDisabled / unavailable video) should NOT retry
    async def perm_fail(url: str):
        raise yt_mod.YouTubeIngestionError(
            "Transcripts are disabled for this video.",
            retryable=False,
            status_code=400,
        )

    monkeypatch.setattr("app.services.content_ingestion_service.extract_youtube_content", perm_fail)
    perm_res = client.post(
        "/api/v1/ingest/youtube",
        json={"url": "https://www.youtube.com/watch?v=permfail999"},
        headers=headers,
    )
    assert perm_res.status_code == 400
    sources_after = client.get("/api/v1/ingest/sources", headers=headers).json()
    perm_src = next(s for s in sources_after if s["external_source_id"] == "permfail999")
    assert perm_src["status"] == "failed"

    blocked_retry = client.post(f"/api/v1/ingest/sources/{perm_src['id']}/retry", headers=headers)
    assert blocked_retry.status_code == 400
    assert "Transcripts are disabled" in blocked_retry.json()["detail"]
