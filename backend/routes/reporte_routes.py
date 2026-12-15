"""
Rutas para consultas gerenciales y reportes de Minimarket Patty
"""

from datetime import date
from flask import Blueprint, Response, jsonify, request
from ..services.reporte_service import ReporteService
from ..services.pdf_service import generar_informe_pdf
from .decorators import solo_admin

reporte_bp = Blueprint("reportes", __name__, url_prefix="/api/reportes")


@reporte_bp.route("/dashboard", methods=["GET"])
def dashboard():
    resumen = ReporteService.resumen_dashboard()
    return jsonify(resumen), 200


@reporte_bp.route("/mas-vendidos", methods=["GET"])
def mas_vendidos():
    limite = request.args.get("limite", default=10, type=int)
    fecha_inicio = request.args.get("fecha_inicio")
    fecha_fin = request.args.get("fecha_fin")
    datos = ReporteService.reporte_mas_vendidos(
        limite=limite,
        fecha_inicio=fecha_inicio,
        fecha_fin=fecha_fin,
    )
    return jsonify(datos), 200


@reporte_bp.route("/diario", methods=["GET"])
def reporte_diario():
    fecha = request.args.get("fecha")
    datos = ReporteService.reporte_diario(fecha)
    return jsonify(datos), 200


@reporte_bp.route("/ventas-historial", methods=["GET"])
def ventas_historial():
    dias = request.args.get("dias", default=365, type=int)
    datos = ReporteService.historial_ventas_por_fecha(dias=dias)
    return jsonify(datos), 200


@reporte_bp.route("/productos", methods=["GET"])
@solo_admin
def reporte_productos():
    periodo = request.args.get("periodo", default="mensual")
    fecha_inicio = request.args.get("fecha_inicio")
    fecha_fin = request.args.get("fecha_fin")
    try:
        datos = ReporteService.reporte_productos_periodo(
            periodo=periodo,
            fecha_inicio=fecha_inicio,
            fecha_fin=fecha_fin,
        )
        return jsonify(datos), 200
    except ValueError as ve:
        return jsonify({"error": str(ve)}), 400


@reporte_bp.route("/financiero", methods=["GET"])
@solo_admin
def reporte_financiero():
    periodo = request.args.get("periodo", default="mensual")
    fecha_inicio = request.args.get("fecha_inicio")
    fecha_fin = request.args.get("fecha_fin")
    try:
        datos = ReporteService.resumen_financiero_periodo(
            periodo=periodo,
            fecha_inicio=fecha_inicio,
            fecha_fin=fecha_fin,
        )
        return jsonify(datos), 200
    except ValueError as ve:
        return jsonify({"error": str(ve)}), 400


@reporte_bp.route("/pdf", methods=["GET"])
@solo_admin
def descargar_informe_pdf():
    periodo = request.args.get("periodo", default="mensual")
    fecha_inicio = request.args.get("fecha_inicio")
    fecha_fin = request.args.get("fecha_fin")
    try:
        pdf_bytes = generar_informe_pdf(
            periodo=periodo,
            fecha_inicio=fecha_inicio,
            fecha_fin=fecha_fin,
        )
        nombre_archivo = f"informe_{periodo.strip().lower()}_{date.today().isoformat()}.pdf"
        return Response(
            pdf_bytes,
            mimetype="application/pdf",
            headers={
                "Content-Disposition": f'attachment; filename="{nombre_archivo}"',
                "Cache-Control": "no-store",
            },
        )
    except ValueError as ve:
        return jsonify({"error": str(ve)}), 400
