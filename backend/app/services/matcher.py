from difflib import SequenceMatcher
import re
import unicodedata
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.equipment import Equipment
from app.schemas.flow import FlowStepOut
from app.schemas.memorial import (
    MatchCandidate,
    MatchedProductOut,
    MatchedStepOut,
    MemorialMatchRequest,
    MemorialMatchResponse,
    MemorialSummaryOut,
    StepOverride,
)
from app.services.template_renderer import render_equipment_template

_PLACEHOLDER_RE = re.compile(r"\(colocar\s+[^)]+\)", re.IGNORECASE)
_TRAILING_NUM_RE = re.compile(r"(?:\s*[-–]?\s*\d+(?:\.\d+)?m?|\s+\d+)$", re.IGNORECASE)

SUGGESTION_THRESHOLD = 0.62


def normalize_name(text: str) -> str:
    raw = str(text or "").strip().lower()
    raw = _PLACEHOLDER_RE.sub(" ", raw)
    raw = unicodedata.normalize("NFD", raw)
    raw = "".join(ch for ch in raw if unicodedata.category(ch) != "Mn")
    raw = re.sub(r"[^a-z0-9]+", " ", raw)
    return re.sub(r"\s+", " ", raw).strip()


def normalize_base_name(text: str) -> str:
    """Normalized form with trailing Revit numbering/dimensions stripped for better matching."""
    norm = normalize_name(text)
    stripped = _TRAILING_NUM_RE.sub("", norm).strip()
    return stripped or norm


def _step_search_keys(step: FlowStepOut) -> list[str]:
    """Return candidate normalized lookup keys for a flow step (full name + Revit type)."""
    raw_candidates = [step.nome]
    if step.tipo_equipamento and step.tipo_equipamento != step.nome:
        raw_candidates.append(step.tipo_equipamento)

    keys: list[str] = []
    for item in raw_candidates:
        n1 = normalize_name(item)
        n2 = normalize_base_name(item)
        for k in (n1, n2):
            if k and k not in keys:
                keys.append(k)
    return keys


def _similarity_score(step_keys: list[str], target_strings: list[str]) -> float:
    best = 0.0
    for sk in step_keys:
        for ts in target_strings:
            tn = normalize_name(ts)
            if not tn:
                continue
            if sk == tn:
                return 1.0
            ratio = SequenceMatcher(None, sk, tn).ratio()
            # Boost when one string cleanly contains the other (e.g. "Mesa Inox" in "Mesa Inox 1 84m")
            if (len(tn) >= 5 and tn in sk) or (len(sk) >= 5 and sk in tn):
                ratio = max(ratio, 0.86)
            if ratio > best:
                best = ratio
    return round(best, 4)


def _match_step_against_library(
    step: FlowStepOut,
    equipments: list[Equipment],
    eq_by_id: dict[int, Equipment],
    override: StepOverride | None,
) -> tuple[Equipment | None, str, float, list[MatchCandidate]]:
    """
    Match a single flow step against the SQLite Equipment library.
    Returns: (matched_equipment, match_type, score, suggestions)
    """
    # 1. Explicit manual association from user override
    if override and override.equipment_id is not None:
        manual_eq = eq_by_id.get(override.equipment_id)
        if manual_eq:
            return manual_eq, "manual", 1.0, []

    step_keys = _step_search_keys(step)

    # 2. Exact match on Equipment.nome (full or Revit type or base name)
    for eq in equipments:
        eq_keys = {normalize_name(eq.nome), normalize_base_name(eq.nome)}
        if any(sk in eq_keys for sk in step_keys):
            return eq, "exact", 1.0, []

    # 3. Exact match on any alias
    for eq in equipments:
        alias_keys = set()
        for al in eq.aliases:
            alias_keys.add(normalize_name(al))
            alias_keys.add(normalize_base_name(al))
        if any(sk in alias_keys for sk in step_keys):
            return eq, "alias", 0.98, []

    # 4. Similarity scoring (top 3 suggestions, never silently assumed without review)
    scored: list[MatchCandidate] = []
    for eq in equipments:
        targets = [eq.nome, *eq.aliases]
        score = _similarity_score(step_keys, targets)
        if score >= SUGGESTION_THRESHOLD:
            scored.append(
                MatchCandidate(
                    equipment_id=eq.id,
                    nome=eq.nome,
                    categoria_setor=eq.categoria_setor,
                    score=score,
                    match_type="similarity",
                )
            )

    scored.sort(key=lambda c: c.score, reverse=True)
    top_suggestions = scored[:3]
    if top_suggestions:
        return None, "similarity", top_suggestions[0].score, top_suggestions

    return None, "none", 0.0, []


def _build_step_context(
    step: FlowStepOut,
    product_name: str,
    matched_eq: Equipment | None,
    override: StepOverride | None,
) -> dict[str, Any]:
    ctx: dict[str, Any] = {
        "ordem": step.ordem,
        "tag": step.tag,
        "nome": matched_eq.nome if matched_eq else step.nome,
        "nome_json": step.nome,
        "familia": step.familia,
        "tipo_equipamento": step.tipo_equipamento,
        "setor": step.setor or (matched_eq.categoria_setor if matched_eq else ""),
        "quantidade": step.quantidade,
        "capacidade": step.capacidade,
        "unidade": step.unidade,
        "material": step.material,
        "parametros": step.parametros,
        "produto": product_name,
    }
    # Include any extra keys carried by the JSON
    for k, v in step.extras.items():
        if k not in ctx and v is not None:
            ctx[k] = v

    # Apply user-provided variable overrides (e.g. filled missing capacidade/unidade)
    if override and override.variables:
        for k, v in override.variables.items():
            ctx[k] = v

    return ctx


def match_memorial(db: Session, request: MemorialMatchRequest) -> MemorialMatchResponse:
    """Cross-reference all uploaded product flows with the SQLite Equipment library."""
    equipments = list(db.execute(select(Equipment).order_by(Equipment.nome.asc())).scalars().all())
    eq_by_id = {eq.id: eq for eq in equipments}

    matched_products: list[MatchedProductOut] = []
    summary = MemorialSummaryOut(total_products=len(request.produtos))

    for prod_idx, prod in enumerate(request.produtos):
        matched_steps: list[MatchedStepOut] = []
        p_ok = p_missing = p_suggested = p_unmatched = 0

        for step in prod.etapas:
            step_key = f"{prod.id or prod_idx}::{step.ordem}::{step.tag}::{step.nome}"
            override = request.overrides.get(step_key)

            matched_eq, match_type, score, suggestions = _match_step_against_library(
                step=step,
                equipments=equipments,
                eq_by_id=eq_by_id,
                override=override,
            )

            ctx = _build_step_context(step, prod.nome, matched_eq, override)

            template_vars: list[str] = []
            missing_vars: list[str] = []
            rendered_text = ""
            is_custom_text = False

            if matched_eq is not None:
                rendered_text, template_vars, missing_vars = render_equipment_template(
                    matched_eq.template_descricao, ctx
                )
                if override and override.custom_text is not None:
                    rendered_text = override.custom_text
                    is_custom_text = True

                if missing_vars and not is_custom_text:
                    status = "missing_vars"
                    p_missing += 1
                else:
                    status = "matched"
                    p_ok += 1
            else:
                if override and override.custom_text is not None:
                    rendered_text = override.custom_text
                    is_custom_text = True
                if suggestions:
                    status = "suggested"
                    p_suggested += 1
                else:
                    status = "unmatched"
                    p_unmatched += 1

            matched_steps.append(
                MatchedStepOut(
                    step_key=step_key,
                    ordem=step.ordem,
                    tag=step.tag,
                    nome=step.nome,
                    familia=step.familia,
                    tipo_equipamento=step.tipo_equipamento,
                    setor=step.setor,
                    quantidade=step.quantidade,
                    capacidade=str(ctx.get("capacidade") or ""),
                    unidade=str(ctx.get("unidade") or ""),
                    material=str(ctx.get("material") or ""),
                    parametros=str(ctx.get("parametros") or ""),
                    flags=step.flags,
                    match_status=status,
                    matched_equipment_id=matched_eq.id if matched_eq else None,
                    matched_equipment_name=matched_eq.nome if matched_eq else "",
                    match_type=match_type,
                    match_score=score,
                    suggestions=suggestions,
                    template_variables=template_vars,
                    missing_variables=missing_vars,
                    resolved_variables={k: str(v) for k, v in ctx.items() if v is not None},
                    rendered_text=rendered_text,
                    is_custom_text=is_custom_text,
                )
            )

        summary.total_steps += len(matched_steps)
        summary.matched_ok += p_ok
        summary.missing_vars += p_missing
        summary.suggested += p_suggested
        summary.unmatched += p_unmatched

        matched_products.append(
            MatchedProductOut(
                product_id=prod.id,
                nome=prod.nome,
                linha=prod.linha,
                source_filename=prod.source_filename,
                steps=matched_steps,
                matched_ok=p_ok,
                missing_vars=p_missing,
                suggested=p_suggested,
                unmatched=p_unmatched,
            )
        )

    return MemorialMatchResponse(
        estabelecimento=request.estabelecimento,
        produtos=matched_products,
        summary=summary,
    )
