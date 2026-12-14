"""
Configuración de fixtures para pytest en Minimarket Patty.
Aísla cada sesión de pruebas en una base de datos temporal.
"""

import os
import sys
import tempfile
import shutil
import pytest

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)


@pytest.fixture(scope="session", autouse=True)
def temp_app_env():
    """Crea un directorio temporal para datos, config y DB de pruebas."""
    tmp_dir = tempfile.mkdtemp(prefix="minimarket_test_")
    db_path = os.path.join(tmp_dir, "minimarket_test.db")
    os.environ["MINIMARKET_DATA_DIR"] = tmp_dir
    os.environ["MINIMARKET_DB_PATH"] = db_path

    from database.init_db import inicializar_bd
    inicializar_bd(db_path=db_path, cargar_seed=True)

    yield {"data_dir": tmp_dir, "db_path": db_path}

    shutil.rmtree(tmp_dir, ignore_errors=True)
