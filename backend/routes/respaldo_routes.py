"""
Rutas API para gestión de respaldos locales y Google Drive (solo Administrador).
"""

from functools import wraps
from flask import Blueprint, jsonify, request, session
from ..config import load_config, save_config
from ..services.backup_service import BackupService

respaldo_bp = Blueprint("respaldos", __name__, url_prefix="/api/respaldos")


def solo_admin(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if session.get("rol") != "ADMINISTRADOR":
            return jsonify({"error": "Acceso restringido a administradores."}), 403
        return fn(*args, **kwargs)
    return wrapper


@respaldo_bp.route("", methods=["GET"])
@solo_admin
def listar_respaldos():
    cfg = load_config()
    return jsonify({
        "respaldos": BackupService.listar_respaldos_locales(),
        "ultimo_respaldo_diario": cfg.get("ultimo_respaldo_diario"),
        "backup_local_dir": cfg.get("backup_local_dir"),
        "drive": BackupService.estado_drive(),
    }), 200


@respaldo_bp.route("", methods=["POST"])
@solo_admin
def crear_respaldo_manual():
    data = request.get_json(silent=True) or {}
    motivo = data.get("motivo", "manual")
    try:
        resultado = BackupService.crear_respaldo(motivo=motivo, subir_a_drive=True)
        return jsonify(resultado), 201
    except Exception as exc:
        return jsonify({"error": f"No se pudo crear el respaldo: {exc}"}), 500


@respaldo_bp.route("/restaurar", methods=["POST"])
@solo_admin
def restaurar_respaldo():
    data = request.get_json(silent=True) or {}
    archivo = (data.get("archivo") or "").strip()
    if not archivo:
        return jsonify({"error": "Debe indicar el nombre del archivo de respaldo a restaurar."}), 400
    try:
        resultado = BackupService.restaurar_respaldo(archivo)
        return jsonify(resultado), 200
    except (FileNotFoundError, ValueError) as ve:
        return jsonify({"error": str(ve)}), 400
    except Exception as exc:
        return jsonify({"error": f"Error al restaurar respaldo: {exc}"}), 500


@respaldo_bp.route("/config", methods=["GET"])
@solo_admin
def obtener_config_respaldos():
    cfg = load_config()
    return jsonify({
        "backup_local_dir": cfg.get("backup_local_dir"),
        "backup_keep_daily": int(cfg.get("backup_keep_daily", 14)),
        "backup_keep_weekly": int(cfg.get("backup_keep_weekly", 8)),
        "gdrive_enabled": bool(cfg.get("gdrive_enabled", False)),
        "ticket_ancho_mm": int(cfg.get("ticket_ancho_mm", 80)),
        "ticket_auto_imprimir": bool(cfg.get("ticket_auto_imprimir", False)),
        "nombre_local": cfg.get("nombre_local", "Minimarket Patty"),
        "drive": BackupService.estado_drive(),
    }), 200


@respaldo_bp.route("/config", methods=["PUT"])
@solo_admin
def actualizar_config_respaldos():
    data = request.get_json(silent=True) or {}
    cfg = load_config()

    if "backup_local_dir" in data:
        try:
            ruta_valida = BackupService.validar_carpeta_escribible(data["backup_local_dir"])
            cfg["backup_local_dir"] = ruta_valida
        except Exception as exc:
            return jsonify({"error": f"La carpeta seleccionada no es válida o no tiene permisos de escritura: {exc}"}), 400

    if "backup_keep_daily" in data:
        keep_daily = int(data["backup_keep_daily"])
        if keep_daily < 1 or keep_daily > 365:
            return jsonify({"error": "Los respaldos diarios a conservar deben estar entre 1 y 365."}), 400
        cfg["backup_keep_daily"] = keep_daily

    if "backup_keep_weekly" in data:
        keep_weekly = int(data["backup_keep_weekly"])
        if keep_weekly < 0 or keep_weekly > 104:
            return jsonify({"error": "Los respaldos semanales a conservar deben estar entre 0 y 104."}), 400
        cfg["backup_keep_weekly"] = keep_weekly

    if "gdrive_enabled" in data:
        cfg["gdrive_enabled"] = bool(data["gdrive_enabled"])

    if "ticket_ancho_mm" in data:
        ancho = int(data["ticket_ancho_mm"])
        if ancho in (58, 80):
            cfg["ticket_ancho_mm"] = ancho

    if "ticket_auto_imprimir" in data:
        cfg["ticket_auto_imprimir"] = bool(data["ticket_auto_imprimir"])

    if "nombre_local" in data and str(data["nombre_local"]).strip():
        cfg["nombre_local"] = str(data["nombre_local"]).strip()

    save_config(cfg)
    return jsonify({
        "mensaje": "Configuración guardada correctamente.",
        "backup_local_dir": cfg["backup_local_dir"],
        "backup_keep_daily": cfg["backup_keep_daily"],
        "backup_keep_weekly": cfg["backup_keep_weekly"],
        "gdrive_enabled": cfg["gdrive_enabled"],
        "ticket_ancho_mm": cfg["ticket_ancho_mm"],
        "ticket_auto_imprimir": cfg["ticket_auto_imprimir"],
        "nombre_local": cfg["nombre_local"],
    }), 200


@respaldo_bp.route("/drive/conectar", methods=["POST"])
@solo_admin
def conectar_drive():
    try:
        estado = BackupService.conectar_drive()
        return jsonify({
            "mensaje": "Google Drive conectado correctamente.",
            "drive": estado,
        }), 200
    except FileNotFoundError as fnf:
        return jsonify({"error": str(fnf)}), 400
    except Exception as exc:
        return jsonify({"error": f"No se pudo conectar con Google Drive: {exc}"}), 500


@respaldo_bp.route("/drive/desconectar", methods=["POST"])
@solo_admin
def desconectar_drive():
    estado = BackupService.desconectar_drive()
    return jsonify({
        "mensaje": "Google Drive desconectado.",
        "drive": estado,
    }), 200
