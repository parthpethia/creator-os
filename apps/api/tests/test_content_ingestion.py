import io
import pytest
from uuid import uuid4
import jwt
from fastapi.testclient import TestClient
import docx
import pypdf

from app.main import app
from app.core.config import get_settings
from app.services.content_ingestion_service import ContentIngestionService

client = TestClient(app)
test_user_id = uuid4()
settings = get_settings()
secret = settings.supabase_jwt_secret or "creator_os_default_secret_key_32bytes"
token = jwt.encode({"sub": str(test_user_id)}, secret, algorithm="HS256")
headers = {"Authorization": f"Bearer {token}"}


def create_sample_docx(text: str) -> bytes:
    doc = docx.Document()
    doc.add_paragraph(text)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def create_sample_pdf(text: str) -> bytes:
    writer = pypdf.PdfWriter()
    writer.add_blank_page(width=72, height=72)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


@pytest.mark.asyncio
async def test_youtube_url_parsing():
    service = ContentIngestionService()
    assert service.extract_youtube_video_id("dQw4w9WgXcQ") == "dQw4w9WgXcQ"
    assert service.extract_youtube_video_id("https://www.youtube.com/watch?v=dQw4w9WgXcQ") == "dQw4w9WgXcQ"
    assert service.extract_youtube_video_id("https://youtu.be/dQw4w9WgXcQ") == "dQw4w9WgXcQ"
    assert service.extract_youtube_video_id("https://www.youtube.com/shorts/dQw4w9WgXcQ") == "dQw4w9WgXcQ"


@pytest.mark.asyncio
async def test_docx_extraction_and_ingestion():
    service = ContentIngestionService()
    sample_text = "This is a strategic script created in Microsoft Word."
    docx_bytes = create_sample_docx(sample_text)
    extracted = service.extract_text_from_docx(docx_bytes)
    assert extracted == sample_text

    # Ingest source
    res = await service.ingest_source(
        user_id=test_user_id,
        source_type="docx",
        title="strategy_draft.docx",
        raw_content=extracted,
    )
    assert res.source.id is not None
    assert res.deduplicated is False

    # Second ingestion of the same text -> deduplicated
    res2 = await service.ingest_source(
        user_id=test_user_id,
        source_type="docx",
        title="strategy_draft_copy.docx",
        raw_content=extracted,
    )
    assert res2.deduplicated is True
    assert res2.source.id == res.source.id


def test_ingest_file_http_endpoint():
    sample_text = "Step 1: Focus on high-retention opening hooks.\nStep 2: Provide clear tactical models."
    file_payload = ("test_script.txt", io.BytesIO(sample_text.encode("utf-8")), "text/plain")
    r = client.post(
        "/api/v1/ingest/file",
        files={"file": file_payload},
        headers=headers,
    )
    assert r.status_code == 200
    data = r.json()
    assert data["source"]["title"] == "test_script.txt"
    assert data["deduplicated"] is False

    # List sources
    r_list = client.get("/api/v1/ingest/sources", headers=headers)
    assert r_list.status_code == 200
    sources = r_list.json()
    assert len(sources) >= 1
