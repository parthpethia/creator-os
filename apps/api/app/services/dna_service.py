"""Hybrid Evidence-Based Creator DNA Service.

Combines per-content structural/style analysis with structured LLM semantic extraction
(and explicit deterministic fallback), separates global identity from short-form,
long-form, and POV-specific traits, tracks field-level provenance so manual creator
edits are preserved, computes multi-factor evidence confidence, and prevents
unnecessary version bumps via deterministic input fingerprinting + diff checks.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
from collections import Counter
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any
from uuid import UUID

from fastapi import HTTPException, status

from app.repos.creator_profiles_repo import CreatorProfilesRepository
from app.repos.scripts_repo import ScriptsRepository
from app.repos.supabase_client import RepositoryError
from app.repos.workspace_repo import WorkspaceRepository
from app.schemas.dna import CreatorProfileOut, CreatorProfileUpdateRequest
from app.schemas.scripts import UploadedScriptOut
from app.schemas.workspace import WorkspaceStateUpdateIn
from app.services.ai_service import AIService
from app.services.content_understanding_service import ContentUnderstandingService

if TYPE_CHECKING:
    from app.services.audience_engine import AudienceEngine

logger = logging.getLogger(__name__)

ANALYSIS_VERSION = "dna-v3.0"
SCHEMA_VERSION = "3.0"


class DnaService:
    def __init__(
        self,
        scripts_repo: ScriptsRepository,
        creator_profiles_repo: CreatorProfilesRepository,
        ai_service: AIService,
        audience_engine: AudienceEngine | None = None,
        workspace_repo: WorkspaceRepository | None = None,
        voice_ingest_service: Any | None = None,
        understanding_service: ContentUnderstandingService | None = None,
    ) -> None:
        self.scripts_repo = scripts_repo
        self.creator_profiles_repo = creator_profiles_repo
        self.ai_service = ai_service
        self.audience_engine = audience_engine
        self.workspace_repo = workspace_repo
        self.voice_ingest_service = voice_ingest_service
        self.understanding_service = understanding_service or ContentUnderstandingService()

    @staticmethod
    def _script_texts(scripts: list[UploadedScriptOut]) -> list[str]:
        return [s.raw_text.strip() for s in scripts if s.raw_text and s.raw_text.strip()]

    def _joined_text(self, scripts: list[UploadedScriptOut]) -> str:
        return "\n".join(self._script_texts(scripts)).lower()

    # ------------------------------------------------------------------
    # Deterministic heuristic extractors (fallback & measurable signals)
    # ------------------------------------------------------------------

    def analyze_tone(self, scripts: list[UploadedScriptOut]) -> str:
        text = self._joined_text(scripts)
        score_map = {
            "Educational": sum(text.count(k) for k in ["how to", "framework", "step", "lesson", "teach", "explain"]),
            "Bold": sum(text.count(k) for k in ["must", "stop", "never", "truth", "brutal", "wrong"]),
            "Analytical": sum(text.count(k) for k in ["because", "data", "metric", "system", "strategy", "evidence"]),
            "Conversational": sum(text.count(k) for k in ["you", "let's", "here's", "imagine", "we", "honestly"]),
            "Narrative": sum(text.count(k) for k in ["story", "when i", "last year", "remember", "journey"]),
        }
        ranked = [name for name, score in sorted(score_map.items(), key=lambda item: item[1], reverse=True) if score > 0]
        if not ranked:
            return "Educational, Analytical, Conversational"
        return ", ".join(ranked[:4])

    def analyze_hooks(self, scripts: list[UploadedScriptOut]) -> tuple[str, list[str]]:
        text = self._joined_text(scripts)
        patterns: list[str] = []
        if any(token in text for token in ["most creators", "nobody talks about", "you are doing this wrong", "stop doing"]):
            patterns.append("Contrarian opener")
        if any(token in text for token in ["if you", "the reason", "here is why", "because", "mistake"]):
            patterns.append("Problem-first framing")
        if any(token in text for token in ["in 7 days", "today you will", "result", "outcome", "double your"]):
            patterns.append("Outcome promise")
        if any(token in text for token in ["story", "when i", "once i", "last year", "the day i"]):
            patterns.append("Narrative lead")
        if "?" in text[:600]:
            patterns.append("Curiosity question")

        if not patterns:
            patterns = ["Direct framing"]

        primary = f"{patterns[0]} with {patterns[1].lower()}" if len(patterns) > 1 else patterns[0]
        return primary, patterns[:4]

    def analyze_pacing(self, scripts: list[UploadedScriptOut]) -> str:
        texts = self._script_texts(scripts)
        if not texts:
            return "Balanced and structured pacing"
        avg_words = sum(len(text.split()) for text in texts) / len(texts)
        short_sentences = sum(
            len(re.findall(r"\b\w+\b", sentence)) <= 12
            for text in texts
            for sentence in re.split(r"[.!?]", text)
            if sentence.strip()
        )
        long_sentences = sum(
            len(re.findall(r"\b\w+\b", sentence)) >= 24
            for text in texts
            for sentence in re.split(r"[.!?]", text)
            if sentence.strip()
        )
        if avg_words < 160 and short_sentences >= long_sentences:
            return "Fast hook, rapid delivery, high momentum"
        if avg_words > 360 or long_sentences > short_sentences:
            return "Deliberate depth with structured explanatory sections"
        return "Fast opening with structured educational depth"

    def analyze_cta(self, scripts: list[UploadedScriptOut]) -> str:
        text = self._joined_text(scripts)
        tactical_terms = sum(text.count(k) for k in ["comment", "save this", "try this", "download", "template", "dm me"])
        authority_terms = sum(text.count(k) for k in ["follow for", "subscribe", "next lesson", "i will share"])
        if authority_terms > tactical_terms:
            return "Authority-led CTA with ongoing learning loop"
        if tactical_terms > 0:
            return "Tactical action CTA with clear immediate step"
        return "Soft guidance CTA with strategic next action"

    def extract_content_pillars(self, scripts: list[UploadedScriptOut], top_n: int = 5) -> list[str]:
        pillar_dictionary = {
            "Productivity systems": ["productivity", "system", "workflow", "focus", "time", "automation"],
            "Creator strategy": ["creator", "content", "brand", "positioning", "niche", "channel"],
            "Audience growth": ["audience", "growth", "retention", "reach", "engagement", "views"],
            "Business and monetization": ["business", "offer", "revenue", "monetize", "income", "pricing"],
            "Execution frameworks": ["framework", "execute", "plan", "implementation", "action", "steps"],
            "Mindset and decision making": ["mindset", "decision", "clarity", "discipline", "confidence"],
        }
        text = self._joined_text(scripts)
        scored = [(pillar, sum(text.count(term) for term in terms)) for pillar, terms in pillar_dictionary.items()]
        ranked = [pillar for pillar, score in sorted(scored, key=lambda item: item[1], reverse=True) if score > 0]
        if not ranked:
            return ["Creator strategy", "Execution frameworks"]
        return ranked[:top_n]

    def derive_strategic_strengths(self, tone: str, hook_patterns: list[str], pacing: str) -> list[str]:
        strengths = []
        if "Contrarian opener" in hook_patterns or "Outcome promise" in hook_patterns or "Curiosity question" in hook_patterns:
            strengths.append("Strong opening hooks that earn attention quickly")
        if "Educational" in tone or "Analytical" in tone:
            strengths.append("Clear educational framing with strategic clarity")
        if "structured" in pacing.lower() or "depth" in pacing.lower():
            strengths.append("Reliable narrative structure that supports audience trust")
        if not strengths:
            strengths.append("Consistent instructional voice")
        return strengths[:4]

    def derive_opportunity_gaps(self, tone: str, hook_patterns: list[str], pacing: str) -> list[str]:
        gaps: list[str] = []
        if "Conversational" not in tone:
            gaps.append("Increase conversational texture for stronger emotional resonance")
        if "Narrative lead" not in hook_patterns:
            gaps.append("Test story-led openings alongside direct framing")
        if "Fast" in pacing:
            gaps.append("Add mid-script pattern interrupts or examples to sustain retention")
        if "Deliberate" in pacing:
            gaps.append("Tighten opening transition to reach core value earlier")
        return gaps[:4]

    # ------------------------------------------------------------------
    # Fingerprinting, Format/POV Aggregation, Confidence & Diffing
    # ------------------------------------------------------------------

    @staticmethod
    def compute_input_fingerprint(
        scripts: list[UploadedScriptOut],
        preferred_style: str | None = None,
    ) -> str:
        items = sorted(
            (
                str(s.id),
                s.content_hash or hashlib.sha256((s.raw_text or "").encode("utf-8")).hexdigest(),
                s.content_format or "unknown",
                s.pov_type or "unknown",
                s.processing_version or "",
            )
            for s in scripts
        )
        payload = json.dumps(
            {
                "items": items,
                "preferred_style": preferred_style or "mixed",
                "analysis_version": ANALYSIS_VERSION,
                "schema_version": SCHEMA_VERSION,
            },
            sort_keys=True,
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    @staticmethod
    def _summarize_format_subset(
        subset: list[UploadedScriptOut],
        llm_override: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        if not subset:
            return {"available": False, "sample_count": 0}
        words = [len((s.raw_text or "").split()) for s in subset]
        tones = Counter()
        hooks = Counter()
        povs = Counter()
        vocab = Counter()
        for s in subset:
            u = s.understanding_json or {}
            comm = u.get("communication_identity", {})
            for t in comm.get("dominant_tones", []):
                tones[t] += 1
            struct = u.get("content_structure", {})
            if struct.get("hook_style"):
                hooks[struct["hook_style"]] += 1
            if s.pov_type and s.pov_type != "unknown":
                povs[s.pov_type] += 1
            for w in u.get("writing_identity", {}).get("vocabulary", [])[:10]:
                vocab[w] += 1

        out: dict[str, Any] = {
            "available": True,
            "sample_count": len(subset),
            "avg_word_count": round(sum(words) / len(words)),
            "dominant_tones": [t for t, _ in tones.most_common(3)],
            "hook_tendencies": [h for h, _ in hooks.most_common(3)],
            "pov_distribution": dict(povs),
            "top_vocabulary": [w for w, _ in vocab.most_common(8)],
        }
        if llm_override and isinstance(llm_override, dict):
            out["llm_summary"] = llm_override
        return out

    @staticmethod
    def _compute_evidence_confidence(
        *,
        scripts: list[UploadedScriptOut],
        dominant_tones: list[str],
        analysis_mode: str,
        has_creator_confirmations: bool,
    ) -> dict[str, Any]:
        n = len(scripts)
        word_counts = [len((s.raw_text or "").split()) for s in scripts]
        rich_count = sum(1 for wc in word_counts if wc >= 60)

        # 1. Independent examples factor (0.0 - 0.30)
        examples_score = min(0.30, (min(n, 10) / 10.0) * 0.30)

        # 2. Cross-example consistency (0.0 - 0.25)
        tone_sets: list[set[str]] = []
        pov_counts: Counter[str] = Counter()
        formats: set[str] = set()
        for s in scripts:
            u = s.understanding_json or {}
            t_list = u.get("communication_identity", {}).get("dominant_tones", [])
            if t_list:
                tone_sets.append(set(t_list))
            if s.pov_type and s.pov_type != "unknown":
                pov_counts[s.pov_type] += 1
            if s.content_format and s.content_format != "unknown":
                formats.add(s.content_format)

        if tone_sets and dominant_tones:
            lead = dominant_tones[0]
            matches = sum(1 for ts in tone_sets if lead in ts)
            consistency = matches / len(tone_sets)
        else:
            consistency = 0.45 if n == 1 else 0.5
        consistency_score = consistency * 0.25

        # 3. Extraction & content quality (0.0 - 0.22)
        quality_ratio = rich_count / max(1, n)
        llm_bonus = 0.08 if analysis_mode == "llm_hybrid" else 0.0
        quality_score = (quality_ratio * 0.14) + llm_bonus

        # 4. Diversity & confirmations (0.0 - 0.15)
        diversity_score = min(0.08, len(formats) * 0.04)
        confirmation_score = 0.07 if has_creator_confirmations else 0.0

        # 5. Conflicting evidence penalty (0.0 - 0.08)
        conflict_penalty = 0.0
        if len(pov_counts) >= 3 and n >= 3:
            top_pov_share = pov_counts.most_common(1)[0][1] / n
            if top_pov_share < 0.45:
                conflict_penalty = 0.06

        raw_score = 0.18 + examples_score + consistency_score + quality_score + diversity_score + confirmation_score - conflict_penalty
        bounded = int(round(max(18, min(92, raw_score * 100))))

        if bounded >= 75:
            label = "High confidence (well-supported)"
        elif bounded >= 55:
            label = "Moderate confidence (developing)"
        else:
            label = "Early signal (needs more varied examples)"

        mode_label = "AI semantic + deterministic" if analysis_mode == "llm_hybrid" else "deterministic fallback"
        return {
            "overall_score": bounded,
            "label": label,
            "independent_examples": n,
            "rich_examples": rich_count,
            "consistency_ratio": round(consistency, 2),
            "format_diversity": sorted(formats),
            "extraction_mode": analysis_mode,
            "creator_confirmed": has_creator_confirmations,
            "conflict_penalty": conflict_penalty,
            "summary": f"Based on {n} analyzed content item(s) ({mode_label}).",
        }

    @staticmethod
    def _has_material_change(existing: CreatorProfileOut | None, candidate: CreatorProfileOut) -> bool:
        if existing is None:
            return True
        keys_to_compare = [
            existing.tone != candidate.tone,
            existing.hook_style != candidate.hook_style,
            existing.pacing != candidate.pacing,
            existing.cta_style != candidate.cta_style,
            existing.content_pillars != candidate.content_pillars,
            existing.hook_style_patterns != candidate.hook_style_patterns,
            existing.strategic_strengths != candidate.strategic_strengths,
            existing.opportunity_gaps != candidate.opportunity_gaps,
            (existing.dna_json or {}).get("format_dna") != (candidate.dna_json or {}).get("format_dna"),
            (existing.dna_json or {}).get("analysis_meta", {}).get("analysis_mode")
            != (candidate.dna_json or {}).get("analysis_meta", {}).get("analysis_mode"),
        ]
        return any(keys_to_compare)

    async def _ensure_scripts_understood(self, user_id: UUID, scripts: list[UploadedScriptOut]) -> list[UploadedScriptOut]:
        updated: list[UploadedScriptOut] = []
        for s in scripts:
            if s.understanding_json and s.processing_version:
                updated.append(s)
                continue
            if not s.raw_text or not s.raw_text.strip():
                updated.append(s)
                continue
            analysis = await self.understanding_service.analyze_content(
                raw_text=s.raw_text,
                source_type=s.source_type,
                duration_seconds=s.duration_seconds,
                language=s.language,
                title=s.title or s.file_name,
                transcript_segments=s.transcript_segments,
                use_llm=False,
            )
            try:
                saved = await self.scripts_repo.update_understanding(
                    user_id=user_id,
                    content_id=s.id,
                    updates={
                        "normalized_text": analysis["normalized_text"],
                        "content_format": analysis["content_format"],
                        "content_type": analysis["content_type"],
                        "pov_type": analysis["pov_type"],
                        "understanding_json": analysis["understanding_json"],
                        "processing_version": analysis["processing_version"],
                        "processing_status": "ready",
                    },
                )
                updated.append(saved)
            except RepositoryError:
                updated.append(s)

            if self.voice_ingest_service is not None:
                try:
                    await self.voice_ingest_service.ingest_content_item(
                        user_id=user_id,
                        content_id=s.id,
                        raw_text=s.raw_text,
                        source_type=s.source_type,
                        content_format=analysis["content_format"],
                        language=s.language,
                        sections=analysis["understanding_json"].get("sections", []),
                        source_label=s.title or s.file_name,
                    )
                except Exception as exc:
                    logger.debug("Non-fatal voice backfill during DNA analysis skipped: %s", exc)
        return updated

    # ------------------------------------------------------------------
    # Core DNA Analysis Pipeline
    # ------------------------------------------------------------------

    async def analyze_with_meta(
        self,
        user_id: UUID,
        *,
        force: bool = False,
    ) -> tuple[CreatorProfileOut, int, bool, bool, str]:
        """Run hybrid Creator DNA analysis.

        Returns ``(profile, script_count, created_new_version, reused_existing, analysis_mode)``.
        """
        raw_scripts = await self.scripts_repo.list_by_user(user_id=user_id, limit=100)
        if not raw_scripts:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Upload scripts or ingest a YouTube link before running Creator DNA analysis.",
            )

        scripts = await self._ensure_scripts_understood(user_id, raw_scripts)
        existing = await self.creator_profiles_repo.get_latest(user_id=user_id)

        ws_state = None
        if self.workspace_repo is not None:
            try:
                ws_state = await self.workspace_repo.get_by_user_id(user_id)
            except RepositoryError:
                ws_state = None

        preferred_style = (
            (ws_state.preferred_content_style if ws_state else None)
            or (existing.preferred_content_style if existing else None)
            or "mixed"
        )
        fingerprint = self.compute_input_fingerprint(scripts, preferred_style=preferred_style)

        # Idempotent fast-path: identical corpus & config does not mint redundant DNA versions
        active_provider = (
            self.ai_service._get_active_provider()[0]
            if hasattr(self.ai_service, "_get_active_provider")
            else None
        )
        can_upgrade_from_fallback = (
            existing is not None
            and existing.generation_source != "live"
            and active_provider is not None
        )
        if existing and existing.input_fingerprint == fingerprint and not force and not can_upgrade_from_fallback:
            if self.workspace_repo is not None:
                await self.workspace_repo.update_state(
                    user_id=user_id,
                    updates=WorkspaceStateUpdateIn(
                        corpus_ready=True,
                        dna_status="ready",
                        dna_version=existing.profile_version,
                        onboarding_status="dna_generated",
                        last_processed_at=datetime.now(timezone.utc),
                        last_error=None,
                    ),
                )
            existing_mode = (existing.dna_json or {}).get("analysis_meta", {}).get(
                "analysis_mode",
                "llm_hybrid" if existing.generation_source == "live" else "deterministic_fallback",
            )
            return existing, len(scripts), False, True, existing_mode

        # Transition workspace to dna_processing (always cleared in except/finally)
        if self.workspace_repo is not None:
            await self.workspace_repo.update_state(
                user_id=user_id,
                updates=WorkspaceStateUpdateIn(
                    corpus_ready=True,
                    dna_status="processing",
                    onboarding_status="dna_processing",
                    last_error=None,
                ),
            )

        try:
            # 1. Build bounded corpus summary from original extracted content + classifications
            corpus_sections = []
            for idx, s in enumerate(scripts[:12]):
                raw_excerpt = (s.raw_text or "").strip()[:900]
                corpus_sections.append(
                    f"[Item {idx + 1} | id={s.id} | format={s.content_format} | type={s.content_type} | pov={s.pov_type} | title={s.title or s.file_name or 'Untitled'}]\n{raw_excerpt}"
                )
            corpus_payload = "\n\n---\n\n".join(corpus_sections)

            # 2. Hybrid LLM structured extraction (strictly validated) + deterministic fallback
            llm_dna, llm_meta = await self.ai_service.extract_creator_dna_structured(
                user_id=user_id,
                corpus_payload=corpus_payload,
            )
            analysis_mode = llm_meta["mode"]
            default_provenance = "ai_inferred" if analysis_mode == "llm_hybrid" else "deterministic_fallback"

            det_tone = self.analyze_tone(scripts)
            det_hook_style, det_hook_patterns = self.analyze_hooks(scripts)
            det_pacing = self.analyze_pacing(scripts)
            det_cta = self.analyze_cta(scripts)
            det_pillars = self.extract_content_pillars(scripts)
            det_strengths = self.derive_strategic_strengths(det_tone, det_hook_patterns, det_pacing)
            det_gaps = self.derive_opportunity_gaps(det_tone, det_hook_patterns, det_pacing)

            tone = llm_dna.tone if llm_dna else det_tone
            hook_style = llm_dna.hook_style if llm_dna else det_hook_style
            hook_patterns = (llm_dna.hook_style_patterns or det_hook_patterns) if llm_dna else det_hook_patterns
            pacing = llm_dna.pacing if llm_dna else det_pacing
            cta_style = llm_dna.cta_style if llm_dna else det_cta
            content_pillars = (llm_dna.core_topics or det_pillars) if llm_dna else det_pillars
            strengths = (llm_dna.strategic_strengths or det_strengths) if llm_dna else det_strengths
            opportunity_gaps = (llm_dna.opportunity_gaps or det_gaps) if llm_dna else det_gaps

            if llm_dna and llm_dna.creator_rules_summary:
                creator_rules_summary = llm_dna.creator_rules_summary
            else:
                creator_rules_summary = await self.ai_service.summarize_creator_rules(
                    tone=tone,
                    hook_style=hook_style,
                    pacing=pacing,
                    cta_style=cta_style,
                    content_pillars=content_pillars,
                )

            # 3. Separate global traits from format-specific & POV-specific DNA
            short_scripts = [s for s in scripts if s.content_format == "short_form"]
            long_scripts = [s for s in scripts if s.content_format == "long_form"]
            pov_counter = Counter(s.pov_type for s in scripts if s.pov_type and s.pov_type != "unknown")
            vocab_counter: Counter[str] = Counter()
            for s in scripts:
                for w in (s.understanding_json or {}).get("writing_identity", {}).get("vocabulary", []):
                    vocab_counter[w] += 1

            format_dna = {
                "short_form": self._summarize_format_subset(
                    short_scripts,
                    llm_dna.short_form_traits if llm_dna else None,
                ),
                "long_form": self._summarize_format_subset(
                    long_scripts,
                    llm_dna.long_form_traits if llm_dna else None,
                ),
                "pov": {
                    "available": bool(pov_counter),
                    "distribution": dict(pov_counter),
                    "dominant_pov": pov_counter.most_common(1)[0][0] if pov_counter else "unknown",
                    "patterns": (llm_dna.pov_patterns if llm_dna and llm_dna.pov_patterns else list(pov_counter.keys())),
                    "llm_summary": llm_dna.pov_traits if llm_dna else None,
                },
            }

            # 4. Preserve creator-edited / creator-confirmed fields & provenance
            existing_dna_json = (existing.dna_json or {}) if existing else {}
            existing_prov = dict(existing_dna_json.get("provenance") or {}) if isinstance(existing_dna_json, dict) else {}
            provenance: dict[str, str] = {}

            def _is_locked(field_name: str) -> bool:
                return existing is not None and existing_prov.get(field_name) in ("creator_edited", "creator_confirmed")

            if _is_locked("tone"):
                tone = existing.tone  # type: ignore[union-attr]
                provenance["tone"] = existing_prov["tone"]
            else:
                provenance["tone"] = default_provenance

            if _is_locked("hook_style"):
                hook_style = existing.hook_style  # type: ignore[union-attr]
                hook_patterns = existing.hook_style_patterns  # type: ignore[union-attr]
                provenance["hook_style"] = existing_prov["hook_style"]
            else:
                provenance["hook_style"] = default_provenance

            if _is_locked("pacing"):
                pacing = existing.pacing  # type: ignore[union-attr]
                provenance["pacing"] = existing_prov["pacing"]
            else:
                provenance["pacing"] = default_provenance

            if _is_locked("cta_style"):
                cta_style = existing.cta_style  # type: ignore[union-attr]
                provenance["cta_style"] = existing_prov["cta_style"]
            else:
                provenance["cta_style"] = default_provenance

            if _is_locked("content_pillars"):
                content_pillars = existing.content_pillars  # type: ignore[union-attr]
                provenance["content_pillars"] = existing_prov["content_pillars"]
            else:
                provenance["content_pillars"] = default_provenance

            if _is_locked("creator_rules_summary"):
                creator_rules_summary = existing.creator_rules_summary  # type: ignore[union-attr]
                provenance["creator_rules_summary"] = existing_prov["creator_rules_summary"]
            else:
                provenance["creator_rules_summary"] = default_provenance

            brand_rules = list(existing.brand_rules) if existing else []
            avoid_words = list(existing.avoid_words) if existing else []
            preferred_words = list(existing.preferred_words) if existing else []
            for pref_field in ("brand_rules", "avoid_words", "preferred_words", "preferred_content_style"):
                if pref_field in existing_prov:
                    provenance[pref_field] = existing_prov[pref_field]
                elif existing and getattr(existing, pref_field, None):
                    provenance[pref_field] = "creator_edited"

            existing_identity = existing_dna_json.get("identity", {}) if isinstance(existing_dna_json, dict) else {}
            existing_prefs = existing_dna_json.get("preferences", {}) if isinstance(existing_dna_json, dict) else {}

            primary_niche = (
                existing_identity.get("primary_niche")
                if _is_locked("primary_niche")
                else (llm_dna.primary_niche if llm_dna and llm_dna.primary_niche else (content_pillars[0] if content_pillars else None))
            )
            provenance["primary_niche"] = existing_prov.get("primary_niche", default_provenance) if _is_locked("primary_niche") else default_provenance

            target_audience = (
                existing_identity.get("target_audience")
                if _is_locked("target_audience")
                else (llm_dna.target_audience if llm_dna else None)
            )
            provenance["target_audience"] = existing_prov.get("target_audience", default_provenance) if _is_locked("target_audience") else default_provenance

            creator_goals = (
                existing_identity.get("creator_goals", [])
                if _is_locked("creator_goals")
                else (llm_dna.creator_goals if llm_dna else [])
            )
            provenance["creator_goals"] = existing_prov.get("creator_goals", default_provenance) if _is_locked("creator_goals") else default_provenance

            topics_to_explore = existing_prefs.get("topics_to_explore", []) if existing_prefs else []
            topics_to_avoid = existing_prefs.get("topics_to_avoid", []) if existing_prefs else []

            has_confirmations = any(
                v in ("creator_edited", "creator_confirmed") for v in provenance.values()
            ) or bool(brand_rules or avoid_words or preferred_words)

            confidence_breakdown = self._compute_evidence_confidence(
                scripts=scripts,
                dominant_tones=[t.strip() for t in tone.split(",") if t.strip()],
                analysis_mode=analysis_mode,
                has_creator_confirmations=has_confirmations,
            )

            structured_dna = {
                "schema_version": SCHEMA_VERSION,
                "identity": {
                    "primary_niche": primary_niche,
                    "secondary_niches": llm_dna.secondary_niches if llm_dna else content_pillars[1:4],
                    "core_topics": content_pillars,
                    "recurring_themes": llm_dna.recurring_themes if llm_dna else [w for w, _ in vocab_counter.most_common(6)],
                    "target_audience": target_audience,
                    "creator_goals": creator_goals,
                },
                "voice": {
                    "communication_style": llm_dna.communication_style if llm_dna else tone,
                    "tone": tone,
                    "vocabulary": [w for w, _ in vocab_counter.most_common(20)],
                    "language_preferences": sorted({s.language for s in scripts if s.language}),
                    "natural_expressions": llm_dna.natural_expressions if llm_dna else [],
                },
                "creative_patterns": {
                    "hook_preferences": hook_patterns,
                    "storytelling_style": llm_dna.storytelling_style if llm_dna else None,
                    "content_structures": llm_dna.content_structures if llm_dna else [],
                    "cta_preferences": [cta_style],
                    "pacing_preferences": [pacing],
                    "pov_patterns": format_dna["pov"]["patterns"],
                },
                "format_dna": format_dna,
                "preferences": {
                    "preferred_formats": [preferred_style] if preferred_style and preferred_style != "mixed" else ["short-form", "long-form"],
                    "preferred_content_style": preferred_style,
                    "topics_to_explore": topics_to_explore,
                    "topics_to_avoid": topics_to_avoid,
                    "words_to_avoid": avoid_words,
                    "preferred_words": preferred_words,
                    "explicit_instructions": brand_rules,
                },
                "strengths": strengths,
                "opportunities": opportunity_gaps,
                "provenance": provenance,
                "confidence_breakdown": confidence_breakdown,
                "analysis_meta": {
                    "analysis_mode": analysis_mode,
                    "provider": llm_meta.get("provider"),
                    "model": llm_meta.get("model"),
                    "analysis_version": ANALYSIS_VERSION,
                    "input_fingerprint": fingerprint,
                    "analyzed_at": datetime.now(timezone.utc).isoformat(),
                    "source_content_ids": [str(s.id) for s in scripts],
                    "evidence_notes": (
                        llm_dna.evidence_notes
                        if llm_dna and llm_dna.evidence_notes
                        else [f"Synthesized from {len(scripts)} uploaded/ingested content items."]
                    ),
                },
            }

            candidate = CreatorProfileOut(
                user_id=user_id,
                tone=tone,
                hook_style=hook_style,
                hook_style_patterns=hook_patterns,
                pacing=pacing,
                cta_style=cta_style,
                content_pillars=content_pillars,
                strategic_strengths=strengths,
                opportunity_gaps=opportunity_gaps,
                creator_rules_summary=creator_rules_summary,
                brand_rules=brand_rules,
                avoid_words=avoid_words,
                preferred_words=preferred_words,
                confidence_score=confidence_breakdown["overall_score"],
                generation_source="live" if analysis_mode == "llm_hybrid" else "mock",
                preferred_content_style=preferred_style,
                input_fingerprint=fingerprint,
                analysis_version=ANALYSIS_VERSION,
                dna_json=structured_dna,
            )

            # Only persist a new DNA version if profile materially changed (or none exists)
            materially_changed = self._has_material_change(existing, candidate)
            if existing is not None and not materially_changed and not force:
                saved = existing
                created_new_version = False
            else:
                saved = await self.creator_profiles_repo.save_new_version(
                    user_id=user_id,
                    profile=candidate,
                    change_reason=f"Hybrid DNA analysis ({analysis_mode})",
                    source_count=len(scripts),
                )
                created_new_version = True

            if self.audience_engine:
                try:
                    await self.audience_engine.analyze(user_id=user_id)
                except Exception as exc:
                    logger.warning("Audience auto-analysis failed for user %s (non-blocking): %s", user_id, exc)

            if self.workspace_repo is not None:
                await self.workspace_repo.update_state(
                    user_id=user_id,
                    updates=WorkspaceStateUpdateIn(
                        corpus_ready=True,
                        dna_status="ready",
                        dna_version=saved.profile_version,
                        onboarding_status="dna_generated",
                        last_processed_at=datetime.now(timezone.utc),
                        last_error=None,
                    ),
                )

            return saved, len(scripts), created_new_version, not created_new_version, analysis_mode

        except Exception as exc:
            if self.workspace_repo is not None:
                try:
                    await self.workspace_repo.update_state(
                        user_id=user_id,
                        updates=WorkspaceStateUpdateIn(
                            dna_status="failed",
                            last_error=str(exc),
                        ),
                    )
                except Exception:
                    pass
            raise

    async def analyze(self, user_id: UUID) -> tuple[CreatorProfileOut, int]:
        """Backward-compatible wrapper returning ``(profile, based_on_script_count)``."""
        saved, count, _, _, _ = await self.analyze_with_meta(user_id=user_id, force=False)
        return saved, count

    async def get_latest(self, user_id: UUID) -> CreatorProfileOut | None:
        return await self.creator_profiles_repo.get_latest(user_id=user_id)

    async def list_versions(self, user_id: UUID) -> list[dict]:
        return await self.creator_profiles_repo.list_versions(user_id=user_id)

    async def get_version(self, user_id: UUID, version: int) -> CreatorProfileOut | None:
        return await self.creator_profiles_repo.get_version(user_id=user_id, version=version)

    async def update_profile(self, user_id: UUID, req: CreatorProfileUpdateRequest) -> CreatorProfileOut:
        current = await self.get_latest(user_id=user_id)
        if not current:
            current = CreatorProfileOut(
                user_id=user_id,
                tone=req.tone or "Direct, Conversational",
                hook_style=req.hook_style or "Direct framing",
                hook_style_patterns=["Direct framing"],
                pacing=req.pacing or "Balanced pacing",
                cta_style=req.cta_style or "Value-driven ask",
                content_pillars=req.content_pillars or ["Creator strategy"],
                strategic_strengths=[],
                opportunity_gaps=[],
                creator_rules_summary=req.creator_rules_summary or [],
                brand_rules=req.brand_rules or [],
                avoid_words=req.avoid_words or [],
                preferred_words=req.preferred_words or [],
                preferred_content_style=req.preferred_content_style or "mixed",
                confidence_score=50,
                profile_version=1,
                dna_json={"provenance": {}},
            )

        dna_json = dict(current.dna_json or {})
        provenance = dict(dna_json.get("provenance") or {})
        identity = dict(dna_json.get("identity") or {})
        prefs = dict(dna_json.get("preferences") or {})

        if req.tone is not None:
            current.tone = req.tone
            provenance["tone"] = "creator_edited"
        if req.hook_style is not None:
            current.hook_style = req.hook_style
            provenance["hook_style"] = "creator_edited"
        if req.pacing is not None:
            current.pacing = req.pacing
            provenance["pacing"] = "creator_edited"
        if req.cta_style is not None:
            current.cta_style = req.cta_style
            provenance["cta_style"] = "creator_edited"
        if req.content_pillars is not None:
            current.content_pillars = req.content_pillars
            identity["core_topics"] = req.content_pillars
            provenance["content_pillars"] = "creator_edited"
        if req.creator_rules_summary is not None:
            current.creator_rules_summary = req.creator_rules_summary
            provenance["creator_rules_summary"] = "creator_edited"
        if req.brand_rules is not None:
            current.brand_rules = req.brand_rules
            prefs["explicit_instructions"] = req.brand_rules
            provenance["brand_rules"] = "creator_edited"
        if req.avoid_words is not None:
            current.avoid_words = req.avoid_words
            prefs["words_to_avoid"] = req.avoid_words
            provenance["avoid_words"] = "creator_edited"
        if req.preferred_words is not None:
            current.preferred_words = req.preferred_words
            prefs["preferred_words"] = req.preferred_words
            provenance["preferred_words"] = "creator_edited"
        if req.preferred_content_style is not None:
            current.preferred_content_style = req.preferred_content_style
            prefs["preferred_content_style"] = req.preferred_content_style
            provenance["preferred_content_style"] = "creator_confirmed"
        if req.primary_niche is not None:
            identity["primary_niche"] = req.primary_niche
            provenance["primary_niche"] = "creator_edited"
        if req.target_audience is not None:
            identity["target_audience"] = req.target_audience
            provenance["target_audience"] = "creator_edited"
        if req.creator_goals is not None:
            identity["creator_goals"] = req.creator_goals
            provenance["creator_goals"] = "creator_edited"
        if req.topics_to_explore is not None:
            prefs["topics_to_explore"] = req.topics_to_explore
            provenance["topics_to_explore"] = "creator_edited"
        if req.topics_to_avoid is not None:
            prefs["topics_to_avoid"] = req.topics_to_avoid
            provenance["topics_to_avoid"] = "creator_edited"

        dna_json["provenance"] = provenance
        dna_json["identity"] = identity
        dna_json["preferences"] = prefs
        current.dna_json = dna_json

        saved = await self.creator_profiles_repo.save_new_version(
            user_id=user_id,
            profile=current,
            change_reason="Creator manual edit/confirmation",
        )
        if self.workspace_repo is not None:
            try:
                await self.workspace_repo.update_state(
                    user_id=user_id,
                    updates=WorkspaceStateUpdateIn(
                        dna_status="ready",
                        dna_version=saved.profile_version,
                        preferred_content_style=saved.preferred_content_style or "mixed",
                    ),
                )
            except RepositoryError:
                pass
        return saved
