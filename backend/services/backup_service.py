"""
Servicio de respaldos locales (con rotación) y en Google Drive para Minimarket Patty.
Usa sqlite3.Connection.backup() para copias consistentes en caliente y validación
con PRAGMA integrity_check antes de comprimir o restaurar.
"""

import os
import re
import shutil
import sqlite3
import tempfile
import threading
import time
import zipfile
from datetime import date, datetime
from typing import Any, Dict, List, Optional, Tuple

from ..config import (
    get_credentials_path,
    get_db_path,
    get_token_path,
    load_config,
    save_config,
)

DRIVE_SCOPES = ["https://www.googleapis.com/auth/drive.file"]
DRIVE_FOLDER_NAME = "MinimarketPatty_Respaldos"
EXPECTED_TABLES = {
    "usuarios",
    "categorias",
    "productos",
    "cierres_caja",
    "ventas",
    "detalle_ventas",
    "movimientos_inventario",
}
BACKUP_FILENAME_RE = re.compile(
    r"^minimarket_(\d{8})_(\d{6})_([a-zA-Z0-9_-]+)\.zip$"
)

_backup_lock = threading.Lock()
_scheduler_started = False


def _sanitizar_motivo(motivo: str) -> str:
    limpio = re.sub(r"[^a-zA-Z0-9_-]+", "_", (motivo or "manual").strip().lower())
    return limpio.strip("_")[:30] or "manual"


def _verificar_integridad_sqlite(db_file: str, validar_tablas: bool = False) -> None:
    conn = sqlite3.connect(db_file)
    try:
        cur = conn.cursor()
        res = cur.execute("PRAGMA integrity_check;").fetchone()
        if not res or str(res[0]).lower() != "ok":
            raise RuntimeError(f"Falló integrity_check en la copia: {res}")

        if validar_tablas:
            rows = cur.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
            tablas = {r[0] for r in rows}
            faltantes = EXPECTED_TABLES - tablas
            if faltantes:
                raise ValueError(
                    f"El respaldo no contiene todas las tablas esperadas. Faltan: {', '.join(sorted(faltantes))}"
                )
    finally:
        conn.close()


def _parse_fecha_nombre(filename: str) -> Optional[datetime]:
    match = BACKUP_FILENAME_RE.match(filename)
    if not match:
        return None
    try:
        return datetime.strptime(f"{match.group(1)}_{match.group(2)}", "%Y%m%d_%H%M%S")
    except ValueError:
        return None


def seleccionar_archivos_a_eliminar(
    nombres: List[str],
    keep_daily: int = 14,
    keep_weekly: int = 8,
) -> List[str]:
    """
    Calcula qué archivos de respaldo deben eliminarse según política:
    - Conservar los últimos `keep_daily` respaldos más recientes.
    - De los restantes, conservar 1 respaldo (el más reciente) por semana ISO
      hasta completar `keep_weekly` semanas.
    """
    keep_daily = max(1, int(keep_daily))
    keep_weekly = max(0, int(keep_weekly))

    validos: List[Tuple[datetime, str]] = []
    for nombre in nombres:
        dt = _parse_fecha_nombre(nombre)
        if dt is not None:
            validos.append((dt, nombre))

    # Ordenar del más reciente al más antiguo
    validos.sort(key=lambda item: (item[0], item[1]), reverse=True)

    conservar = set()
    for _, nombre in validos[:keep_daily]:
        conservar.add(nombre)

    semanas_vistas = set()
    for dt, nombre in validos[keep_daily:]:
        iso = dt.isocalendar()
        clave_semana = (iso[0], iso[1])
        if clave_semana not in semanas_vistas and len(semanas_vistas) < keep_weekly:
            semanas_vistas.add(clave_semana)
            conservar.add(nombre)

    return [nombre for _, nombre in validos if nombre not in conservar]


class BackupService:
    @staticmethod
    def validar_carpeta_escribible(carpeta: str) -> str:
        """Crea la carpeta si no existe y verifica permisos de escritura."""
        if not carpeta or not str(carpeta).strip():
            raise ValueError("La ruta de carpeta de respaldo no puede estar vacía.")
        ruta = os.path.abspath(str(carpeta).strip())
        os.makedirs(ruta, exist_ok=True)
        prueba = os.path.join(ruta, ".write_test_minimarket.tmp")
        try:
            with open(prueba, "w", encoding="utf-8") as f:
                f.write("ok")
        finally:
            if os.path.exists(prueba):
                os.remove(prueba)
        return ruta

    @staticmethod
    def crear_respaldo(
        motivo: str = "manual",
        subir_a_drive: bool = True,
    ) -> Dict[str, Any]:
        """Crea un respaldo ZIP validado de la BD actual, aplica rotación y opcionalmente sube a Drive."""
        with _backup_lock:
            cfg = load_config()
            db_path = get_db_path()
            if not os.path.exists(db_path):
                raise FileNotFoundError(f"No existe la base de datos en {db_path}")

            carpeta = BackupService.validar_carpeta_escribible(cfg["backup_local_dir"])
            ahora = datetime.now()
            motivo_clean = _sanitizar_motivo(motivo)
            zip_name = f"minimarket_{ahora.strftime('%Y%m%d_%H%M%S')}_{motivo_clean}.zip"
            zip_path = os.path.join(carpeta, zip_name)

            # Evitar colisión si se crean dos respaldos en el mismo segundo
            sufijo = 1
            while os.path.exists(zip_path):
                zip_name = f"minimarket_{ahora.strftime('%Y%m%d_%H%M%S')}_{motivo_clean}_{sufijo}.zip"
                zip_path = os.path.join(carpeta, zip_name)
                sufijo += 1

            with tempfile.TemporaryDirectory(prefix="minimarket_bkp_") as tmp_dir:
                tmp_db = os.path.join(tmp_dir, "minimarket.db")
                src = sqlite3.connect(db_path, timeout=15.0)
                dst = sqlite3.connect(tmp_db)
                try:
                    src.backup(dst)
                finally:
                    dst.close()
                    src.close()

                _verificar_integridad_sqlite(tmp_db, validar_tablas=False)

                tmp_zip = zip_path + ".tmp"
                with zipfile.ZipFile(tmp_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                    zf.write(tmp_db, arcname="minimarket.db")
                os.replace(tmp_zip, zip_path)

            eliminados = BackupService.aplicar_rotacion_local(
                carpeta,
                keep_daily=cfg.get("backup_keep_daily", 14),
                keep_weekly=cfg.get("backup_keep_weekly", 8),
            )

            cfg = load_config()
            cfg["ultimo_respaldo_diario"] = date.today().isoformat()
            save_config(cfg)

            tamano = os.path.getsize(zip_path)
            drive_subido = False
            drive_error = None

            if subir_a_drive and cfg.get("gdrive_enabled"):
                ok_drive, err_drive = BackupService.subir_a_drive_seguro(zip_path)
                drive_subido = ok_drive
                drive_error = err_drive
                if ok_drive:
                    BackupService.reintentar_pendientes_drive()

            return {
                "ok": True,
                "archivo": zip_name,
                "ruta": zip_path,
                "tamano_bytes": tamano,
                "fecha": ahora.strftime("%Y-%m-%d %H:%M:%S"),
                "motivo": motivo_clean,
                "eliminados_rotacion": eliminados,
                "drive_subido": drive_subido,
                "drive_error": drive_error,
            }

    @staticmethod
    def crear_respaldo_en_background(motivo: str = "auto") -> None:
        """Lanza un respaldo en hilo daemon sin bloquear la UI ni lanzar excepciones."""
        def _worker():
            try:
                BackupService.crear_respaldo(motivo=motivo, subir_a_drive=True)
            except Exception as exc:
                print(f"[!] Error en respaldo en segundo plano ({motivo}): {exc}")

        threading.Thread(target=_worker, daemon=True).start()

    @staticmethod
    def aplicar_rotacion_local(
        carpeta: str,
        keep_daily: int = 14,
        keep_weekly: int = 8,
    ) -> List[str]:
        """Aplica política de retención local y retorna lista de nombres eliminados."""
        if not os.path.isdir(carpeta):
            return []
        archivos = [
            f for f in os.listdir(carpeta)
            if f.endswith(".zip") and os.path.isfile(os.path.join(carpeta, f))
        ]
        a_eliminar = seleccionar_archivos_a_eliminar(
            archivos, keep_daily=keep_daily, keep_weekly=keep_weekly
        )
        eliminados = []
        for nombre in a_eliminar:
            ruta = os.path.join(carpeta, nombre)
            try:
                os.remove(ruta)
                eliminados.append(nombre)
            except OSError:
                pass
        return eliminados

    @staticmethod
    def listar_respaldos_locales() -> List[Dict[str, Any]]:
        cfg = load_config()
        carpeta = cfg.get("backup_local_dir")
        if not carpeta or not os.path.isdir(carpeta):
            return []

        lista = []
        for nombre in os.listdir(carpeta):
            if not nombre.endswith(".zip"):
                continue
            ruta = os.path.join(carpeta, nombre)
            if not os.path.isfile(ruta):
                continue
            st = os.stat(ruta)
            dt = _parse_fecha_nombre(nombre) or datetime.fromtimestamp(st.st_mtime)
            match = BACKUP_FILENAME_RE.match(nombre)
            motivo = match.group(3) if match else "manual"
            lista.append({
                "archivo": nombre,
                "ruta": ruta,
                "tamano_bytes": st.st_size,
                "fecha": dt.strftime("%Y-%m-%d %H:%M:%S"),
                "motivo": motivo,
            })

        lista.sort(key=lambda x: x["fecha"], reverse=True)
        return lista

    @staticmethod
    def restaurar_respaldo(nombre_o_ruta: str) -> Dict[str, Any]:
        """Valida e importa un archivo ZIP de respaldo, creando primero una copia de seguridad."""
        with _backup_lock:
            cfg = load_config()
            carpeta = cfg.get("backup_local_dir", "")

            if os.path.isabs(nombre_o_ruta):
                zip_path = os.path.abspath(nombre_o_ruta)
            else:
                # Evitar path traversal tomando solo el basename
                zip_path = os.path.join(carpeta, os.path.basename(nombre_o_ruta))

            if not os.path.isfile(zip_path):
                raise FileNotFoundError(f"No se encontró el archivo de respaldo: {nombre_o_ruta}")

            with tempfile.TemporaryDirectory(prefix="minimarket_restore_") as tmp_dir:
                with zipfile.ZipFile(zip_path, "r") as zf:
                    if "minimarket.db" not in zf.namelist():
                        raise ValueError("El archivo ZIP no contiene 'minimarket.db'.")
                    zf.extract("minimarket.db", tmp_dir)

                extracted_db = os.path.join(tmp_dir, "minimarket.db")
                _verificar_integridad_sqlite(extracted_db, validar_tablas=True)

                # Respaldo previo de seguridad (liberando lock internamente: lo hacemos directo)
                db_path = get_db_path()
                respaldo_previo = None
                if os.path.exists(db_path):
                    carpeta_ok = BackupService.validar_carpeta_escribible(carpeta)
                    ahora = datetime.now().strftime("%Y%m%d_%H%M%S")
                    prev_name = f"minimarket_{ahora}_pre_restauracion.zip"
                    prev_path = os.path.join(carpeta_ok, prev_name)
                    prev_tmp = os.path.join(tmp_dir, "prev.db")
                    src = sqlite3.connect(db_path, timeout=15.0)
                    dst = sqlite3.connect(prev_tmp)
                    try:
                        src.backup(dst)
                    finally:
                        dst.close()
                        src.close()
                    with zipfile.ZipFile(prev_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                        zf.write(prev_tmp, arcname="minimarket.db")
                    respaldo_previo = prev_name

                    # Checkpoint WAL antes de reemplazar
                    try:
                        conn = sqlite3.connect(db_path, timeout=15.0)
                        conn.execute("PRAGMA wal_checkpoint(TRUNCATE);")
                        conn.close()
                    except sqlite3.Error:
                        pass

                for sufijo in ("-wal", "-shm"):
                    aux = db_path + sufijo
                    if os.path.exists(aux):
                        try:
                            os.remove(aux)
                        except OSError:
                            pass

                shutil.copy2(extracted_db, db_path)

            return {
                "ok": True,
                "archivo_restaurado": os.path.basename(zip_path),
                "respaldo_previo": respaldo_previo,
                "mensaje": "Base de datos restaurada con éxito. Se recomienda reiniciar la aplicación.",
            }

    # =========================================================================
    # Integración Google Drive (OAuth Desktop App)
    # =========================================================================
    @staticmethod
    def estado_drive() -> Dict[str, Any]:
        cfg = load_config()
        cred_path = get_credentials_path()
        token_path = get_token_path()
        cred_existe = os.path.isfile(cred_path)
        token_existe = os.path.isfile(token_path)
        pendientes = [p for p in cfg.get("gdrive_pending_uploads", []) if os.path.isfile(p)]

        if not cred_existe:
            mensaje = (
                f"Falta credentials.json en {cred_path}. "
                "Revise docs/RESPALDOS.md para obtenerlo desde Google Cloud."
            )
        elif not token_existe:
            mensaje = "credentials.json detectado. Haga clic en 'Conectar Google Drive' para autorizar."
        elif not cfg.get("gdrive_enabled"):
            mensaje = "Cuenta autorizada, pero el respaldo automático en Drive está desactivado."
        else:
            mensaje = "Conectado y activo."

        return {
            "enabled": bool(cfg.get("gdrive_enabled")),
            "credentials_existe": cred_existe,
            "credentials_path": cred_path,
            "conectado": token_existe,
            "folder_id": cfg.get("gdrive_folder_id"),
            "pendientes": [os.path.basename(p) for p in pendientes],
            "pendientes_count": len(pendientes),
            "mensaje": mensaje,
        }

    @staticmethod
    def conectar_drive() -> Dict[str, Any]:
        cred_path = get_credentials_path()
        if not os.path.isfile(cred_path):
            raise FileNotFoundError(
                f"No se encontró credentials.json en {cred_path}. "
                "Copie ahí el archivo descargado desde Google Cloud Console (ver docs/RESPALDOS.md)."
            )

        from google_auth_oauthlib.flow import InstalledAppFlow

        flow = InstalledAppFlow.from_client_secrets_file(cred_path, DRIVE_SCOPES)
        creds = flow.run_local_server(port=0, open_browser=True)

        token_path = get_token_path()
        with open(token_path, "w", encoding="utf-8") as token_file:
            token_file.write(creds.to_json())

        cfg = load_config()
        cfg["gdrive_enabled"] = True
        save_config(cfg)

        # Intentar crear/verificar carpeta y subir pendientes si existen
        BackupService.reintentar_pendientes_drive()
        return BackupService.estado_drive()

    @staticmethod
    def desconectar_drive() -> Dict[str, Any]:
        token_path = get_token_path()
        if os.path.isfile(token_path):
            os.remove(token_path)
        cfg = load_config()
        cfg["gdrive_enabled"] = False
        cfg["gdrive_folder_id"] = None
        save_config(cfg)
        return BackupService.estado_drive()

    @staticmethod
    def _obtener_servicio_drive():
        cred_path = get_credentials_path()
        token_path = get_token_path()

        if not os.path.isfile(cred_path):
            raise FileNotFoundError(
                f"No se encontró credentials.json en {cred_path}."
            )
        if not os.path.isfile(token_path):
            raise RuntimeError(
                "Google Drive no está autorizado todavía. Conéctelo desde la sección Respaldos."
            )

        from google.oauth2.credentials import Credentials
        from google.auth.transport.requests import Request
        from googleapiclient.discovery import build

        creds = Credentials.from_authorized_user_file(token_path, DRIVE_SCOPES)
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
            with open(token_path, "w", encoding="utf-8") as f:
                f.write(creds.to_json())

        if not creds or not creds.valid:
            raise RuntimeError("La sesión de Google Drive expiró. Vuelva a conectar la cuenta.")

        return build("drive", "v3", credentials=creds, cache_discovery=False)

    @staticmethod
    def _asegurar_carpeta_drive(service, cfg: Dict[str, Any]) -> str:
        folder_id = cfg.get("gdrive_folder_id")
        if folder_id:
            try:
                meta = service.files().get(fileId=folder_id, fields="id, trashed").execute()
                if meta and not meta.get("trashed"):
                    return folder_id
            except Exception:
                folder_id = None

        query = (
            f"name = '{DRIVE_FOLDER_NAME}' and "
            "mimeType = 'application/vnd.google-apps.folder' and trashed = false"
        )
        res = service.files().list(q=query, spaces="drive", fields="files(id, name)").execute()
        files = res.get("files", [])
        if files:
            folder_id = files[0]["id"]
        else:
            metadata = {
                "name": DRIVE_FOLDER_NAME,
                "mimeType": "application/vnd.google-apps.folder",
            }
            created = service.files().create(body=metadata, fields="id").execute()
            folder_id = created["id"]

        cfg["gdrive_folder_id"] = folder_id
        save_config(cfg)
        return folder_id

    @staticmethod
    def _aplicar_rotacion_drive(service, folder_id: str, keep_daily: int, keep_weekly: int) -> None:
        query = f"'{folder_id}' in parents and trashed = false"
        res = service.files().list(
            q=query,
            spaces="drive",
            fields="files(id, name)",
            pageSize=200,
        ).execute()
        files = res.get("files", [])
        por_nombre = {f["name"]: f["id"] for f in files}
        a_eliminar = seleccionar_archivos_a_eliminar(
            list(por_nombre.keys()),
            keep_daily=keep_daily,
            keep_weekly=keep_weekly,
        )
        for nombre in a_eliminar:
            try:
                service.files().delete(fileId=por_nombre[nombre]).execute()
            except Exception:
                pass

    @staticmethod
    def _registrar_pendiente_drive(zip_path: str) -> None:
        cfg = load_config()
        pendientes = list(cfg.get("gdrive_pending_uploads", []))
        if zip_path not in pendientes:
            pendientes.append(zip_path)
            cfg["gdrive_pending_uploads"] = pendientes[-30:]
            save_config(cfg)

    @staticmethod
    def subir_a_drive_seguro(zip_path: str) -> Tuple[bool, Optional[str]]:
        """
        Sube un zip a Google Drive sin lanzar excepciones.
        Si falla (sin internet, falta credentials.json, etc.), encola en pendientes y retorna (False, error).
        """
        try:
            service = BackupService._obtener_servicio_drive()
            cfg = load_config()
            folder_id = BackupService._asegurar_carpeta_drive(service, cfg)

            from googleapiclient.http import MediaFileUpload

            media = MediaFileUpload(zip_path, mimetype="application/zip", resumable=True)
            metadata = {"name": os.path.basename(zip_path), "parents": [folder_id]}
            service.files().create(body=metadata, media_body=media, fields="id").execute()

            BackupService._aplicar_rotacion_drive(
                service,
                folder_id,
                keep_daily=cfg.get("backup_keep_daily", 14),
                keep_weekly=cfg.get("backup_keep_weekly", 8),
            )
            return True, None
        except Exception as exc:
            BackupService._registrar_pendiente_drive(zip_path)
            return False, str(exc)

    @staticmethod
    def reintentar_pendientes_drive() -> int:
        """Reintenta subir archivos pendientes a Drive. Retorna cuántos se subieron."""
        cfg = load_config()
        if not cfg.get("gdrive_enabled"):
            return 0
        pendientes = list(cfg.get("gdrive_pending_uploads", []))
        if not pendientes:
            return 0

        restantes = []
        subidos = 0
        for ruta in pendientes:
            if not os.path.isfile(ruta):
                continue
            ok, _ = BackupService.subir_a_drive_seguro(ruta)
            if ok:
                subidos += 1
            else:
                restantes.append(ruta)

        cfg = load_config()
        cfg["gdrive_pending_uploads"] = restantes
        save_config(cfg)
        return subidos

    # =========================================================================
    # Disparadores automáticos (planificador diario y cierre de app)
    # =========================================================================
    @staticmethod
    def iniciar_planificador_diario() -> None:
        """Inicia hilo en segundo plano que verifica respaldo diario al arrancar y cada hora."""
        global _scheduler_started
        if _scheduler_started:
            return
        _scheduler_started = True

        def _loop():
            while True:
                try:
                    cfg = load_config()
                    hoy = date.today().isoformat()
                    if cfg.get("ultimo_respaldo_diario") != hoy:
                        BackupService.crear_respaldo(motivo="diario", subir_a_drive=True)
                    elif cfg.get("gdrive_enabled") and cfg.get("gdrive_pending_uploads"):
                        BackupService.reintentar_pendientes_drive()
                except Exception as exc:
                    print(f"[!] Aviso en planificador diario de respaldos: {exc}")
                time.sleep(3600)

        threading.Thread(target=_loop, daemon=True).start()

    @staticmethod
    def respaldo_al_cerrar_app() -> None:
        """Ejecuta respaldo al cerrar la app si no hubo respaldo diario hoy."""
        try:
            cfg = load_config()
            hoy = date.today().isoformat()
            if cfg.get("ultimo_respaldo_diario") != hoy:
                BackupService.crear_respaldo(motivo="cierre_app", subir_a_drive=True)
        except Exception as exc:
            print(f"[!] Aviso en respaldo al cerrar app: {exc}")
