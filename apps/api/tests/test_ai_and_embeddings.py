import pytest
from uuid import uuid4

from app.schemas.scripts import UploadedScriptOut
from app.services.ai_service import AIService
from app.services.embedding_service import EmbeddingService


class TestAIService:
    @pytest.mark.asyncio
    async def test_mock_fallback_surfaces_generation_source(self):
        service = AIService()
        user_id = uuid4()

        scripts = [
            UploadedScriptOut(
                user_id=user_id,
                source_type="paste",
                raw_text="How to build content systems and scale your audience using frameworks.",
            )
        ]

        profile = await service.analyze_creator_dna(user_id, scripts)
        assert profile is not None
        assert profile.generation_source in ("mock", "live")
        assert profile.confidence_score > 0

        ideas = await service.generate_ideas(user_id, profile, count=3, goal="growth")
        assert len(ideas) == 3
        for idea in ideas:
            assert idea.generation_source in ("mock", "live")

        script = await service.generate_script(
            user_id=user_id,
            idea_id=uuid4(),
            selected_format="short-form",
            make_more_viral=True,
            make_more_authority_driven=False,
        )
        assert script is not None
        assert script.generation_source in ("mock", "live")
        assert "hook" in script.structure_json.get("sections", [])[0].lower()


class TestEmbeddingService:
    def test_embedding_dimensions_and_meta(self):
        service = EmbeddingService()
        text = "Strategic content frameworks for audience building"

        vector, source, tokens = service.get_embedding_with_meta(text)
        assert len(vector) == 1536
        assert source in ("mock", "live")
        assert tokens > 0

    def test_generate_batch(self):
        service = EmbeddingService()
        texts = ["Text one", "Text two"]
        batch = service.generate_batch(texts)
        assert len(batch) == 2
        assert len(batch[0]) == 1536
        assert len(batch[1]) == 1536
