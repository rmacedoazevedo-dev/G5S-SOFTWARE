from datetime import datetime
import io
from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

from app.config import G5S_LOGO_WHITE_PATH
from app.schemas.memorial import DocxExportRequest

G5S_NAVY = RGBColor(0x15, 0x36, 0x57)
G5S_TEAL = RGBColor(0x47, 0x9D, 0x94)
TEXT_DARK = RGBColor(0x1F, 0x29, 0x37)
TEXT_MUTED = RGBColor(0x6B, 0x72, 0x80)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)


def _shade_cell(cell, hex_color: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), hex_color)
    tc_pr.append(shd)


def _set_cell_margins(cell, top=80, bottom=80, left=120, right=120) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    tc_mar = OxmlElement("w:tcMar")
    for side, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        node = OxmlElement(f"w:{side}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tc_mar.append(node)
    tc_pr.append(tc_mar)


def _set_cell_borders(cell, **kwargs: dict[str, str]) -> None:
    """Set individual cell borders: top/bottom/left/right -> {'val': 'single', 'sz': '12', 'color': '479D94'}."""
    tc_pr = cell._tc.get_or_add_tcPr()
    tc_borders = tc_pr.first_child_found_in("w:tcBorders")
    if tc_borders is None:
        tc_borders = OxmlElement("w:tcBorders")
        tc_pr.append(tc_borders)
    for edge, spec in kwargs.items():
        edge_el = tc_borders.find(qn(f"w:{edge}"))
        if edge_el is None:
            edge_el = OxmlElement(f"w:{edge}")
            tc_borders.append(edge_el)
        for attr, val in spec.items():
            edge_el.set(qn(f"w:{attr}"), str(val))


def _remove_table_borders(table) -> None:
    tbl_pr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "none")
        borders.append(el)
    tbl_pr.append(borders)


def _add_g5s_letterhead_banner(doc: Document, titulo: str, razao_social: str, num_produtos: int) -> None:
    """Add official Grupo G5S navy letterhead banner with white logo and teal accent line."""
    banner = doc.add_table(rows=1, cols=2)
    banner.alignment = WD_TABLE_ALIGNMENT.CENTER
    _remove_table_borders(banner)

    c_logo, c_meta = banner.rows[0].cells
    c_logo.width = Cm(6.5)
    c_meta.width = Cm(10.1)

    for cell in (c_logo, c_meta):
        _shade_cell(cell, "153657")
        _set_cell_margins(cell, top=160, bottom=160, left=180, right=180)
        _set_cell_borders(
            cell,
            bottom={"val": "single", "sz": "24", "color": "479D94"},
        )
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER

    p_logo = c_logo.paragraphs[0]
    p_logo.space_before = Pt(0)
    p_logo.space_after = Pt(0)
    if G5S_LOGO_WHITE_PATH.exists():
        run_img = p_logo.add_run()
        run_img.add_picture(str(G5S_LOGO_WHITE_PATH), width=Cm(5.2))
    else:
        r_fallback = p_logo.add_run("GRUPO G5S")
        r_fallback.bold = True
        r_fallback.font.size = Pt(16)
        r_fallback.font.color.rgb = WHITE

    p_meta = c_meta.paragraphs[0]
    p_meta.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p_meta.space_before = Pt(0)
    p_meta.space_after = Pt(2)
    r_title = p_meta.add_run(titulo.upper())
    r_title.bold = True
    r_title.font.name = "Calibri"
    r_title.font.size = Pt(11.5)
    r_title.font.color.rgb = WHITE

    p_sub = c_meta.add_paragraph()
    p_sub.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p_sub.space_before = Pt(0)
    p_sub.space_after = Pt(0)
    meta_line = (
        f"{razao_social} • " if razao_social else ""
    ) + f"{num_produtos} fluxo(s) • {datetime.now().strftime('%d/%m/%Y')}"
    r_sub = p_sub.add_run(meta_line)
    r_sub.font.name = "Calibri"
    r_sub.font.size = Pt(8.5)
    r_sub.font.color.rgb = RGBColor(0x9B, 0xD1, 0xCA)

    spacer = doc.add_paragraph()
    spacer.space_after = Pt(6)


def _add_signature_block(doc: Document, responsavel_tecnico: str, razao_social: str) -> None:
    """Add formal technical responsibility signature block for client RT and Grupo G5S."""
    sp = doc.add_paragraph()
    sp.space_before = Pt(18)
    sp.space_after = Pt(4)
    sp.paragraph_format.keep_with_next = True
    r_sec = sp.add_run("RESPONSABILIDADE TÉCNICA E APROVAÇÃO")
    r_sec.bold = True
    r_sec.font.size = Pt(10.5)
    r_sec.font.color.rgb = G5S_NAVY

    p_date = doc.add_paragraph()
    p_date.space_after = Pt(24)
    p_date.paragraph_format.keep_with_next = True
    r_date = p_date.add_run(f"Viçosa – MG, {datetime.now().strftime('%d/%m/%Y')}.")
    r_date.font.size = Pt(9.5)
    r_date.font.color.rgb = TEXT_MUTED

    sig_table = doc.add_table(rows=1, cols=2)
    sig_table.alignment = WD_TABLE_ALIGNMENT.CENTER
    _remove_table_borders(sig_table)

    left_cell, right_cell = sig_table.rows[0].cells
    for cell in (left_cell, right_cell):
        _set_cell_margins(cell, top=120, bottom=80, left=140, right=140)
        _set_cell_borders(
            cell,
            top={"val": "single", "sz": "6", "color": "64748B"},
        )

    p_left = left_cell.paragraphs[0]
    p_left.alignment = WD_ALIGN_PARAGRAPH.CENTER
    rl1 = p_left.add_run(responsavel_tecnico or "Responsável Técnico do Estabelecimento")
    rl1.bold = True
    rl1.font.size = Pt(9.5)
    rl1.font.color.rgb = G5S_NAVY
    p_left_sub = left_cell.add_paragraph()
    p_left_sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    rl2 = p_left_sub.add_run(
        f"Responsável Técnico — {razao_social}" if razao_social else "Responsável Técnico (CRMV / CRQ)"
    )
    rl2.font.size = Pt(8.5)
    rl2.font.color.rgb = TEXT_MUTED

    p_right = right_cell.paragraphs[0]
    p_right.alignment = WD_ALIGN_PARAGRAPH.CENTER
    rr1 = p_right.add_run("G5S Projetos e Consultoria LTDA")
    rr1.bold = True
    rr1.font.size = Pt(9.5)
    rr1.font.color.rgb = G5S_NAVY
    p_right_sub = right_cell.add_paragraph()
    p_right_sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    rr2 = p_right_sub.add_run("CNPJ: 04.621.411/0001-55 • Engenharia de Projetos Agroindustriais")
    rr2.font.size = Pt(8.5)
    rr2.font.color.rgb = TEXT_MUTED


def generate_memorial_docx(payload: DocxExportRequest) -> bytes:
    """Generate a G5S-branded .docx Memorial Técnico de Descrição de Fluxos de Produção."""
    doc = Document()

    # Page margins, running header (pages 2+), and institutional G5S footer
    for section in doc.sections:
        section.top_margin = Cm(1.8)
        section.bottom_margin = Cm(2.0)
        section.left_margin = Cm(2.2)
        section.right_margin = Cm(2.2)
        section.different_first_page_header_footer = True

        # Running header on subsequent pages
        header_p = section.header.paragraphs[0]
        header_p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        hrun = header_p.add_run(
            f"Grupo G5S • {payload.titulo}"
            + (
                f" — {payload.estabelecimento.razao_social}"
                if payload.estabelecimento.razao_social
                else ""
            )
        )
        hrun.font.name = "Calibri"
        hrun.font.size = Pt(8.5)
        hrun.font.color.rgb = TEXT_MUTED

        # Institutional footer on both first page and subsequent pages
        footer_text = (
            "G5S Projetos e Consultoria LTDA • CNPJ 04.621.411/0001-55 • "
            "Av. Professor Alberto Álvaro, 99 – Bairro Ramos, Viçosa – MG • CEP 36570-236 • "
            "Tel.: (31) 3891-0234 • www.grupog5s.com.br"
        )
        for footer_obj in (section.first_page_footer, section.footer):
            fp = footer_obj.paragraphs[0]
            fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
            frun = fp.add_run(footer_text)
            frun.font.name = "Calibri"
            frun.font.size = Pt(7.5)
            frun.font.color.rgb = TEXT_MUTED

    # Base Normal style
    normal_style = doc.styles["Normal"]
    normal_style.font.name = "Calibri"
    normal_style.font.size = Pt(10.5)
    normal_style.font.color.rgb = TEXT_DARK

    # Official G5S Letterhead Banner with Logo
    _add_g5s_letterhead_banner(
        doc=doc,
        titulo=payload.titulo,
        razao_social=payload.estabelecimento.razao_social,
        num_produtos=len(payload.produtos),
    )

    # Establishment info table
    est = payload.estabelecimento
    est_rows = [
        ("Razão Social", est.razao_social or "Não informado"),
        ("CNPJ", est.cnpj or "Não informado"),
        ("Classificação", est.classificacao or "Não informado"),
        (
            "Capacidade Diária",
            f"{est.capacidade_diaria_litros:,.0f} L/dia".replace(",", ".")
            if est.capacidade_diaria_litros > 0
            else "Não informado",
        ),
        ("Responsável Técnico", est.responsavel_tecnico or "Não informado"),
    ]

    est_table = doc.add_table(rows=len(est_rows), cols=2)
    est_table.alignment = WD_TABLE_ALIGNMENT.CENTER
    est_table.style = "Table Grid"
    for idx, (label, val) in enumerate(est_rows):
        c0, c1 = est_table.rows[idx].cells
        _shade_cell(c0, "EEF4F8")
        _set_cell_margins(c0)
        _set_cell_margins(c1)
        p0 = c0.paragraphs[0]
        r0 = p0.add_run(label)
        r0.bold = True
        r0.font.size = Pt(9.5)
        r0.font.color.rgb = G5S_NAVY

        p1 = c1.paragraphs[0]
        r1 = p1.add_run(val)
        r1.font.size = Pt(9.5)
        r1.font.color.rgb = TEXT_DARK

    doc.add_paragraph()

    # Products sections
    for p_idx, prod in enumerate(payload.produtos, start=1):
        h1 = doc.add_paragraph()
        h1.space_before = Pt(10)
        h1.space_after = Pt(6)
        h1.paragraph_format.keep_with_next = True
        h1_run = h1.add_run(f"{p_idx}. FLUXO DE PRODUÇÃO — {prod.nome.upper()}")
        h1_run.bold = True
        h1_run.font.size = Pt(13)
        h1_run.font.color.rgb = G5S_NAVY

        # Sequential steps
        for step in prod.etapas:
            step_header = doc.add_paragraph()
            step_header.space_before = Pt(6)
            step_header.space_after = Pt(2)
            step_header.paragraph_format.keep_with_next = True

            qty_prefix = f"{step.quantidade}× " if step.quantidade > 1 else ""
            tag_part = f" [{step.tag}]" if step.tag else ""
            sector_part = f" — {step.setor}" if step.setor else ""

            sr = step_header.add_run(f"{p_idx}.{step.ordem}. {qty_prefix}{step.nome}{tag_part}")
            sr.bold = True
            sr.font.size = Pt(10.5)
            sr.font.color.rgb = G5S_NAVY

            if sector_part:
                sec_run = step_header.add_run(sector_part)
                sec_run.font.size = Pt(9.5)
                sec_run.font.color.rgb = G5S_TEAL

            body_p = doc.add_paragraph()
            body_p.space_after = Pt(4)
            body_text = (
                step.texto.strip()
                if step.texto and step.texto.strip()
                else "[Descrição técnica pendente de revisão]"
            )
            br = body_p.add_run(body_text)
            br.font.size = Pt(10)
            br.font.color.rgb = TEXT_DARK

        # Equipment summary table for this product
        if payload.incluir_tabela_equipamentos and prod.etapas:
            tbl_title = doc.add_paragraph()
            tbl_title.space_before = Pt(8)
            tbl_title.space_after = Pt(4)
            tbl_title.paragraph_format.keep_with_next = True
            tr = tbl_title.add_run(f"Resumo de Equipamentos — {prod.nome}")
            tr.bold = True
            tr.font.size = Pt(10)
            tr.font.color.rgb = G5S_NAVY

            eq_table = doc.add_table(rows=1 + len(prod.etapas), cols=5)
            eq_table.alignment = WD_TABLE_ALIGNMENT.CENTER
            eq_table.style = "Table Grid"
            headers = ["Ordem", "TAG", "Equipamento", "Setor", "Qtd. / Cap."]

            for col_idx, h_text in enumerate(headers):
                cell = eq_table.rows[0].cells[col_idx]
                _shade_cell(cell, "153657")
                _set_cell_margins(cell)
                p = cell.paragraphs[0]
                r = p.add_run(h_text)
                r.bold = True
                r.font.size = Pt(9)
                r.font.color.rgb = WHITE

            for r_idx, step in enumerate(prod.etapas, start=1):
                cap_str = f"{step.capacidade} {step.unidade}".strip()
                qty_cap = f"{step.quantidade} un." + (f" ({cap_str})" if cap_str else "")
                vals = [
                    str(step.ordem),
                    step.tag or "—",
                    step.nome,
                    step.setor or "—",
                    qty_cap,
                ]
                for col_idx, val in enumerate(vals):
                    cell = eq_table.rows[r_idx].cells[col_idx]
                    if r_idx % 2 == 0:
                        _shade_cell(cell, "F8F8F9")
                    _set_cell_margins(cell, top=60, bottom=60, left=90, right=90)
                    p = cell.paragraphs[0]
                    r = p.add_run(val)
                    r.font.size = Pt(8.5)
                    r.font.color.rgb = TEXT_DARK

        if p_idx < len(payload.produtos):
            doc.add_page_break()

    # Signature block at the end of the Memorial
    _add_signature_block(
        doc=doc,
        responsavel_tecnico=est.responsavel_tecnico,
        razao_social=est.razao_social,
    )

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
