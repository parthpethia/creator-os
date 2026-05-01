from fastapi import APIRouter

from app.api.v1.endpoints import dna, ideas, scripts

router = APIRouter()


@router.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


router.include_router(scripts.router)
router.include_router(dna.router)
router.include_router(ideas.router)
