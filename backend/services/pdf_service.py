"""
Generador de informes financieros y de rotación de productos en PDF (ReportLab).
"""

from datetime import datetime
from io import BytesIO
from typing import Optional

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from ..config import load_config
from .reporte_service import ReporteService


def _clp(valor) -> str:
    n = int(round(float(valor or 0)))
    signo = "-" if n < 0 else ""
    return f"{signo}${abs(n):,}".replace(",", ".")


def _pie_pagina(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.HexColor("#6B7280"))
    canvas.drawString(
        15 * mm,
        10 * mm,
        f"Generado el {datetime.now().strftime('%d/%m/%Y %H:%M')} — Minimarket PATTY",
    )
    canvas.drawRightString(A4[0] - 15 * mm, 10 * mm, f"Página {doc.page}")
    canvas.restoreState()


def generar_informe_pdf(
    periodo: str = "mensual",
    fecha_inicio: Optional[str] = None,
    fecha_fin: Optional[str] = None,
) -> bytes:
    """Genera un informe gerencial PDF (bytes) con finanzas, categorías, top productos y recomendaciones."""
    fin = ReporteService.resumen_financiero_periodo(periodo, fecha_inicio, fecha_fin)
    prods_data = ReporteService.reporte_productos_periodo(periodo, fecha_inicio, fecha_fin)
    cfg = load_config()
    nombre_local = cfg.get("nombre_local") or "Minimarket PATTY"

    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        topMargin=16 * mm,
        bottomMargin=18 * mm,
        title=f"Informe {fin['etiqueta']} - {nombre_local}",
    )

    styles = getSampleStyleSheet()
    st_title = ParagraphStyle(
        "TitleCustom",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=15,
        textColor=colors.HexColor("#0A26FF"),
        spaceAfter=4,
    )
    st_sub = ParagraphStyle(
        "SubCustom",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        textColor=colors.HexColor("#4B5563"),
        spaceAfter=10,
    )
    st_h2 = ParagraphStyle(
        "H2Custom",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=11,
        textColor=colors.HexColor("#111827"),
        spaceBefore=10,
        spaceAfter=5,
    )
    st_note = ParagraphStyle(
        "NoteCustom",
        parent=styles["Normal"],
        fontName="Helvetica-Oblique",
        fontSize=7.5,
        textColor=colors.HexColor("#6B7280"),
        spaceAfter=6,
    )
    st_cell = ParagraphStyle(
        "CellCustom",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=7.5,
        leading=9,
    )

    story = []
    story.append(Paragraph(f"{nombre_local} — Informe de Ventas e Inversión", st_title))
    story.append(
        Paragraph(
            f"Período: <b>{fin['etiqueta']}</b> ({fin['fecha_inicio']} al {fin['fecha_fin']}) &nbsp;|&nbsp; "
            f"Emitido: {datetime.now().strftime('%d/%m/%Y %H:%M')}",
            st_sub,
        )
    )

    # 1. Resumen Financiero y de Inversión
    story.append(Paragraph("1. Resumen Financiero e Inversión", st_h2))
    inv = fin["inversion"]
    resumen_rows = [
        ["Indicador", "Valor", "Indicador de Inversión", "Valor"],
        ["Ventas Totales", _clp(fin["total_ventas"]), "Inventario Actual (a Costo)", _clp(inv["valor_inventario_costo"])],
        ["Costo Mercadería Vendida", _clp(fin["costo_mercaderia_vendida"]), "Valor Venta en Bodega", _clp(inv["valor_inventario_venta"])],
        ["Utilidad Bruta", _clp(fin["utilidad_bruta"]), "Ganancia Potencial en Bodega", _clp(inv["ganancia_potencial"])],
        ["Margen Bruto (%)", f"{fin['margen_pct']}%", "Compras del Período (est.)", _clp(inv["compras_periodo"])],
        ["N° Boletas / Ticket Prom.", f"{fin['n_boletas']} / {_clp(fin['ticket_promedio'])}", "Mermas del Período (est.)", _clp(inv["mermas_periodo"])],
    ]
    t_res = Table(resumen_rows, colWidths=[46 * mm, 38 * mm, 52 * mm, 44 * mm])
    t_res.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0A26FF")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8.5),
            ("ALIGN", (1, 1), (1, -1), "RIGHT"),
            ("ALIGN", (3, 1), (3, -1), "RIGHT"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F3F4F6")]),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#D1D5DB")),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ])
    )
    story.append(t_res)
    story.append(Paragraph(f"Nota: {inv['nota_compras']}", st_note))

    # 2. Ventas por Método de Pago
    story.append(Paragraph("2. Desglose por Medio de Pago", st_h2))
    mp_rows = [["Medio de Pago", "N° Boletas", "Total Recaudado"]]
    for mp in fin["por_metodo_pago"]:
        mp_rows.append([mp["metodo"].replace("_", " "), str(mp["boletas"]), _clp(mp["total"])])
    t_mp = Table(mp_rows, colWidths=[70 * mm, 40 * mm, 70 * mm])
    t_mp.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F2937")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8.5),
            ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F9FAFB")]),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#D1D5DB")),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ])
    )
    story.append(t_mp)

    # 3. Ventas por Categoría
    story.append(Paragraph("3. Desglose por Categoría", st_h2))
    if fin["por_categoria"]:
        cat_rows = [["Categoría", "Unid.", "Ingresos", "Costo", "Utilidad", "Margen"]]
        for c in fin["por_categoria"]:
            cat_rows.append([
                c["categoria"],
                str(c["unidades"]),
                _clp(c["ingresos"]),
                _clp(c["costo"]),
                _clp(c["utilidad"]),
                f"{c['margen_pct']}%",
            ])
        t_cat = Table(cat_rows, colWidths=[52 * mm, 18 * mm, 30 * mm, 30 * mm, 30 * mm, 20 * mm], repeatRows=1)
        t_cat.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F2937")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F9FAFB")]),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#D1D5DB")),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ])
        )
        story.append(t_cat)
    else:
        story.append(Paragraph("No se registraron ventas por categoría en este período.", st_sub))

    # 4. Top Productos Vendidos
    story.append(Paragraph("4. Detalle de Productos Vendidos", st_h2))
    vendidos = [p for p in prods_data["productos"] if p["unidades_vendidas"] > 0]
    if vendidos:
        prod_rows = [["Producto", "Unid.", "Ingresos", "Costo", "Utilidad", "Marg.", "Stock", "Recomendación"]]
        for p in vendidos:
            prod_rows.append([
                Paragraph(p["nombre"], st_cell),
                str(p["unidades_vendidas"]),
                _clp(p["ingresos"]),
                _clp(p["costo_total"]),
                _clp(p["utilidad"]),
                f"{p['margen_pct']}%",
                str(p["stock_actual"]),
                p["recomendacion"],
            ])
        t_prod = Table(
            prod_rows,
            colWidths=[54 * mm, 12 * mm, 22 * mm, 22 * mm, 22 * mm, 13 * mm, 12 * mm, 25 * mm],
            repeatRows=1,
        )
        t_prod.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0A26FF")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 7.5),
                ("ALIGN", (1, 1), (6, -1), "RIGHT"),
                ("ALIGN", (7, 1), (7, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F3F4F6")]),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#D1D5DB")),
                ("TOPPADDING", (0, 0), (-1, -1), 3.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
            ])
        )
        story.append(t_prod)
    else:
        story.append(Paragraph("Sin productos vendidos en el período seleccionado.", st_sub))

    # 5. Recomendaciones de Inversión
    story.append(Paragraph("5. Recomendaciones de Inversión", st_h2))
    invertir = [p for p in prods_data["productos"] if p["recomendacion"] == "INVERTIR MÁS"]
    reducir = [p for p in prods_data["productos"] if p["recomendacion"] == "REDUCIR COMPRA"]

    if invertir:
        story.append(Paragraph("<b>Priorizar reposición (INVERTIR MÁS):</b>", st_cell))
        for p in invertir:
            cob = f"{p['dias_cobertura']} días" if p["dias_cobertura"] is not None else "N/A"
            story.append(
                Paragraph(
                    f"• {p['nombre']} — {p['unidades_vendidas']} u. vendidas, stock actual {p['stock_actual']} u. (cobertura est.: {cob}).",
                    st_cell,
                )
            )
        story.append(Spacer(1, 4))
    else:
        story.append(Paragraph("No hay productos críticos marcados como INVERTIR MÁS en este período.", st_cell))

    if reducir:
        story.append(Spacer(1, 4))
        story.append(Paragraph("<b>Sobre-stock / baja rotación (REDUCIR COMPRA):</b>", st_cell))
        for p in reducir:
            cob = f"{p['dias_cobertura']} días" if p["dias_cobertura"] is not None else "N/A"
            story.append(
                Paragraph(
                    f"• {p['nombre']} — {p['unidades_vendidas']} u. vendidas, stock actual {p['stock_actual']} u. (cobertura est.: {cob}).",
                    st_cell,
                )
            )

    doc.build(story, onFirstPage=_pie_pagina, onLaterPages=_pie_pagina)
    return buffer.getvalue()
