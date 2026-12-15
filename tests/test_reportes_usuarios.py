"""
Pruebas integrales de Reportes por período, PDF, Gestión de Usuarios y Reset de Ventas.
"""

import json
import os
import pytest

from backend.app import create_app
from backend.config import load_config, save_config
from backend.database import get_db_connection
from backend.services.auth_service import AuthService
from backend.services.pdf_service import generar_informe_pdf
from backend.services.producto_service import ProductoService
from backend.services.reporte_service import ReporteService
from backend.services.venta_service import VentaService


def _login(client, usuario, password):
    return client.post(
        "/api/auth/login",
        json={"nombre_usuario": usuario, "password": password},
    )


def test_reportes_periodo_y_financiero():
    # Asegurar al menos una venta reciente de un producto conocido
    admin = AuthService.autenticar("patricia", "admin123")
    assert admin is not None
    prod = ProductoService.buscar_por_codigo("780123456701")
    assert prod is not None
    VentaService.procesar_venta(
        usuario_id=admin.id,
        items=[{"producto_id": prod.id, "cantidad": 2}],
        metodo_pago="EFECTIVO",
        monto_pagado=5000,
    )

    rep_sem = ReporteService.reporte_productos_periodo("semanal")
    assert rep_sem["dias"] == 7
    encontrado = next((p for p in rep_sem["productos"] if p["id"] == prod.id), None)
    assert encontrado is not None
    assert encontrado["unidades_vendidas"] >= 2
    assert encontrado["recomendacion"] in ("INVERTIR MÁS", "MANTENER", "REDUCIR COMPRA", "SIN VENTAS")

    with pytest.raises(ValueError):
        ReporteService.reporte_productos_periodo("anual_invalido")

    fin = ReporteService.resumen_financiero_periodo("mensual")
    for clave in (
        "total_ventas",
        "n_boletas",
        "ticket_promedio",
        "costo_mercaderia_vendida",
        "utilidad_bruta",
        "margen_pct",
        "por_metodo_pago",
        "por_categoria",
        "inversion",
    ):
        assert clave in fin
    assert fin["utilidad_bruta"] == fin["total_ventas"] - fin["costo_mercaderia_vendida"]


def test_generar_pdf_y_permisos_api():
    pdf_bytes = generar_informe_pdf("semestral")
    assert isinstance(pdf_bytes, bytes)
    assert pdf_bytes.startswith(b"%PDF")
    assert len(pdf_bytes) > 1000

    app = create_app()
    app.config["TESTING"] = True
    client = app.test_client()

    # Cajero debe recibir 403
    assert _login(client, "cajero", "cajero123").status_code == 200
    assert client.get("/api/reportes/pdf?periodo=mensual").status_code == 403
    assert client.get("/api/reportes/productos?periodo=semanal").status_code == 403
    assert client.get("/api/usuarios").status_code == 403

    # Admin debe recibir 200 y application/pdf
    assert _login(client, "patricia", "admin123").status_code == 200
    resp = client.get("/api/reportes/pdf?periodo=mensual")
    assert resp.status_code == 200
    assert "application/pdf" in resp.content_type
    assert resp.data.startswith(b"%PDF")


def test_gestion_usuarios_api():
    app = create_app()
    app.config["TESTING"] = True
    client = app.test_client()

    resp_login = _login(client, "patricia", "admin123")
    assert resp_login.status_code == 200
    admin_id = json.loads(resp_login.data)["usuario"]["id"]

    # Crear usuario nuevo
    r_create = client.post(
        "/api/usuarios",
        json={
            "nombre_usuario": "cajera.nueva",
            "nombre_completo": "María Cajera",
            "rol": "CAJERO",
            "password": "clave_segura1",
        },
    )
    assert r_create.status_code == 201
    nuevo = json.loads(r_create.data)["usuario"]
    assert "password_hash" not in nuevo

    # Duplicado -> 400
    r_dup = client.post(
        "/api/usuarios",
        json={
            "nombre_usuario": "cajera.nueva",
            "nombre_completo": "Duplicado",
            "rol": "CAJERO",
            "password": "clave_segura1",
        },
    )
    assert r_dup.status_code == 400

    # No puede desactivarse a sí mismo -> 400
    assert client.delete(f"/api/usuarios/{admin_id}").status_code == 400

    # No puede quitarse el rol al único administrador activo -> 400
    assert client.put(f"/api/usuarios/{admin_id}", json={"rol": "CAJERO"}).status_code == 400

    # Cambiar contraseña y autenticar con la nueva
    assert (
        client.put(f"/api/usuarios/{nuevo['id']}/password", json={"password": "nueva_clave_99"}).status_code
        == 200
    )
    assert AuthService.autenticar("cajera.nueva", "clave_segura1") is None
    assert AuthService.autenticar("cajera.nueva", "nueva_clave_99") is not None

    # Desactivar y reactivar
    assert client.delete(f"/api/usuarios/{nuevo['id']}").status_code == 200
    assert AuthService.autenticar("cajera.nueva", "nueva_clave_99") is None
    assert client.post(f"/api/usuarios/{nuevo['id']}/reactivar").status_code == 200
    assert AuthService.autenticar("cajera.nueva", "nueva_clave_99") is not None


def test_reset_ventas_con_respaldo_previo_y_sin_tocar_stock(tmp_path):
    """Se ejecuta al final del archivo para no interferir con datos de pruebas anteriores."""
    app = create_app()
    app.config["TESTING"] = True
    client = app.test_client()

    assert _login(client, "patricia", "admin123").status_code == 200

    # Guardar stock actual antes del reset
    prod = ProductoService.buscar_por_codigo("780123456701")
    stock_antes = prod.stock_actual

    cfg = load_config()
    carpeta_orig = cfg["backup_local_dir"]
    gdrive_orig = cfg["gdrive_enabled"]
    try:
        bkp_dir = tmp_path / "bkp_reset"
        cfg["backup_local_dir"] = str(bkp_dir)
        cfg["gdrive_enabled"] = False
        save_config(cfg)

        # Contraseña incorrecta -> 403
        r_bad = client.post(
            "/api/ventas/reset",
            json={"confirmacion": "RESETEAR", "password": "clave_incorrecta"},
        )
        assert r_bad.status_code == 403

        # Confirmación incorrecta -> 400
        r_bad_txt = client.post(
            "/api/ventas/reset",
            json={"confirmacion": "borrar", "password": "admin123"},
        )
        assert r_bad_txt.status_code == 400

        # Reset válido -> 200
        r_ok = client.post(
            "/api/ventas/reset",
            json={"confirmacion": "RESETEAR", "password": "admin123"},
        )
        assert r_ok.status_code == 200
        data = json.loads(r_ok.data)
        assert data["ok"] is True
        assert "pre_reset_ventas" in data["respaldo_previo"]
        assert os.path.isfile(os.path.join(str(bkp_dir), data["respaldo_previo"]))

        # Verificar tablas en 0 y stock sin cambios
        conn = get_db_connection()
        try:
            assert conn.execute("SELECT COUNT(*) FROM ventas").fetchone()[0] == 0
            assert conn.execute("SELECT COUNT(*) FROM detalle_ventas").fetchone()[0] == 0
            assert conn.execute("SELECT COUNT(*) FROM cierres_caja").fetchone()[0] == 0
            assert (
                conn.execute(
                    "SELECT COUNT(*) FROM movimientos_inventario WHERE tipo_movimiento = 'VENTA'"
                ).fetchone()[0]
                == 0
            )
        finally:
            conn.close()

        prod_despues = ProductoService.buscar_por_codigo("780123456701")
        assert prod_despues.stock_actual == stock_antes
    finally:
        cfg = load_config()
        cfg["backup_local_dir"] = carpeta_orig
        cfg["gdrive_enabled"] = gdrive_orig
        save_config(cfg)
