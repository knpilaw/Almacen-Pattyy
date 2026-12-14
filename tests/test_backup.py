"""
Pruebas del servicio de respaldos (local, rotación, restauración y manejo de errores Drive).
"""

import os
import sqlite3
import zipfile
from backend.config import load_config, save_config, get_db_path
from backend.services.backup_service import BackupService, seleccionar_archivos_a_eliminar


def test_crear_respaldo_local_e_integridad(tmp_path):
    cfg = load_config()
    carpeta_orig = cfg["backup_local_dir"]
    gdrive_orig = cfg["gdrive_enabled"]
    try:
        bkp_dir = tmp_path / "respaldos_local"
        cfg["backup_local_dir"] = str(bkp_dir)
        cfg["gdrive_enabled"] = False
        save_config(cfg)

        res = BackupService.crear_respaldo(motivo="test_manual", subir_a_drive=False)
        assert res["ok"] is True
        assert os.path.isfile(res["ruta"])
        assert res["archivo"].endswith("_test_manual.zip")

        # Verificar que el zip contiene minimarket.db y pasa integrity_check
        with zipfile.ZipFile(res["ruta"], "r") as zf:
            assert "minimarket.db" in zf.namelist()
            extracted = zf.extract("minimarket.db", path=str(tmp_path / "check"))

        conn = sqlite3.connect(extracted)
        try:
            chk = conn.execute("PRAGMA integrity_check;").fetchone()
            assert chk and chk[0].lower() == "ok"
        finally:
            conn.close()
    finally:
        cfg = load_config()
        cfg["backup_local_dir"] = carpeta_orig
        cfg["gdrive_enabled"] = gdrive_orig
        save_config(cfg)


def test_rotacion_respaldos_diarios_y_semanales():
    nombres = [
        # 5 recientes (se conservan los 3 primeros con keep_daily=3)
        "minimarket_20261210_100000_diario.zip",
        "minimarket_20261209_100000_diario.zip",
        "minimarket_20261208_100000_diario.zip",
        # Dos de la semana anterior (solo debe quedar el más reciente de esa semana)
        "minimarket_20261204_100000_diario.zip",
        "minimarket_20261202_100000_diario.zip",
        # Semana más antigua (2da semana semanal)
        "minimarket_20261125_100000_diario.zip",
        # 3ra semana antigua (excede keep_weekly=2, debe eliminarse)
        "minimarket_20261115_100000_diario.zip",
    ]
    a_eliminar = seleccionar_archivos_a_eliminar(nombres, keep_daily=3, keep_weekly=2)
    assert "minimarket_20261202_100000_diario.zip" in a_eliminar
    assert "minimarket_20261115_100000_diario.zip" in a_eliminar
    assert "minimarket_20261210_100000_diario.zip" not in a_eliminar
    assert "minimarket_20261204_100000_diario.zip" not in a_eliminar
    assert "minimarket_20261125_100000_diario.zip" not in a_eliminar


def test_drive_habilitado_sin_credentials_no_falla_y_reporta_error_claro(tmp_path):
    cfg = load_config()
    carpeta_orig = cfg["backup_local_dir"]
    gdrive_orig = cfg["gdrive_enabled"]
    try:
        cfg["backup_local_dir"] = str(tmp_path / "respaldos_drive_err")
        cfg["gdrive_enabled"] = True
        save_config(cfg)

        res = BackupService.crear_respaldo(motivo="test_drive", subir_a_drive=True)
        assert res["ok"] is True
        assert res["drive_subido"] is False
        assert res["drive_error"] is not None
        assert "credentials.json" in res["drive_error"]

        estado = BackupService.estado_drive()
        assert estado["credentials_existe"] is False
        assert estado["pendientes_count"] >= 1
    finally:
        cfg = load_config()
        cfg["backup_local_dir"] = carpeta_orig
        cfg["gdrive_enabled"] = gdrive_orig
        cfg["gdrive_pending_uploads"] = []
        save_config(cfg)


def test_restaurar_respaldo_crea_copia_previa(tmp_path):
    cfg = load_config()
    carpeta_orig = cfg["backup_local_dir"]
    gdrive_orig = cfg["gdrive_enabled"]
    try:
        bkp_dir = tmp_path / "respaldos_restore"
        cfg["backup_local_dir"] = str(bkp_dir)
        cfg["gdrive_enabled"] = False
        save_config(cfg)

        bkp = BackupService.crear_respaldo(motivo="base", subir_a_drive=False)
        rest = BackupService.restaurar_respaldo(bkp["archivo"])
        assert rest["ok"] is True
        assert rest["respaldo_previo"] is not None
        assert os.path.isfile(os.path.join(str(bkp_dir), rest["respaldo_previo"]))
        assert os.path.isfile(get_db_path())
    finally:
        cfg = load_config()
        cfg["backup_local_dir"] = carpeta_orig
        cfg["gdrive_enabled"] = gdrive_orig
        save_config(cfg)
