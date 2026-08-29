import pytest
from uuid import uuid4
from fastapi.testclient import TestClient

from app.main import app
from app.core.token_encryption import encrypt_token, decrypt_token
from app.services.platform_analytics_service import YouTubeAnalyticsClient, PlatformMetricsIngestionService

client = TestClient(app)


class TestTokenEncryption:
    def test_encrypt_and_decrypt_token(self):
        original_token = "ya29.a0AfB_mock_youtube_token_123456789"
        encrypted = encrypt_token(original_token)
        assert encrypted is not None
        assert encrypted != original_token

        decrypted = decrypt_token(encrypted)
        assert decrypted == original_token


class TestYouTubeAnalyticsClient:
    def test_authorization_url(self):
        yt = YouTubeAnalyticsClient()
        url = yt.get_authorization_url(
            redirect_uri="http://localhost:3000/callback",
            state="test_state_123",
        )
        assert "accounts.google.com" in url
        assert "scope=" in url
        assert "state=test_state_123" in url

    @pytest.mark.asyncio
    async def test_mock_code_exchange(self):
        yt = YouTubeAnalyticsClient()
        result = await yt.exchange_code("auth_code_999", "http://localhost:3000/callback")
        assert result is not None
        assert "access_token" in result
        assert "refresh_token" in result

    @pytest.mark.asyncio
    async def test_fetch_video_statistics(self):
        yt = YouTubeAnalyticsClient()
        stats = await yt.fetch_video_statistics("mock_token", ["vid_101", "vid_102"])
        assert len(stats) == 2
        assert stats[0]["video_id"] == "vid_101"
        assert stats[0]["views"] > 0
        assert stats[0]["likes"] > 0


class TestPlatformEndpoints:
    def test_authorize_endpoint(self):
        from app.core.dependencies import get_current_user_id
        dummy_user = uuid4()
        app.dependency_overrides[get_current_user_id] = lambda: dummy_user
        try:
            response = client.get(
                "/api/v1/platforms/youtube/authorize?redirect_uri=http://localhost:3000/callback"
            )
            assert response.status_code == 200
            data = response.json()
            assert data["platform"] == "youtube"
            assert "authorization_url" in data
        finally:
            app.dependency_overrides.pop(get_current_user_id, None)

