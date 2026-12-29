from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.equipment import Equipment
from app.schemas.equipment import (
    EquipmentCreate,
    EquipmentOut,
    EquipmentUpdate,
    SpreadsheetImportResult,
    extract_template_variables,
)
from app.services.spreadsheet_import import (
    generate_csv_template,
    generate_xlsx_template,
    import_equipments_from_spreadsheet,
)

router = APIRouter(prefix="/api/equipments", tags=["equipments"])


def _to_out(eq: Equipment) -> EquipmentOut:
    variables, _ = extract_template_variables(eq.template_descricao)
    return EquipmentOut(
        id=eq.id,
        nome=eq.nome,
        aliases=eq.aliases,
        categoria_setor=eq.categoria_setor,
        template_descricao=eq.template_descricao,
        notas=eq.notas,
        template_variables=variables,
        created_at=eq.created_at,
        updated_at=eq.updated_at,
    )


@router.get("/template.xlsx")
def download_xlsx_template() -> Response:
    content = generate_xlsx_template()
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="modelo-equipamentos-g5s.xlsx"'},
    )


@router.get("/template.csv")
def download_csv_template() -> Response:
    content = generate_csv_template()
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="modelo-equipamentos-g5s.csv"'},
    )


@router.get("", response_model=list[EquipmentOut])
def list_equipments(
    q: str = Query(default="", description="Busca por nome, alias ou categoria/setor"),
    categoria: str = Query(default="", description="Filtrar por categoria/setor exato"),
    db: Session = Depends(get_db),
) -> list[EquipmentOut]:
    items = db.execute(select(Equipment).order_by(Equipment.nome.asc())).scalars().all()
    q_norm = q.strip().casefold()
    cat_norm = categoria.strip().casefold()

    result: list[EquipmentOut] = []
    for eq in items:
        if cat_norm and eq.categoria_setor.casefold() != cat_norm:
            continue
        if q_norm:
            haystack = " ".join(
                [eq.nome, eq.categoria_setor, eq.template_descricao, *eq.aliases]
            ).casefold()
            if q_norm not in haystack:
                continue
        result.append(_to_out(eq))
    return result


@router.post("", response_model=EquipmentOut, status_code=status.HTTP_201_CREATED)
def create_equipment(payload: EquipmentCreate, db: Session = Depends(get_db)) -> EquipmentOut:
    existing = db.execute(select(Equipment)).scalars().all()
    if any(eq.nome.casefold() == payload.nome.casefold() for eq in existing):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f'Já existe um equipamento cadastrado com o nome "{payload.nome}".',
        )

    eq = Equipment(
        nome=payload.nome,
        categoria_setor=payload.categoria_setor,
        template_descricao=payload.template_descricao,
        notas=payload.notas,
    )
    eq.aliases = payload.aliases
    db.add(eq)
    db.commit()
    db.refresh(eq)
    return _to_out(eq)


@router.get("/{equipment_id}", response_model=EquipmentOut)
def get_equipment(equipment_id: int, db: Session = Depends(get_db)) -> EquipmentOut:
    eq = db.get(Equipment, equipment_id)
    if not eq:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Equipamento não encontrado.")
    return _to_out(eq)


@router.put("/{equipment_id}", response_model=EquipmentOut)
def update_equipment(
    equipment_id: int,
    payload: EquipmentUpdate,
    db: Session = Depends(get_db),
) -> EquipmentOut:
    eq = db.get(Equipment, equipment_id)
    if not eq:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Equipamento não encontrado.")

    if payload.nome is not None:
        others = db.execute(select(Equipment).where(Equipment.id != equipment_id)).scalars().all()
        if any(o.nome.casefold() == payload.nome.casefold() for o in others):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f'Já existe outro equipamento com o nome "{payload.nome}".',
            )
        eq.nome = payload.nome

    if payload.aliases is not None:
        eq.aliases = payload.aliases
    if payload.categoria_setor is not None:
        eq.categoria_setor = payload.categoria_setor
    if payload.template_descricao is not None:
        eq.template_descricao = payload.template_descricao
    if payload.notas is not None:
        eq.notas = payload.notas

    db.commit()
    db.refresh(eq)
    return _to_out(eq)


@router.delete("/{equipment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_equipment(equipment_id: int, db: Session = Depends(get_db)) -> Response:
    eq = db.get(Equipment, equipment_id)
    if not eq:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Equipamento não encontrado.")
    db.delete(eq)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/import", response_model=SpreadsheetImportResult)
async def import_equipments(
    file: UploadFile = File(...),
    update_existing: bool = Query(default=True, description="Atualizar registros com mesmo nome"),
    db: Session = Depends(get_db),
) -> SpreadsheetImportResult:
    content = await file.read()
    if not content:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Arquivo vazio.")
    try:
        return import_equipments_from_spreadsheet(
            db=db,
            filename=file.filename or "importacao.csv",
            content=content,
            update_existing=update_existing,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
