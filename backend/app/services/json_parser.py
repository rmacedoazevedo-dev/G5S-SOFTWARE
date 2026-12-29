from collections import defaultdict
import re
from typing import Any

from app.schemas.flow import (
    EstabelecimentoOut,
    FlowStepOut,
    FlowWarningOut,
    ParsedFlowResponse,
    ProductFlowOut,
    SectorGroupOut,
)

_CAPACITY_RE = re.compile(r"^\s*([0-9]+(?:[.,][0-9]+)*)\s*(.+?)\s*$")
_PLACEHOLDER_RE = re.compile(r"\(colocar\s+[^)]+\)", re.IGNORECASE)

_KNOWN_EQUIP_KEYS = {
    "id",
    "tag",
    "nome",
    "setor",
    "capacidade",
    "unidade",
    "material",
    "parametros",
    "quantidade",
}


def _split_capacity_and_unit(raw_capacity: Any, raw_unit: Any = "") -> tuple[str, str]:
    cap_str = str(raw_capacity or "").strip()
    unit_str = str(raw_unit or "").strip()
    if unit_str:
        return cap_str, unit_str
    if not cap_str:
        return "", ""
    match = _CAPACITY_RE.match(cap_str)
    if match:
        return match.group(1), match.group(2)
    return cap_str, ""


def _split_family_and_type(nome: str) -> tuple[str, str]:
    """Split Revit-style 'Família - Tipo' names without altering the original name."""
    if " - " in nome:
        parts = nome.split(" - ", 1)
        return parts[0].strip(), parts[1].strip()
    return "", nome.strip()


def _detect_step_flags(nome: str, capacidade: str) -> list[str]:
    flags: list[str] = []
    if _PLACEHOLDER_RE.search(nome):
        flags.append("placeholder_no_nome")
    if not capacidade:
        flags.append("capacidade_vazia")
    return flags


def _collapse_consecutive_steps(raw_steps: list[FlowStepOut]) -> list[FlowStepOut]:
    """Collapse consecutive identical equipment steps into a single step with quantidade > 1."""
    if not raw_steps:
        return []

    grouped: list[FlowStepOut] = []
    for step in raw_steps:
        if grouped:
            prev = grouped[-1]
            same_signature = (
                prev.tag == step.tag
                and prev.nome == step.nome
                and prev.setor == step.setor
                and prev.capacidade == step.capacidade
                and prev.unidade == step.unidade
                and prev.material == step.material
                and prev.parametros == step.parametros
                and prev.descricao == step.descricao
            )
            if same_signature:
                prev.quantidade += step.quantidade
                prev.etapa_ids.extend(step.etapa_ids)
                prev.equipamento_ids.extend(step.equipamento_ids)
                continue

        grouped.append(
            step.model_copy(
                deep=True,
                update={"ordem": len(grouped) + 1},
            )
        )

    return grouped


def _group_by_sector(steps: list[FlowStepOut]) -> list[SectorGroupOut]:
    order_seen: list[str] = []
    buckets: dict[str, list[FlowStepOut]] = defaultdict(list)
    for step in steps:
        sector_name = step.setor or "Sem setor informado"
        if sector_name not in buckets:
            order_seen.append(sector_name)
        buckets[sector_name].append(step)

    return [
        SectorGroupOut(
            setor=sector,
            etapas=buckets[sector],
            total_instancias=sum(item.quantidade for item in buckets[sector]),
        )
        for sector in order_seen
    ]


def parse_g5s_flow_json(payload: dict[str, Any], filename: str = "fluxo.json") -> ParsedFlowResponse:
    """Parse a JSON file exported by G5S Tools into a normalized internal representation."""
    if not isinstance(payload, dict):
        raise ValueError("O arquivo JSON deve conter um objeto na raiz.")

    raw_est = payload.get("estabelecimento") or {}
    if not isinstance(raw_est, dict):
        raw_est = {}

    estabelecimento = EstabelecimentoOut(
        razao_social=str(raw_est.get("razaoSocial") or raw_est.get("razao_social") or "").strip(),
        cnpj=str(raw_est.get("cnpj") or "").strip(),
        classificacao=str(raw_est.get("classificacao") or "").strip(),
        capacidade_diaria_litros=float(
            raw_est.get("capacidadeDiariaLitros") or raw_est.get("capacidade_diaria_litros") or 0
        ),
        responsavel_tecnico=str(
            raw_est.get("responsavelTecnico") or raw_est.get("responsavel_tecnico") or ""
        ).strip(),
    )

    raw_equips = payload.get("equipamentos") or []
    raw_etapas = payload.get("etapas") or []
    raw_produtos = payload.get("produtos") or []
    raw_conexoes = payload.get("conexoes") or []

    if not isinstance(raw_equips, list) or not isinstance(raw_etapas, list):
        raise ValueError('Campos "equipamentos" e "etapas" devem ser listas no JSON.')

    equip_by_id: dict[str, dict[str, Any]] = {}
    for eq in raw_equips:
        if isinstance(eq, dict) and eq.get("id"):
            equip_by_id[str(eq["id"])] = eq

    # Build step -> products mapping from conexoes
    step_products: dict[str, list[str]] = defaultdict(list)
    for conn in raw_conexoes:
        if not isinstance(conn, dict):
            continue
        prod_name = str(conn.get("produto") or "").strip()
        if not prod_name:
            continue
        for key in ("origem", "destino"):
            step_id = str(conn.get(key) or "").strip()
            if step_id and prod_name not in step_products[step_id]:
                step_products[step_id].append(prod_name)

    # Normalize products list
    products_meta: list[dict[str, str]] = []
    seen_prod_names: set[str] = set()
    for prod in raw_produtos:
        if not isinstance(prod, dict):
            continue
        p_name = str(prod.get("nome") or prod.get("linha") or prod.get("id") or "").strip()
        if not p_name:
            continue
        products_meta.append(
            {
                "id": str(prod.get("id") or f"prod-{len(products_meta) + 1}"),
                "nome": p_name,
                "linha": str(prod.get("linha") or p_name).strip(),
            }
        )
        seen_prod_names.add(p_name.casefold())

    # Add any product referenced in conexoes that was not declared in produtos[]
    for names in step_products.values():
        for name in names:
            if name.casefold() not in seen_prod_names:
                products_meta.append(
                    {
                        "id": f"prod-{len(products_meta) + 1}",
                        "nome": name,
                        "linha": name,
                    }
                )
                seen_prod_names.add(name.casefold())

    if not products_meta:
        products_meta.append({"id": "prod-default", "nome": "Fluxo Principal", "linha": ""})

    # Sort etapas by ordem preserving original index on ties
    indexed_etapas = [
        (idx, et) for idx, et in enumerate(raw_etapas) if isinstance(et, dict)
    ]
    indexed_etapas.sort(key=lambda pair: (int(pair[1].get("ordem") or pair[0] + 1), pair[0]))

    steps_by_product: dict[str, list[FlowStepOut]] = defaultdict(list)
    all_sectors: list[str] = []
    seen_sectors: set[str] = set()
    placeholder_count = 0
    empty_cap_count = 0

    for idx, etapa in indexed_etapas:
        etapa_id = str(etapa.get("id") or f"et-{idx + 1}")
        eq_ids = [str(eid) for eid in (etapa.get("equipamentoIds") or []) if eid]
        linked_equips = [equip_by_id[eid] for eid in eq_ids if eid in equip_by_id]

        if not linked_equips:
            linked_equips = [
                {
                    "id": "",
                    "tag": str(etapa.get("tag") or ""),
                    "nome": str(etapa.get("nome") or f"Etapa {idx + 1}"),
                    "setor": str(etapa.get("setor") or ""),
                    "capacidade": str(etapa.get("capacidade") or ""),
                    "unidade": str(etapa.get("unidade") or ""),
                    "material": str(etapa.get("material") or ""),
                    "parametros": str(etapa.get("parametros") or ""),
                }
            ]

        target_products = step_products.get(etapa_id)
        if not target_products:
            # Default to the first declared product when no explicit connection tags the step
            target_products = [products_meta[0]["nome"]]

        for eq in linked_equips:
            nome = str(eq.get("nome") or etapa.get("nome") or "").strip()
            tag = str(eq.get("tag") or "").strip()
            setor = str(eq.get("setor") or etapa.get("setor") or "").strip()
            cap, unit = _split_capacity_and_unit(eq.get("capacidade"), eq.get("unidade"))
            material = str(eq.get("material") or "").strip()
            parametros = str(eq.get("parametros") or "").strip()
            descricao = str(etapa.get("descricao") or "").strip()
            qty = int(eq.get("quantidade") or 1)
            familia, tipo_eq = _split_family_and_type(nome)
            flags = _detect_step_flags(nome, cap)
            if "placeholder_no_nome" in flags:
                placeholder_count += 1
            if "capacidade_vazia" in flags:
                empty_cap_count += 1

            extras = {k: v for k, v in eq.items() if k not in _KNOWN_EQUIP_KEYS}

            if setor and setor not in seen_sectors:
                seen_sectors.add(setor)
                all_sectors.append(setor)

            for prod_name in target_products:
                current_list = steps_by_product[prod_name.casefold()]
                current_list.append(
                    FlowStepOut(
                        ordem=len(current_list) + 1,
                        etapa_ids=[etapa_id],
                        equipamento_ids=[str(eq["id"])] if eq.get("id") else [],
                        tag=tag,
                        nome=nome,
                        familia=familia,
                        tipo_equipamento=tipo_eq,
                        setor=setor,
                        quantidade=qty,
                        capacidade=cap,
                        unidade=unit,
                        material=material,
                        parametros=parametros,
                        descricao=descricao,
                        flags=flags,
                        extras=extras,
                    )
                )

    produtos_out: list[ProductFlowOut] = []
    total_grouped_all = 0
    total_raw_all = 0

    for meta in products_meta:
        raw_list = steps_by_product.get(meta["nome"].casefold(), [])
        grouped_list = _collapse_consecutive_steps(raw_list)
        sector_groups = _group_by_sector(grouped_list)
        total_raw = sum(s.quantidade for s in raw_list)
        total_raw_all += total_raw
        total_grouped_all += len(grouped_list)
        produtos_out.append(
            ProductFlowOut(
                id=meta["id"],
                nome=meta["nome"],
                linha=meta["linha"],
                etapas_agrupadas=grouped_list,
                etapas_brutas=raw_list,
                por_setor=sector_groups,
                total_instancias=total_raw,
                total_etapas_agrupadas=len(grouped_list),
            )
        )

    warnings: list[FlowWarningOut] = []
    if not estabelecimento.razao_social:
        warnings.append(
            FlowWarningOut(
                level="warning",
                code="EST_RAZAO_VAZIA",
                message="Razão social do estabelecimento não preenchida no JSON.",
            )
        )
    if not estabelecimento.cnpj:
        warnings.append(
            FlowWarningOut(
                level="info",
                code="EST_CNPJ_VAZIO",
                message="CNPJ do estabelecimento veio vazio no JSON.",
            )
        )
    if placeholder_count > 0:
        warnings.append(
            FlowWarningOut(
                level="warning",
                code="PLACEHOLDER_NO_NOME",
                message=f'{placeholder_count} equipamento(s) possuem lembrete "(colocar capacidade)" no nome vindo do G5S Tools.',
            )
        )
    if empty_cap_count > 0:
        warnings.append(
            FlowWarningOut(
                level="info",
                code="CAPACIDADE_VAZIA",
                message=f"{empty_cap_count} instância(s) estão com o campo capacidade vazio no JSON.",
            )
        )

    return ParsedFlowResponse(
        filename=filename,
        schema_version=str(payload.get("schemaVersion") or "1.0"),
        estabelecimento=estabelecimento,
        produtos=produtos_out,
        setores_unicos=all_sectors,
        total_equipamentos_brutos=total_raw_all,
        total_etapas_agrupadas=total_grouped_all,
        warnings=warnings,
    )
