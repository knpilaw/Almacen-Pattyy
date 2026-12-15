"""
Pruebas de nombre "Minimarket PATTY", revisión/eliminación de boletas,
restitución de stock y correlativos sin colisión.
"""

import json
from backend.app import create_app
from backend.config import get_config_path, load_config, save_config
from backend.services.producto_service import ProductoService


def _login(client, usuario, password):
    return client.post(
        "/api/auth/login",
        json={"nombre_usuario": usuario, "password": password},
    )


def test_nombre_local_minimarket_patty_y_migracion():
    cfg = load_config()
    assert "LA YEMA" not in cfg["nombre_local"].upper()
    assert cfg["nombre_local"] == "Minimarket PATTY"

    # Simular un config.json antiguo con "Almacén LA YEMA - Minimarket Patty"
    with open(get_config_path(), "w", encoding="utf-8") as f:
        json.dump({**cfg, "nombre_local": "Almacén LA YEMA - Minimarket Patty"}, f)

    migrado = load_config()
    assert migrado["nombre_local"] == "Minimarket PATTY"


def test_revisar_y_eliminar_boletas_con_stock_y_correlativo():
    app = create_app()
    app.config["TESTING"] = True
    client = app.test_client()

    assert _login(client, "patricia", "admin123").status_code == 200

    prod = ProductoService.buscar_por_codigo("780223456702")
    assert prod is not None
    stock_inicial = prod.stock_actual

    # Emitir 2 boletas consecutivas
    r1 = client.post(
        "/api/ventas",
        json={"items": [{"producto_id": prod.id, "cantidad": 2}], "metodo_pago": "EFECTIVO", "monto_pagado": 5000},
    )
    assert r1.status_code == 201
    v1 = json.loads(r1.data)["venta"]

    r2 = client.post(
        "/api/ventas",
        json={"items": [{"producto_id": prod.id, "cantidad": 1}], "metodo_pago": "TRANSFERENCIA", "monto_pagado": 1900},
    )
    assert r2.status_code == 201
    v2 = json.loads(r2.data)["venta"]

    assert ProductoService.obtener_por_id(prod.id).stock_actual == stock_inicial - 3

    # Revisar detalle y búsqueda filtrada
    r_det = client.get(f"/api/ventas/{v1['id']}")
    assert r_det.status_code == 200
    assert len(json.loads(r_det.data)["detalles"]) == 1

    r_list = client.get(f"/api/ventas?busqueda={v1['codigo_boleta']}")
    assert r_list.status_code == 200
    assert len(json.loads(r_list.data)) == 1

    # Un cajero NO puede eliminar boletas -> 403
    assert _login(client, "cajero", "cajero123").status_code == 200
    assert client.delete(f"/api/ventas/{v1['id']}").status_code == 403

    # La Dueña elimina la primera boleta (devolver_stock=True por defecto)
    assert _login(client, "patricia", "admin123").status_code == 200
    r_del1 = client.delete(f"/api/ventas/{v1['id']}")
    assert r_del1.status_code == 200
    del1_data = json.loads(r_del1.data)
    assert del1_data["unidades_devueltas"] == 2
    assert ProductoService.obtener_por_id(prod.id).stock_actual == stock_inicial - 1
    assert client.get(f"/api/ventas/{v1['id']}").status_code == 404

    # Emitir una 3ra boleta: NO debe colisionar con el código de v2
    r3 = client.post(
        "/api/ventas",
        json={"items": [{"producto_id": prod.id, "cantidad": 1}], "metodo_pago": "EFECTIVO", "monto_pagado": 2000},
    )
    assert r3.status_code == 201
    v3 = json.loads(r3.data)["venta"]
    assert v3["codigo_boleta"] != v2["codigo_boleta"]

    # Eliminar v2 con devolver_stock=False (no debe alterar el stock actual)
    stock_prev = ProductoService.obtener_por_id(prod.id).stock_actual
    r_del2 = client.delete(f"/api/ventas/{v2['id']}", json={"devolver_stock": False})
    assert r_del2.status_code == 200
    assert ProductoService.obtener_por_id(prod.id).stock_actual == stock_prev

    # Historial para gráfico del Dashboard
    r_hist = client.get("/api/reportes/ventas-historial")
    assert r_hist.status_code == 200
    assert isinstance(json.loads(r_hist.data), list)
