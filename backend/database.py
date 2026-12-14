"""
Gestión de conexión a la base de datos para Minimarket Patty.
Optimizada para SQLite en PCs de recursos moderados (WAL + caché controlada).
"""

import sqlite3
from typing import Any, Dict, List, Optional
from .config import get_db_path

# Se mantiene DB_PATH por compatibilidad con imports existentes;
# si se necesita sobreescribir dinámicamente (ej. tests), usar MINIMARKET_DB_PATH.
DB_PATH = get_db_path()


def get_db_connection(db_path: Optional[str] = None) -> sqlite3.Connection:
    """Retorna una conexión a SQLite con PRAGMAs optimizados y row_factory dict."""
    target = db_path or get_db_path()
    conn = sqlite3.connect(target, timeout=15.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.execute("PRAGMA synchronous = NORMAL;")
    conn.execute("PRAGMA cache_size = -8000;")
    conn.execute("PRAGMA temp_store = MEMORY;")
    return conn


def dict_from_row(row: Optional[sqlite3.Row]) -> Optional[Dict[str, Any]]:
    """Convierte un objeto sqlite3.Row a un diccionario estándar de Python."""
    if row is None:
        return None
    return dict(row)


def dict_list_from_rows(rows: List[sqlite3.Row]) -> List[Dict[str, Any]]:
    """Convierte una lista de sqlite3.Row a una lista de diccionarios."""
    return [dict(r) for r in rows]
