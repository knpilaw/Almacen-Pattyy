"""
Rutas para transacciones de venta en el POS
"""

from flask import Blueprint, jsonify, request, session
from ..config import load_config
from ..services.venta_service import VentaService
from .decorators import solo_admin

venta_bp = Blueprint("ventas", __name__, url_prefix="/api/ventas")


@venta_bp.route("", methods=["POST"])
def registrar_venta():
    data = request.get_json(silent=True) or {}
    items = data.get("items", [])
    metodo_pago = data.get("metodo_pago", "EFECTIVO").upper()
    monto_pagado = int(data.get("monto_pagado", 0))

    # Identificar cajero/usuario (usa sesión o ID enviado o por defecto el usuario 1)
    usuario_id = session.get("usuario_id") or int(data.get("usuario_id", 1))

    if not items:
        return jsonify({"error": "Debe agregar al menos un producto a la venta."}), 400

    try:
        venta = VentaService.procesar_venta(
            usuario_id=usuario_id,
            items=items,
            metodo_pago=metodo_pago,
            monto_pagado=monto_pagado,
        )
        return jsonify({
            "mensaje": "Venta procesada exitosamente.",
            "venta": venta.to_dict(),
        }), 201
    except ValueError as ve:
        return jsonify({"error": str(ve)}), 400
    except Exception as e:
        return jsonify({"error": f"Error inesperado al registrar venta: {str(e)}"}), 500


@venta_bp.route("", methods=["GET"])
def listar_ventas():
    limite = request.args.get("limite", default=50, type=int)
    offset = request.args.get("offset", default=0, type=int)
    busqueda = request.args.get("busqueda", type=str)
    fecha_inicio = request.args.get("fecha_inicio", type=str)
    fecha_fin = request.args.get("fecha_fin", type=str)
    metodo_pago = request.args.get("metodo_pago", type=str)
    ventas = VentaService.listar_recientes(
        limit=limite,
        offset=offset,
        busqueda=busqueda,
        fecha_inicio=fecha_inicio,
        fecha_fin=fecha_fin,
        metodo_pago=metodo_pago,
    )
    return jsonify([v.to_dict() for v in ventas]), 200


@venta_bp.route("/<int:venta_id>", methods=["GET"])
def obtener_venta(venta_id):
    venta = VentaService.obtener_por_id(venta_id)
    if not venta:
        return jsonify({"error": "Venta no encontrada."}), 404
    return jsonify(venta.to_dict()), 200


@venta_bp.route("/<int:venta_id>/ticket", methods=["GET"])
def obtener_ticket_venta(venta_id):
    venta = VentaService.obtener_por_id(venta_id)
    if not venta:
        return jsonify({"error": "Venta no encontrada."}), 404
    cfg = load_config()
    datos = venta.to_dict()
    datos["nombre_local"] = cfg.get("nombre_local", "Minimarket PATTY")
    datos["ticket_ancho_mm"] = int(cfg.get("ticket_ancho_mm", 80))
    return jsonify(datos), 200


@venta_bp.route("/<int:venta_id>", methods=["DELETE"])
@solo_admin
def eliminar_venta(venta_id):
    data = request.get_json(silent=True) or {}
    if "devolver_stock" in data:
        devolver_stock = bool(data["devolver_stock"])
    else:
        devolver_stock = request.args.get("devolver_stock", default="true").lower() != "false"

    try:
        resultado = VentaService.eliminar_venta(venta_id=venta_id, devolver_stock=devolver_stock)
        return jsonify(resultado), 200
    except LookupError as le:
        return jsonify({"error": str(le)}), 404
    except Exception as exc:
        return jsonify({"error": f"No se pudo eliminar la boleta: {exc}"}), 500


@venta_bp.route("/reset", methods=["POST"])
@solo_admin
def resetear_ventas():
    data = request.get_json(silent=True) or {}
    confirmacion = str(data.get("confirmacion", "")).strip()
    password = str(data.get("password", ""))

    if confirmacion != "RESETEAR":
        return jsonify({"error": "Debe escribir exactamente 'RESETEAR' para confirmar."}), 400
    if not password:
        return jsonify({"error": "Debe ingresar su contraseña de administrador."}), 400

    admin_id = session.get("usuario_id")
    try:
        resultado = VentaService.resetear_ventas(admin_id=admin_id, password=password)
        return jsonify(resultado), 200
    except PermissionError as pe:
        return jsonify({"error": str(pe)}), 403
    except Exception as exc:
        return jsonify({"error": f"No se pudo completar el reseteo: {exc}"}), 500
