import pytest
import os
import sys
from pathlib import Path

# Provide mock environment variables for test collection and execution
os.environ["SUPABASE_URL"] = "https://mock-project.supabase.co"
os.environ["SUPABASE_SERVICE_ROLE_KEY"] = "mock-service-role-key-for-ci-testing"
os.environ["SUPABASE_JWT_SECRET"] = "mock-jwt-secret-key-for-ci-testing-32-chars"
os.environ["ENVIRONMENT"] = "test"
os.environ["AI_PROVIDER"] = "mock"
os.environ["GROQ_API_KEY"] = ""
os.environ["OPENAI_API_KEY"] = ""
os.environ["ANTHROPIC_API_KEY"] = ""
os.environ["GOOGLE_API_KEY"] = ""

# Ensure app module is importable in tests
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# Wire deterministic in-memory Supabase table simulator ONLY for the offline CI fixture.
if os.environ.get("SUPABASE_URL") == "https://mock-project.supabase.co":
    from tests.in_memory_supabase import InMemorySupabaseClient
    from app.repos.supabase_client import SupabaseRepoClient

    _shared_fake_client = InMemorySupabaseClient()

    @classmethod  # type: ignore[misc]
    def _fake_from_settings(cls) -> SupabaseRepoClient:
        return cls(client=_shared_fake_client)  # type: ignore[arg-type]

    SupabaseRepoClient.from_settings = _fake_from_settings  # type: ignore[method-assign]

try:
    from app.core.config import get_settings
    get_settings.cache_clear()
except Exception:
    pass


@pytest.fixture(autouse=True)
def reset_in_memory_stores():
    """Reset all in-memory repository fallback stores and dependency overrides before each test to guarantee test isolation."""
    try:
        from tests.in_memory_supabase import InMemorySupabaseClient
        InMemorySupabaseClient.reset()
    except Exception:
        pass
    try:
        from app.main import app
        app.dependency_overrides.clear()
    except Exception:
        pass

    try:
        from app.repos.usage_logs_repo import _in_memory_usage_logs
        _in_memory_usage_logs.clear()
    except Exception:
        pass

    try:
        from app.repos.publication_receipts_repo import _in_memory_receipts_store
        _in_memory_receipts_store.clear()
    except Exception:
        pass

    try:
        from app.repos.manager_assignments_repo import _in_memory_manager_assignments
        _in_memory_manager_assignments.clear()
    except Exception:
        pass

    try:
        from app.repos.eval_results_repo import _in_memory_eval_results_store
        _in_memory_eval_results_store.clear()
    except Exception:
        pass

    try:
        from app.repos import commerce_repo
        commerce_repo._in_memory_brands.clear()
        commerce_repo._in_memory_deals.clear()
        commerce_repo._in_memory_deliverables.clear()
        commerce_repo._in_memory_invoices.clear()
        commerce_repo._in_memory_payout_details.clear()
    except Exception:
        pass

    try:
        from app.repos.audit_logs_repo import _in_memory_audit_logs
        _in_memory_audit_logs.clear()
    except Exception:
        pass

    try:
        from app.services import dna_service
        dna_service._in_memory_profiles.clear()
        dna_service._in_memory_versions.clear()
    except Exception:
        pass

    try:
        from app.services.publishing_service import _mock_platform_published_posts
        _mock_platform_published_posts.clear()
    except Exception:
        pass

    try:
        from app.services.alert_manager_service import alert_manager
        alert_manager.clear_alerts()
    except Exception:
        pass

    try:
        from app.repos.scripts_repo import ScriptsRepository
        ScriptsRepository._in_memory_store.clear()
    except Exception:
        pass

    try:
        from app.repos.ideas_repo import IdeasRepository
        IdeasRepository._in_memory_store.clear()
    except Exception:
        pass

    try:
        from app.repos.generated_scripts_repo import GeneratedScriptsRepository
        GeneratedScriptsRepository._in_memory_store.clear()
    except Exception:
        pass

    try:
        from app.repos.platform_connections_repo import PlatformConnectionsRepository
        PlatformConnectionsRepository._in_memory_store.clear()
    except Exception:
        pass

    try:
        from app.repos.evidence_repo import EvidenceRepository
        EvidenceRepository.clear_memory_store()
    except Exception:
        pass

    try:
        from app.repos.pattern_repo import PatternRepository
        PatternRepository.clear_memory_store()
    except Exception:
        pass

    try:
        from app.repos.learning_proposal_repo import LearningProposalRepository
        LearningProposalRepository.clear_memory_store()
    except Exception:
        pass

    try:
        from app.repos.idea_feedback_repo import IdeaFeedbackRepository
        IdeaFeedbackRepository.clear_memory_store()
    except Exception:
        pass

    try:
        from app.repos.creator_learning_runs_repo import CreatorLearningRunsRepository
        CreatorLearningRunsRepository.clear_memory_store()
    except Exception:
        pass
