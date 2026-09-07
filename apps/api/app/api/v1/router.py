from fastapi import APIRouter

from app.api.v1.endpoints import audience, commerce, dna, eval, ideas, scripts, voice, performance, comparisons, telemetry, trends, trend_matching, opportunity_expansion, agents, platform_auth, support, ai_health, workspace, ingestion, health, repurpose, analytics, cron

router = APIRouter()


@router.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


router.include_router(scripts.router)
router.include_router(repurpose.router)
router.include_router(dna.router)
router.include_router(ideas.router)
router.include_router(voice.router)
router.include_router(audience.router)
router.include_router(performance.router)
router.include_router(comparisons.router)
router.include_router(telemetry.router)
router.include_router(trends.router)
router.include_router(trend_matching.router)
router.include_router(opportunity_expansion.router)
router.include_router(agents.router)
router.include_router(platform_auth.router)
router.include_router(eval.router, prefix="/eval", tags=["eval"])
router.include_router(commerce.router, prefix="/commerce", tags=["commerce"])
router.include_router(support.router)
router.include_router(ai_health.router)
router.include_router(workspace.router)
router.include_router(ingestion.router)
router.include_router(health.router)
router.include_router(analytics.router)
router.include_router(cron.router)



