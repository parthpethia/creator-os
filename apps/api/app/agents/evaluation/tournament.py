"""Sprint 10: Tournament and comparative evaluation."""
from __future__ import annotations

from typing import Any

from app.agents.shared.evaluation.evaluator import HeuristicEvaluator


async def compare_candidates(
    candidate_a: dict[str, Any],
    candidate_b: dict[str, Any],
    *,
    context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Pairwise comparison using structured heuristics + engagement signals."""
    score_a = await _composite_score(candidate_a, context)
    score_b = await _composite_score(candidate_b, context)
    winner = "a" if score_a >= score_b else "b"
    return {
        "winner": winner,
        "score_a": round(score_a, 4),
        "score_b": round(score_b, 4),
        "margin": round(abs(score_a - score_b), 4),
        "rationale": f"Candidate {winner} leads on composite heuristic score",
    }


async def rank_outputs(
    candidates: list[dict[str, Any]],
    *,
    context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    scored: list[tuple[int, float]] = []
    for idx, cand in enumerate(candidates):
        scored.append((idx, await _composite_score(cand, context)))
    scored.sort(key=lambda t: t[1], reverse=True)
    return {
        "ranking": [
            {"index": idx, "score": round(score, 4), "rank": rank + 1}
            for rank, (idx, score) in enumerate(scored)
        ],
        "best_index": scored[0][0] if scored else None,
    }


async def tournament_select(
    candidates: list[dict[str, Any]],
    *,
    context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Single-elimination style pairwise tournament."""
    if not candidates:
        return {"winner_index": None, "rounds": []}
    pool = list(range(len(candidates)))
    rounds: list[dict[str, Any]] = []
    while len(pool) > 1:
        next_pool: list[int] = []
        round_matches: list[dict[str, Any]] = []
        for i in range(0, len(pool), 2):
            if i + 1 >= len(pool):
                next_pool.append(pool[i])
                continue
            a, b = pool[i], pool[i + 1]
            match = await compare_candidates(candidates[a], candidates[b], context=context)
            winner = a if match["winner"] == "a" else b
            next_pool.append(winner)
            round_matches.append({"a": a, "b": b, **match})
        rounds.append({"matches": round_matches})
        pool = next_pool
    winner = pool[0] if pool else None
    merged = None
    if winner is not None and len(candidates) >= 2:
        merged = merge_best_traits(candidates[winner], candidates)
    return {
        "winner_index": winner,
        "winner": candidates[winner] if winner is not None else None,
        "rounds": rounds,
        "merged_traits": merged,
    }


def merge_best_traits(primary: dict[str, Any], all_candidates: list[dict[str, Any]]) -> dict[str, Any]:
    """Merge strongest hook from pool into primary script payload."""
    merged = dict(primary)
    best_hook = None
    best_strength = 0.0
    for cand in all_candidates:
        script = cand.get("script") or {}
        hook = script.get("hook") if isinstance(script, dict) else None
        if not isinstance(hook, dict):
            continue
        strength = float(hook.get("estimated_strength", hook.get("hook_strength", 0)) or 0)
        if strength > best_strength:
            best_strength = strength
            best_hook = hook
    if best_hook and isinstance(merged.get("script"), dict):
        merged["script"] = {**merged["script"], "hook": best_hook}
        meta = dict(merged.get("metadata") or {})
        meta["hook_strength"] = best_strength
        merged["metadata"] = meta
    merged["merge_note"] = "Combined best hook from tournament pool"
    return merged


async def _composite_score(content: dict[str, Any], context: dict[str, Any] | None) -> float:
    evaluator = HeuristicEvaluator()
    dims = ["hook_strength", "structure", "engagement_potential", "originality"]
    total = 0.0
    for dim in dims:
        r = await evaluator.evaluate(content, dim, context)
        total += r.score
    base = total / len(dims)
    meta = content.get("metadata") or {}
    retention = float(meta.get("estimated_retention_score", 0.5))
    return 0.7 * base + 0.3 * retention
