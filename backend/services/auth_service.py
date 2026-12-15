"""
Servicio de Autenticación y Gestión de Usuarios.
Usa PBKDF2-HMAC-SHA256 con salt aleatorio (200.000 iteraciones) y migración
transparente desde hashes SHA-256 heredados al iniciar sesión correctamente.
"""

import hashlib
import hmac
import re
import secrets
import sqlite3
from typing import List, Optional, Tuple
from ..database import get_db_connection
from ..models.usuario import Usuario

PBKDF2_ITERATIONS = 200_000
USERNAME_RE = re.compile(r"^[a-z0-9._-]{3,30}$")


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
    def listar_usuarios(incluir_inactivos: bool = True) -> List[Usuario]:
        conn = get_db_connection()
        try:
            cursor = conn.cursor()
            if incluir_inactivos:
                cursor.execute("SELECT * FROM usuarios ORDER BY id ASC")
            else:
                cursor.execute("SELECT * FROM usuarios WHERE activo = 1 ORDER BY id ASC")
            return [Usuario.from_row(r) for r in cursor.fetchall()]
        finally:
            conn.close()

    @staticmethod
    def _contar_admins_activos(cursor) -> int:
        return int(
            cursor.execute(
                "SELECT COUNT(*) FROM usuarios WHERE rol = 'ADMINISTRADOR' AND activo = 1"
            ).fetchone()[0]
        )

    @staticmethod
    def crear_usuario(nombre_usuario: str, password: str, nombre_completo: str, rol: str) -> Usuario:
        usuario_limpio = (nombre_usuario or "").strip().lower()
        if not USERNAME_RE.match(usuario_limpio):
            raise ValueError(
                "El nombre de usuario debe tener entre 3 y 30 caracteres (letras minúsculas, números, '.', '_' o '-')."
            )
        if not password or len(password.strip()) < 6:
            raise ValueError("La contraseña debe tener al menos 6 caracteres.")
        nombre_limpio = (nombre_completo or "").strip()
        if not nombre_limpio:
            raise ValueError("El nombre completo es obligatorio.")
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
                (usuario_limpio, hashed, nombre_limpio, rol),
            )
            conn.commit()
            new_id = cursor.lastrowid
            return AuthService.obtener_por_id(new_id)
        except sqlite3.IntegrityError as exc:
            raise ValueError("El nombre de usuario ya existe.") from exc
        finally:
            conn.close()

    @staticmethod
    def actualizar_usuario(
        usuario_id: int,
        nombre_completo: Optional[str] = None,
        rol: Optional[str] = None,
    ) -> Usuario:
        conn = get_db_connection()
        try:
            cursor = conn.cursor()
            row = cursor.execute("SELECT * FROM usuarios WHERE id = ?", (usuario_id,)).fetchone()
            if not row:
                raise ValueError("Usuario no encontrado.")

            nuevo_nombre = row["nombre_completo"]
            if nombre_completo is not None:
                nuevo_nombre = nombre_completo.strip()
                if not nuevo_nombre:
                    raise ValueError("El nombre completo no puede estar vacío.")

            nuevo_rol = row["rol"]
            if rol is not None:
                if rol not in ("ADMINISTRADOR", "CAJERO"):
                    raise ValueError("Rol inválido. Debe ser 'ADMINISTRADOR' o 'CAJERO'.")
                if row["rol"] == "ADMINISTRADOR" and rol != "ADMINISTRADOR" and row["activo"] == 1:
                    if AuthService._contar_admins_activos(cursor) <= 1:
                        raise ValueError("Debe existir al menos un administrador activo en el sistema.")
                nuevo_rol = rol

            cursor.execute(
                "UPDATE usuarios SET nombre_completo = ?, rol = ? WHERE id = ?",
                (nuevo_nombre, nuevo_rol, usuario_id),
            )
            conn.commit()
            return AuthService.obtener_por_id(usuario_id)
        finally:
            conn.close()

    @staticmethod
    def cambiar_password(usuario_id: int, nueva_password: str) -> bool:
        if not nueva_password or len(nueva_password.strip()) < 6:
            raise ValueError("La contraseña debe tener al menos 6 caracteres.")
        conn = get_db_connection()
        try:
            cursor = conn.cursor()
            row = cursor.execute("SELECT id FROM usuarios WHERE id = ?", (usuario_id,)).fetchone()
            if not row:
                raise ValueError("Usuario no encontrado.")
            nuevo_hash = hash_password(nueva_password)
            cursor.execute(
                "UPDATE usuarios SET password_hash = ? WHERE id = ?",
                (nuevo_hash, usuario_id),
            )
            conn.commit()
            return True
        finally:
            conn.close()

    @staticmethod
    def desactivar_usuario(usuario_id: int, solicitante_id: int) -> Usuario:
        if int(usuario_id) == int(solicitante_id):
            raise ValueError("No puedes desactivar tu propio usuario.")
        conn = get_db_connection()
        try:
            cursor = conn.cursor()
            row = cursor.execute("SELECT * FROM usuarios WHERE id = ?", (usuario_id,)).fetchone()
            if not row:
                raise ValueError("Usuario no encontrado.")
            if row["rol"] == "ADMINISTRADOR" and row["activo"] == 1:
                if AuthService._contar_admins_activos(cursor) <= 1:
                    raise ValueError("No se puede desactivar el último administrador activo.")
            cursor.execute("UPDATE usuarios SET activo = 0 WHERE id = ?", (usuario_id,))
            conn.commit()
            return AuthService.obtener_por_id(usuario_id)
        finally:
            conn.close()

    @staticmethod
    def reactivar_usuario(usuario_id: int) -> Usuario:
        conn = get_db_connection()
        try:
            cursor = conn.cursor()
            row = cursor.execute("SELECT id FROM usuarios WHERE id = ?", (usuario_id,)).fetchone()
            if not row:
                raise ValueError("Usuario no encontrado.")
            cursor.execute("UPDATE usuarios SET activo = 1 WHERE id = ?", (usuario_id,))
            conn.commit()
            return AuthService.obtener_por_id(usuario_id)
        finally:
            conn.close()
