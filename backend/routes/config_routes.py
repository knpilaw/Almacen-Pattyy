"""
Rutas de configuración general y de impresión de tickets para Minimarket Patty.
"""

from flask import Blueprint, jsonify, request, session
from ..config import load_config, save_config

config_bp = Blueprint("config", __name__, url_prefix="/api/config")


@config_bp.route("/ticket", methods=["GET"])
def obtener_config_ticket():
    cfg = load_config()
    return jsonify({
        "nombre_local": cfg.get("nombre_local", "Minimarket Patty"),
        "ticket_ancho_mm": int(cfg.get("ticket_ancho_mm", 80)),
        "ticket_auto_imprimir": bool(cfg.get("ticket_auto_imprimir", False)),
    }), 200


@config_bp.route("/ticket", methods=["PUT"])
def actualizar_config_ticket():
    if session.get("rol") != "ADMINISTRADOR":
        return jsonify({"error": "Solo un administrador puede modificar la configuración."}), 403

    data = request.get_json(silent=True) or {}
    cfg = load_config()

    if "nombre_local" in data:
        nombre = str(data["nombre_local"]).strip()
        if nombre:
            cfg["nombre_local"] = nombre

    if "ticket_ancho_mm" in data:
        ancho = int(data["ticket_ancho_mm"])
        if ancho not in (58, 80):
            return jsonify({"error": "El ancho de ticket debe ser 58 o 80 mm."}), 400
        cfg["ticket_ancho_mm"] = ancho

    if "ticket_auto_imprimir" in data:
        cfg["ticket_auto_imprimir"] = bool(data["ticket_auto_imprimir"])

    save_config(cfg)
    return jsonify({
        "mensaje": "Configuración de ticket actualizada.",
        "nombre_local": cfg["nombre_local"],
        "ticket_ancho_mm": cfg["ticket_ancho_mm"],
        "ticket_auto_imprimir": cfg["ticket_auto_imprimir"],
    }), 200
