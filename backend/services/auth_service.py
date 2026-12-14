"""
Servicio de Autenticación y Gestión de Usuarios.
Usa PBKDF2-HMAC-SHA256 con salt aleatorio (200.000 iteraciones) y migración
transparente desde hashes SHA-256 heredados al iniciar sesión correctamente.
"""

import hashlib
import hmac
import secrets
from typing import List, Optional, Tuple
from ..database import get_db_connection
from ..models.usuario import Usuario

PBKDF2_ITERATIONS = 200_000


def hash_password(password: str, salt_hex: Optional[str] = None) -> str:
    """Genera hash PBKDF2-HMAC-SHA256 con formato: pbkdf2$<iter>$<salt_hex>$<hash_hex>."""
    salt = salt_hex or secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac(
        "sha256",
        password.strip().encode("utf-8"),
        bytes.fromhex(salt),
        PBKDF2_ITERATIONS,
    ).hex()
    return f"pbkdf2${PBKDF2_ITERATIONS}${salt}${dk}"


def verify_password(password: str, stored_hash: str) -> Tuple[bool, bool]:
    """
    Verifica una contraseña contra el hash almacenado.
    Retorna (es_valida, necesita_rehash).
    """
    if not stored_hash:
        return False, False

    if stored_hash.startswith("pbkdf2$"):
        try:
            _, iters_str, salt_hex, expected_hex = stored_hash.split("$", 3)
            iters = int(iters_str)
            dk = hashlib.pbkdf2_hmac(
                "sha256",
                password.strip().encode("utf-8"),
                bytes.fromhex(salt_hex),
                iters,
            ).hex()
            return hmac.compare_digest(dk, expected_hex), False
        except (ValueError, TypeError):
            return False, False

    # Compatibilidad con hashes SHA-256 antiguos sin salt
    legacy = hashlib.sha256(password.strip().encode("utf-8")).hexdigest()
    if hmac.compare_digest(legacy, stored_hash):
        return True, True
    return False, False


class AuthService:
    @staticmethod
    def autenticar(nombre_usuario: str, password: str) -> Optional[Usuario]:
        """Verifica credenciales, migra hashes antiguos a PBKDF2 y retorna el usuario."""
        conn = get_db_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT * FROM usuarios 
                WHERE LOWER(nombre_usuario) = LOWER(?) AND activo = 1
                """,
                (nombre_usuario.strip(),),
            )
            row = cursor.fetchone()
            if not row:
                return None

            valido, necesita_rehash = verify_password(password, row["password_hash"])
            if not valido:
                return None

            if necesita_rehash:
                nuevo_hash = hash_password(password)
                cursor.execute(
                    "UPDATE usuarios SET password_hash = ? WHERE id = ?",
                    (nuevo_hash, row["id"]),
                )
                conn.commit()

            return Usuario.from_row(row)
        finally:
            conn.close()

    @staticmethod
    def obtener_por_id(usuario_id: int) -> Optional[Usuario]:
        conn = get_db_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM usuarios WHERE id = ?", (usuario_id,))
            row = cursor.fetchone()
            return Usuario.from_row(row) if row else None
        finally:
            conn.close()

    @staticmethod
    def listar_usuarios() -> List[Usuario]:
        conn = get_db_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM usuarios ORDER BY id ASC")
            return [Usuario.from_row(r) for r in cursor.fetchall()]
        finally:
            conn.close()

    @staticmethod
    def crear_usuario(nombre_usuario: str, password: str, nombre_completo: str, rol: str) -> Usuario:
        if rol not in ("ADMINISTRADOR", "CAJERO"):
            raise ValueError("Rol inválido. Debe ser 'ADMINISTRADOR' o 'CAJERO'.")

        hashed = hash_password(password)
        conn = get_db_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO usuarios (nombre_usuario, password_hash, nombre_completo, rol, activo)
                VALUES (?, ?, ?, ?, 1)
                """,
                (nombre_usuario.strip().lower(), hashed, nombre_completo.strip(), rol),
            )
            conn.commit()
            new_id = cursor.lastrowid
            return AuthService.obtener_por_id(new_id)
        finally:
            conn.close()
