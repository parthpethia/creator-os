from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.dependencies import get_current_user_id
from app.repos.supabase_client import RepositoryError
from app.schemas.dna import (
    CreatorProfileOut,
    CreatorProfileUpdateRequest,
    CreatorProfileVersionOut,
    DnaAnalyzeRequest,
    DnaAnalyzeResponse,
    DnaLatestResponse,
    DnaVersionsResponse,
)
from app.services.factory import dna_service

router = APIRouter(prefix="/dna", tags=["dna"])


@router.post("/analyze", response_model=DnaAnalyzeResponse)
async def analyze_dna(
    payload: DnaAnalyzeRequest,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> DnaAnalyzeResponse:
    try:
        profile, based_on_script_count, created_new, reused_existing, analysis_mode = await dna_service.analyze_with_meta(
            user_id=user_id,
            force=payload.force,
        )
        return DnaAnalyzeResponse(
            profile=profile,
            based_on_script_count=based_on_script_count,
            created_new_version=created_new,
            reused_existing=reused_existing,
            analysis_mode=analysis_mode,
        )
    except RepositoryError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Creator DNA persistence failed. Please retry.",
        ) from exc


@router.get("/latest", response_model=DnaLatestResponse)
async def latest_dna(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> DnaLatestResponse:
    try:
        profile = await dna_service.get_latest(user_id=user_id)
        return DnaLatestResponse(profile=profile)
    except RepositoryError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Creator profile continuity is temporarily unavailable",
        ) from exc


@router.patch("", response_model=CreatorProfileOut)
@router.patch("/", response_model=CreatorProfileOut, include_in_schema=False)
async def update_dna(
    payload: CreatorProfileUpdateRequest,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> CreatorProfileOut:
    """Update Creator DNA parameters, custom brand rules, avoid words, and preferred vocabulary."""
    return await dna_service.update_profile(user_id=user_id, req=payload)


@router.get("/versions", response_model=DnaVersionsResponse)
async def list_dna_versions(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> DnaVersionsResponse:
    """List historical versions of Creator DNA profile for authenticated user."""
    raw_versions = await dna_service.list_versions(user_id=user_id)
    parsed = []
    for r in raw_versions:
        ver_num = r.get("version") or r.get("profile_version") or 1
        prof = await dna_service.get_version(user_id=user_id, version=ver_num)
        if prof:
            parsed.append(
                CreatorProfileVersionOut(
                    version=ver_num,
                    created_at=str(r.get("created_at") or ""),
                    profile=prof,
                )
            )
    return DnaVersionsResponse(versions=parsed, total=len(parsed))


@router.get("/versions/{version}")
async def get_dna_version(
    version: int,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
):
    """Retrieve a specific historical version of Creator DNA profile."""
    profile = await dna_service.get_version(user_id=user_id, version=version)
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"DNA version {version} not found for this user",
        )
    return {"version": version, "profile": profile}


# --- Creator DNA v2 & Intelligence Endpoints ---

from app.schemas.creator_intelligence import DNAIntelligenceOverview
from app.services.factory import (
    audience_personas_repo,
    creator_learning_service,
    evidence_repo,
    pattern_repo,
    learning_proposal_repo,
    creator_learning_runs_repo,
)


@router.get("", response_model=DNAIntelligenceOverview)
@router.get("/", response_model=DNAIntelligenceOverview, include_in_schema=False)
async def get_dna_overview(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> DNAIntelligenceOverview:
    """Comprehensive Creator DNA v2: Declared Identity + Observed Behavior + Evidence + Proposals."""
    try:
        profile = await dna_service.get_latest(user_id=user_id)
    except RepositoryError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Creator DNA is temporarily unavailable.",
        ) from exc

    dna_json = dict(getattr(profile, "dna_json", None) or {}) if profile else {}
    format_dna = dict(dna_json.get("format_dna") or {})
    confidence_breakdown = dict(dna_json.get("confidence_breakdown") or {})
    analysis_meta = dict(dna_json.get("analysis_meta") or {})

    declared = {
        "tone": profile.tone if profile else None,
        "hook_style": profile.hook_style if profile else None,
        "pacing": profile.pacing if profile else None,
        "cta_style": profile.cta_style if profile else None,
        "content_pillars": profile.content_pillars if profile else [],
        "brand_rules": getattr(profile, "brand_rules", []) if profile else [],
        "avoid_words": getattr(profile, "avoid_words", []) if profile else [],
        "preferred_words": getattr(profile, "preferred_words", []) if profile else [],
        "strategic_strengths": profile.strategic_strengths if profile else [],
        "opportunity_gaps": profile.opportunity_gaps if profile else [],
        "creator_rules_summary": profile.creator_rules_summary if profile else [],
        "preferred_content_style": getattr(profile, "preferred_content_style", None) if profile else None,
        "identity": dna_json.get("identity") or {},
        "voice": dna_json.get("voice") or {},
        "creative_patterns": dna_json.get("creative_patterns") or {},
        "preferences": dna_json.get("preferences") or {},
        "provenance": dna_json.get("provenance") or {},
    }

    # Fetch patterns
    all_patterns = await pattern_repo.list_by_user(user_id=user_id)
    working = [p for p in all_patterns if p.get("direction") == "POSITIVE"]
    weak = [p for p in all_patterns if p.get("direction") == "NEGATIVE"]
    emerging = [p for p in all_patterns if p.get("status") == "EMERGING"]

    # Active strategy derived from high-confidence patterns
    active_strategy = []
    for w in working:
        active_strategy.append({
            "type": "RECOMMENDATION",
            "action": f"Prioritize {w.get('statement')}",
            "confidence": w.get("confidence", 0.5),
            "evidence_count": w.get("observation_count", 0),
        })
    for wk in weak:
        active_strategy.append({
            "type": "GUARDRAIL",
            "action": f"Avoid {wk.get('statement')}",
            "confidence": wk.get("confidence", 0.5),
            "evidence_count": wk.get("observation_count", 0),
        })

    # Proposals
    proposals = await learning_proposal_repo.list_by_user(user_id=user_id, status="PENDING")
    evidence_count = await evidence_repo.count_by_user(user_id=user_id)
    recent_runs = await creator_learning_runs_repo.list_by_user(user_id=user_id, limit=5)

    audience_hypothesis = None
    try:
        persona = await audience_personas_repo.get_default(user_id=user_id)
        if persona is not None:
            audience_hypothesis = persona.model_dump(mode="json")
    except RepositoryError:
        audience_hypothesis = None

    return DNAIntelligenceOverview(
        declared_identity=declared,
        observed_behavior={
            "total_patterns_tracked": len(all_patterns),
            "working_patterns_count": len(working),
            "weak_patterns_count": len(weak),
            "status": "Active Intelligence" if profile else "Awaiting Content",
        },
        working_patterns=working,
        weak_patterns=weak,
        emerging_patterns=emerging,
        active_strategy=active_strategy,
        learning_proposals=proposals,
        dna_confidence_score=profile.confidence_score if profile else 0,
        profile_version=profile.profile_version if profile else 0,
        total_evidence_count=evidence_count,
        recent_runs=recent_runs,
        has_profile=profile is not None,
        preferred_content_style=getattr(profile, "preferred_content_style", None) if profile else None,
        dna_json=dna_json,
        format_dna=format_dna,
        confidence_breakdown=confidence_breakdown,
        analysis_meta=analysis_meta,
        audience_hypothesis=audience_hypothesis,
    )


@router.get("/patterns")
async def list_patterns(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    status: str | None = None,
    direction: str | None = None,
):
    """List detected patterns for this creator with underlying evidence count."""
    return await pattern_repo.list_by_user(user_id=user_id, status=status, direction=direction)


@router.get("/evidence")
async def list_evidence(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    metric: str | None = None,
    limit: int = 100,
):
    """List evidence observations comparing content to creator baselines."""
    return await evidence_repo.list_by_user(user_id=user_id, metric=metric, limit=limit)


@router.get("/proposals")
async def list_proposals(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    status: str | None = None,
):
    """List pending or historical learning proposals."""
    return await learning_proposal_repo.list_by_user(user_id=user_id, status=status)


@router.post("/proposals/{proposal_id}/approve")
async def approve_proposal(
    proposal_id: str,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
):
    """Approve a learning proposal and persist a new Creator DNA version."""
    result = await creator_learning_service.approve_proposal(user_id=user_id, proposal_id=proposal_id)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Proposal {proposal_id} not found or already reviewed",
        )
    return result


@router.post("/proposals/{proposal_id}/dismiss")
@router.post("/proposals/{proposal_id}/reject", include_in_schema=False)
async def dismiss_proposal(
    proposal_id: str,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
):
    """Dismiss a learning proposal without modifying DNA."""
    result = await creator_learning_service.dismiss_proposal(user_id=user_id, proposal_id=proposal_id)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Proposal {proposal_id} not found",
        )
    return result


@router.get("/learning")
async def get_learning_history(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
):
    """Fetch history of learning runs."""
    return await creator_learning_runs_repo.list_by_user(user_id=user_id)


@router.post("/learning/run")
async def run_learning(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
):
    """Trigger an on-demand learning loop to evaluate performance snapshots into DNA."""
    return await creator_learning_service.run_learning_loop(user_id=user_id)


