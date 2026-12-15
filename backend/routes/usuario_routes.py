"""
Rutas API para administración de usuarios (solo Administrador / Dueña).
"""

from flask import Blueprint, jsonify, request, session
from ..services.auth_service import AuthService
from .decorators import solo_admin

usuario_bp = Blueprint("usuarios", __name__, url_prefix="/api/usuarios")


@usuario_bp.route("", methods=["GET"])
@solo_admin
def listar_usuarios():
    incluir_inactivos = request.args.get("incluir_inactivos", default="true").lower() == "true"
    usuarios = AuthService.listar_usuarios(incluir_inactivos=incluir_inactivos)
    return jsonify([u.to_dict() for u in usuarios]), 200


@usuario_bp.route("", methods=["POST"])
@solo_admin
def crear_usuario():
    data = request.get_json(silent=True) or {}
    try:
        nuevo = AuthService.crear_usuario(
            nombre_usuario=data.get("nombre_usuario", ""),
            password=data.get("password", ""),
            nombre_completo=data.get("nombre_completo", ""),
            rol=(data.get("rol") or "").strip().upper(),
        )
        return jsonify({
            "mensaje": "Usuario creado correctamente.",
            "usuario": nuevo.to_dict(),
        }), 201
    except ValueError as ve:
        return jsonify({"error": str(ve)}), 400


@usuario_bp.route("/<int:usuario_id>", methods=["PUT"])
@solo_admin
def actualizar_usuario(usuario_id):
    data = request.get_json(silent=True) or {}
    rol = data.get("rol")
    if rol is not None:
        rol = str(rol).strip().upper()
    try:
        actualizado = AuthService.actualizar_usuario(
            usuario_id=usuario_id,
            nombre_completo=data.get("nombre_completo"),
            rol=rol,
        )
        return jsonify({
            "mensaje": "Usuario actualizado correctamente.",
            "usuario": actualizado.to_dict(),
        }), 200
    except ValueError as ve:
        return jsonify({"error": str(ve)}), 400


@usuario_bp.route("/<int:usuario_id>/password", methods=["PUT"])
@solo_admin
def cambiar_password(usuario_id):
    data = request.get_json(silent=True) or {}
    try:
        AuthService.cambiar_password(usuario_id, data.get("password", ""))
        return jsonify({"mensaje": "Contraseña actualizada correctamente."}), 200
    except ValueError as ve:
        return jsonify({"error": str(ve)}), 400


@usuario_bp.route("/<int:usuario_id>", methods=["DELETE"])
@solo_admin
def desactivar_usuario(usuario_id):
    solicitante_id = session.get("usuario_id")
    try:
        usuario = AuthService.desactivar_usuario(usuario_id, solicitante_id=solicitante_id)
        return jsonify({
            "mensaje": f"Usuario '{usuario.nombre_usuario}' desactivado.",
            "usuario": usuario.to_dict(),
        }), 200
    except ValueError as ve:
        return jsonify({"error": str(ve)}), 400


@usuario_bp.route("/<int:usuario_id>/reactivar", methods=["POST"])
@solo_admin
def reactivar_usuario(usuario_id):
    try:
        usuario = AuthService.reactivar_usuario(usuario_id)
        return jsonify({
            "mensaje": f"Usuario '{usuario.nombre_usuario}' reactivado.",
            "usuario": usuario.to_dict(),
        }), 200
    except ValueError as ve:
        return jsonify({"error": str(ve)}), 400
