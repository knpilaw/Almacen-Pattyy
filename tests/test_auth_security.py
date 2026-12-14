"""
Pruebas de seguridad de contraseñas (PBKDF2-HMAC y migración transparente desde SHA-256).
"""

import hashlib
from backend.database import get_db_connection
from backend.services.auth_service import AuthService


def test_migracion_transparente_sha256_a_pbkdf2():
    legacy_hash = hashlib.sha256("clave_antigua".encode("utf-8")).hexdigest()
    conn = get_db_connection()
    try:
        conn.execute(
            """
            INSERT INTO usuarios (nombre_usuario, password_hash, nombre_completo, rol, activo)
            VALUES (?, ?, ?, 'CAJERO', 1)
            """,
            ("legacy_user", legacy_hash, "Usuario Legacy"),
        )
        conn.commit()
    finally:
        conn.close()

    # Contraseña incorrecta debe fallar sin alterar hash
    assert AuthService.autenticar("legacy_user", "otra_clave") is None

    # Contraseña correcta debe autenticar y migrar el hash a pbkdf2$...
    user = AuthService.autenticar("legacy_user", "clave_antigua")
    assert user is not None
    assert user.nombre_usuario == "legacy_user"

    conn = get_db_connection()
    try:
        row = conn.execute(
            "SELECT password_hash FROM usuarios WHERE nombre_usuario = ?",
            ("legacy_user",),
        ).fetchone()
        assert row is not None
        assert row["password_hash"].startswith("pbkdf2$200000$")
    finally:
        conn.close()

    # Nuevo login con el hash migrado sigue funcionando
    assert AuthService.autenticar("legacy_user", "clave_antigua") is not None
