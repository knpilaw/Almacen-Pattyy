"""
Decoradores reutilizables de autorización para rutas Flask.
"""

from functools import wraps
from flask import jsonify, session


def solo_admin(fn):
    """Restringe el endpoint únicamente a usuarios con rol ADMINISTRADOR."""
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if session.get("rol") != "ADMINISTRADOR":
            return jsonify({"error": "Acceso restringido a administradores."}), 403
        return fn(*args, **kwargs)
    return wrapper
