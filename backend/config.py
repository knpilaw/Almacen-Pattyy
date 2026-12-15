"""
Configuración centralizada y rutas de datos para Minimarket Patty.
Soporta ejecución normal (desarrollo) y empaquetada (PyInstaller).
"""

import json
import os
import secrets
import sys
from typing import Any, Dict

APP_NAME = "MinimarketPatty"
IS_FROZEN = getattr(sys, "frozen", False)

if IS_FROZEN and hasattr(sys, "_MEIPASS"):
    RESOURCE_DIR = sys._MEIPASS
else:
    RESOURCE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

FRONTEND_DIR = os.path.join(RESOURCE_DIR, "frontend")
SCHEMA_PATH = os.path.join(RESOURCE_DIR, "database", "schema.sql")
SEED_PATH = os.path.join(RESOURCE_DIR, "database", "seed_data.sql")


def get_data_dir() -> str:
    """Retorna (y crea si no existe) la carpeta persistente de datos del usuario."""
    override = os.environ.get("MINIMARKET_DATA_DIR")
    if override:
        data_dir = os.path.abspath(override)
    else:
        appdata = os.environ.get("APPDATA") or os.path.expanduser("~")
        data_dir = os.path.join(appdata, APP_NAME)
    os.makedirs(data_dir, exist_ok=True)
    return data_dir


def get_db_path() -> str:
    """Retorna la ruta del archivo SQLite activo."""
    override = os.environ.get("MINIMARKET_DB_PATH")
    if override:
        db_path = os.path.abspath(override)
        parent = os.path.dirname(db_path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        return db_path
    return os.path.join(get_data_dir(), "minimarket.db")


def get_config_path() -> str:
    return os.path.join(get_data_dir(), "config.json")


def get_credentials_path() -> str:
    return os.path.join(get_data_dir(), "credentials.json")


def get_token_path() -> str:
    return os.path.join(get_data_dir(), "token.json")


def _default_config() -> Dict[str, Any]:
    return {
        "nombre_local": "Minimarket PATTY",
        "backup_local_dir": os.path.join(get_data_dir(), "respaldos"),
        "backup_keep_daily": 14,
        "backup_keep_weekly": 8,
        "gdrive_enabled": False,
        "gdrive_folder_id": None,
        "gdrive_pending_uploads": [],
        "ultimo_respaldo_diario": None,
        "ticket_ancho_mm": 80,
        "ticket_auto_imprimir": False,
        "secret_key": None,
    }


def load_config() -> Dict[str, Any]:
    """Carga config.json, aplica valores por defecto y asegura SECRET_KEY."""
    cfg_path = get_config_path()
    defaults = _default_config()
    data: Dict[str, Any] = {}
    dirty = False

    if os.path.exists(cfg_path):
        try:
            with open(cfg_path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
                if isinstance(loaded, dict):
                    data = loaded
        except (OSError, json.JSONDecodeError):
            dirty = True
    else:
        dirty = True

    merged = {**defaults, **data}
    if "LA YEMA" in str(merged.get("nombre_local") or "").upper():
        merged["nombre_local"] = "Minimarket PATTY"
        dirty = True
    if not merged.get("secret_key"):
        merged["secret_key"] = secrets.token_hex(32)
        dirty = True

    if dirty:
        save_config(merged)

    return merged


def save_config(cfg: Dict[str, Any]) -> Dict[str, Any]:
    """Guarda config.json de forma atómica."""
    cfg_path = get_config_path()
    os.makedirs(os.path.dirname(cfg_path), exist_ok=True)
    tmp_path = cfg_path + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)
    os.replace(tmp_path, cfg_path)
    return cfg


def get_secret_key() -> str:
    """Obtiene la clave secreta para sesiones Flask."""
    env_key = os.environ.get("SECRET_KEY")
    if env_key:
        return env_key
    return str(load_config()["secret_key"])


# Constante de conveniencia (evaluada al importar)
DB_PATH = get_db_path()
