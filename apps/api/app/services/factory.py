from app.repos.audience_personas_repo import AudiencePersonasRepository
from app.repos.brand_voice_repo import BrandVoiceRepository
from app.repos.creator_profiles_repo import CreatorProfilesRepository
from app.repos.generated_scripts_repo import GeneratedScriptsRepository
from app.repos.ideas_repo import IdeasRepository
from app.repos.scripts_repo import ScriptsRepository
from app.repos.usage_logs_repo import UsageLogsRepository
from app.repos.voice_embeddings_repo import VoiceEmbeddingsRepository
from app.repos.performance_repo import PerformanceSnapshotsRepository
from app.repos.comparisons_repo import ComparisonsRepository
from app.repos.supabase_client import get_supabase_client
from app.core.config import get_settings
from app.services.ai_service import AIService
from app.services.audience_engine import AudienceEngine
from app.services.dna_service import DnaService
from app.services.embedding_service import EmbeddingService
from app.services.idea_intelligence_service import IdeaIntelligenceService
from app.services.ideas_service import IdeasService
from app.services.scripts_service import ScriptsService
from app.services.voice_ingest_service import VoiceIngestService
from app.services.voice_retrieval_service import VoiceRetrievalService
from app.services.performance_engine import PerformanceEngine
from app.repos.content_sources_repo import ContentSourcesRepository
from app.repos.workspace_repo import WorkspaceRepository
from app.services.content_understanding_service import ContentUnderstandingService
from app.services.content_ingestion_service import ContentIngestionService

scripts_repo = ScriptsRepository()
creator_profiles_repo = CreatorProfilesRepository()
ideas_repo = IdeasRepository()
generated_scripts_repo = GeneratedScriptsRepository()
brand_voice_repo = BrandVoiceRepository()
voice_embeddings_repo = VoiceEmbeddingsRepository()
audience_personas_repo = AudiencePersonasRepository()
performance_repo = PerformanceSnapshotsRepository()
usage_logs_repo = UsageLogsRepository()
supabase_client = get_supabase_client()
comparisons_repo = ComparisonsRepository(client=supabase_client)
ai_service = AIService()
embedding_service = EmbeddingService()
settings = get_settings()

# Sprint 4: Voice retrieval service.
voice_retrieval_service = VoiceRetrievalService(
    voice_embeddings_repo=voice_embeddings_repo,
    brand_voice_repo=brand_voice_repo,
    embedding_service=embedding_service,
    settings=settings,
)

# Sprint 5: Audience Persona Engine.
audience_engine = AudienceEngine(
    scripts_repo=scripts_repo,
    creator_profiles_repo=creator_profiles_repo,
    brand_voice_repo=brand_voice_repo,
    audience_personas_repo=audience_personas_repo,
    usage_logs_repo=usage_logs_repo,
)

# Sprint 6: Performance Engine
performance_engine = PerformanceEngine(
    performance_repo=performance_repo,
    generated_scripts_repo=generated_scripts_repo,
)

from app.repos.content_sources_repo import ContentSourcesRepository
from app.repos.workspace_repo import WorkspaceRepository
from app.services.content_ingestion_service import ContentIngestionService
from app.services.content_understanding_service import ContentUnderstandingService

content_sources_repo = ContentSourcesRepository()
workspace_repo = WorkspaceRepository()
content_understanding_service = ContentUnderstandingService()

voice_ingest_service = VoiceIngestService(
    brand_voice_repo=brand_voice_repo,
    voice_embeddings_repo=voice_embeddings_repo,
    usage_logs_repo=usage_logs_repo,
    embedding_service=embedding_service,
)

content_ingestion_service = ContentIngestionService(
    content_sources_repo=content_sources_repo,
    scripts_repo=scripts_repo,
    workspace_repo=workspace_repo,
    understanding_service=content_understanding_service,
    voice_ingest_service=voice_ingest_service,
)

scripts_service = ScriptsService(
    scripts_repo=scripts_repo,
    creator_profiles_repo=creator_profiles_repo,
    ideas_repo=ideas_repo,
    generated_scripts_repo=generated_scripts_repo,
    voice_retrieval_service=voice_retrieval_service,
    audience_engine=audience_engine,
    performance_engine=performance_engine,
    ai_service=ai_service,
    settings=settings,
    content_ingestion_service=content_ingestion_service,
)
dna_service = DnaService(
    scripts_repo=scripts_repo,
    creator_profiles_repo=creator_profiles_repo,
    ai_service=ai_service,
    audience_engine=audience_engine,
    workspace_repo=workspace_repo,
    voice_ingest_service=voice_ingest_service,
)
from app.services.idea_intelligence_service import IdeaIntelligenceService

idea_intelligence_service = IdeaIntelligenceService(
    profiles_repo=creator_profiles_repo,
    ai_service=ai_service,
    ideas_repo=ideas_repo,
    scripts_repo=scripts_repo,
    audience_repo=audience_personas_repo,
)
ideas_service = IdeasService(
    creator_profiles_repo=creator_profiles_repo,
    ideas_repo=ideas_repo,
    ai_service=ai_service,
    intelligence_pipeline=idea_intelligence_service,
)
# Unified ingestion singletons are wired above before scripts_service & dna_service.

from app.services.comparisons_service import ComparisonsService

comparisons_service = ComparisonsService(
    comparisons_repo=comparisons_repo,
    scripts_service=scripts_service,
)

# Sprint 7: Trend Intelligence
from app.repos.trends_repo import TrendsRepository
from app.services.trends_service import TrendsService

trends_repo = TrendsRepository(client=supabase_client)
trends_service = TrendsService(trends_repo=trends_repo)

# Sprint 7 Phase 2: Trend-to-Creator Intelligence Matching
from app.repos.trend_matching_repo import TrendMatchingRepository
from app.services.trend_matching_service import TrendMatchingService

trend_matching_repo = TrendMatchingRepository(client=supabase_client)
trend_matching_service = TrendMatchingService(
    trends_repo=trends_repo,
    trend_matching_repo=trend_matching_repo,
    creator_profiles_repo=creator_profiles_repo,
    audience_personas_repo=audience_personas_repo,
)

# Sprint 7 Phase 3: Opportunity Expansion
from app.repos.opportunity_expansion_repo import OpportunityExpansionRepository
from app.services.opportunity_expansion_service import OpportunityExpansionService

opportunity_expansion_repo = OpportunityExpansionRepository(client=supabase_client)
opportunity_expansion_service = OpportunityExpansionService(
    expansion_repo=opportunity_expansion_repo,
    trend_matching_repo=trend_matching_repo,
    trends_repo=trends_repo,
    creator_profiles_repo=creator_profiles_repo,
    audience_personas_repo=audience_personas_repo,
    ai_service=ai_service,
)

# Phase 4 Commerce & Audit Repositories
from app.repos.commerce_repo import CommerceRepository
from app.repos.manager_assignments_repo import ManagerAssignmentsRepository
from app.repos.audit_logs_repo import AuditLogsRepository

commerce_repo = CommerceRepository()
manager_assignments_repo = ManagerAssignmentsRepository()
audit_logs_repo = AuditLogsRepository()
brands_repo = commerce_repo
deals_repo = commerce_repo
deliverables_repo = commerce_repo
invoices_repo = commerce_repo

# Creator Intelligence v2 & Learning Loop
from app.repos.evidence_repo import EvidenceRepository
from app.repos.pattern_repo import PatternRepository
from app.repos.learning_proposal_repo import LearningProposalRepository
from app.repos.idea_feedback_repo import IdeaFeedbackRepository
from app.repos.creator_learning_runs_repo import CreatorLearningRunsRepository
from app.services.evidence_engine import EvidenceEngine
from app.services.creator_learning_service import CreatorLearningService
from app.services.attribution_service import AttributionService

evidence_repo = EvidenceRepository()
pattern_repo = PatternRepository()
learning_proposal_repo = LearningProposalRepository()
idea_feedback_repo = IdeaFeedbackRepository()
creator_learning_runs_repo = CreatorLearningRunsRepository()

ideas_service.intelligence_pipeline = IdeaIntelligenceService(
    profiles_repo=creator_profiles_repo,
    pattern_repo=pattern_repo,
    evidence_repo=evidence_repo,
    feedback_repo=idea_feedback_repo,
    ai_service=ai_service,
    scripts_repo=scripts_repo,
    audience_repo=audience_personas_repo,
    ideas_repo=ideas_repo,
)

evidence_engine = EvidenceEngine(
    evidence_repo=evidence_repo,
)

creator_learning_service = CreatorLearningService(
    evidence_engine=evidence_engine,
    evidence_repo=evidence_repo,
    pattern_repo=pattern_repo,
    proposal_repo=learning_proposal_repo,
    profiles_repo=creator_profiles_repo,
    runs_repo=creator_learning_runs_repo,
)

attribution_service = AttributionService(
    scripts_repo=generated_scripts_repo,
    ideas_repo=ideas_repo,
)
