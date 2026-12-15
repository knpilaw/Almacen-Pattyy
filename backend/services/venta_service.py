"""
Servicio de Ventas y Facturación Interna POS
"""

from datetime import datetime
from typing import Any, Dict, List, Optional
from ..database import get_db_connection
from ..models.venta import DetalleVenta, Venta
from .caja_service import CajaService


class VentaService:
    @staticmethod
    def generar_codigo_boleta(conn) -> str:
        """Genera un código correlativo único para el ticket interno, ej: BOL-20261215-0001."""
        hoy = datetime.now().strftime("%Y%m%d")
        prefijo = f"BOL-{hoy}-"
        cursor = conn.cursor()
        cursor.execute(
            "SELECT codigo_boleta FROM ventas WHERE codigo_boleta LIKE ? ORDER BY codigo_boleta DESC LIMIT 1",
            (f"{prefijo}%",),
        )
        row = cursor.fetchone()
        if row and row[0]:
            try:
                correlativo = int(str(row[0]).rsplit("-", 1)[-1]) + 1
            except ValueError:
                correlativo = 1
        else:
            correlativo = 1
        return f"{prefijo}{correlativo:04d}"

    @staticmethod
    def procesar_venta(
        usuario_id: int,
        items: List[Dict[str, Any]],
        metodo_pago: str = "EFECTIVO",
        monto_pagado: int = 0,
    ) -> Venta:
        """
        Registra una venta de forma atómica:
        1. Valida disponibilidad de stock.
        2. Inserta la venta principal vinculada a la caja abierta.
        3. Inserta cada detalle (congelando precio y costo).
        4. Descuenta el stock en la tabla productos.
        5. Registra el movimiento en la bitácora de inventario.
        """
        if not items:
            raise ValueError("La venta debe contener al menos un producto.")

        if metodo_pago not in ("EFECTIVO", "MERCADO_PAGO", "TRANSFERENCIA"):
            raise ValueError(f"Método de pago '{metodo_pago}' no soportado.")

        conn = get_db_connection()
        try:
            cursor = conn.cursor()

            # Obtener caja activa para el usuario (si existe)
            caja_activa = CajaService.obtener_caja_activa(usuario_id)
            cierre_caja_id = caja_activa.id if caja_activa else None

            # 1. Calcular total y validar productos
            total_calculado = 0
            items_procesados = []

            for item in items:
                prod_id = int(item["producto_id"])
                cantidad = int(item["cantidad"])
                if cantidad <= 0:
                    raise ValueError("La cantidad debe ser mayor a cero.")

                cursor.execute(
                    "SELECT id, codigo_barra, nombre, precio_costo, precio_venta, stock_actual, activo FROM productos WHERE id = ?",
                    (prod_id,),
                )
                prod = cursor.fetchone()
                if not prod or not prod["activo"]:
                    raise ValueError(f"El producto ID {prod_id} no está disponible.")

                if prod["stock_actual"] < cantidad:
                    raise ValueError(
                        f"Stock insuficiente para '{prod['nombre']}'. Disponible: {prod['stock_actual']}, solicitado: {cantidad}."
                    )

                subtotal = prod["precio_venta"] * cantidad
                total_calculado += subtotal

                items_procesados.append({
                    "producto_id": prod["id"],
                    "codigo_barra": prod["codigo_barra"],
                    "nombre": prod["nombre"],
                    "cantidad": cantidad,
                    "precio_unitario": prod["precio_venta"],
                    "costo_unitario": prod["precio_costo"],
                    "subtotal": subtotal,
                    "stock_anterior": prod["stock_actual"],
                    "stock_nuevo": prod["stock_actual"] - cantidad,
                })

            # Validar vuelto si es efectivo
            monto_pagado_final = monto_pagado if monto_pagado > 0 else total_calculado
            if metodo_pago == "EFECTIVO" and monto_pagado_final < total_calculado:
                raise ValueError("El monto entregado en efectivo es menor al total de la venta.")

            vuelto = max(0, monto_pagado_final - total_calculado)
            codigo_boleta = VentaService.generar_codigo_boleta(conn)

            # 2. Insertar encabezado de venta
            cursor.execute(
                """
                INSERT INTO ventas (
                    codigo_boleta, usuario_id, cierre_caja_id, total,
                    metodo_pago, monto_pagado, vuelto, estado
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'COMPLETADA')
                """,
                (
                    codigo_boleta,
                    usuario_id,
                    cierre_caja_id,
                    total_calculado,
                    metodo_pago,
                    monto_pagado_final,
                    vuelto,
                ),
            )
            venta_id = cursor.lastrowid

            # 3. Insertar detalles, descontar stock y registrar bitácora
            detalles_entidad = []
            for item in items_procesados:
                # Detalle
                cursor.execute(
                    """
                    INSERT INTO detalle_ventas (
                        venta_id, producto_id, cantidad, precio_unitario, costo_unitario, subtotal
                    ) VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        venta_id,
                        item["producto_id"],
                        item["cantidad"],
                        item["precio_unitario"],
                        item["costo_unitario"],
                        item["subtotal"],
                    ),
                )
                det_id = cursor.lastrowid

                # Descontar stock
                cursor.execute(
                    """
                    UPDATE productos 
                    SET stock_actual = ?, actualizado_en = CURRENT_TIMESTAMP
                    WHERE id = ?
                    """,
                    (item["stock_nuevo"], item["producto_id"]),
                )

                # Auditoría inventario
                cursor.execute(
                    """
                    INSERT INTO movimientos_inventario (
                        producto_id, usuario_id, tipo_movimiento,
                        cantidad, stock_anterior, stock_nuevo, motivo
                    ) VALUES (?, ?, 'VENTA', ?, ?, ?, ?)
                    """,
                    (
                        item["producto_id"],
                        usuario_id,
                        item["cantidad"],
                        item["stock_anterior"],
                        item["stock_nuevo"],
                        f"Venta ticket {codigo_boleta}",
                    ),
                )

                detalles_entidad.append(
                    DetalleVenta(
                        id=det_id,
                        venta_id=venta_id,
                        producto_id=item["producto_id"],
                        cantidad=item["cantidad"],
                        precio_unitario=item["precio_unitario"],
                        costo_unitario=item["costo_unitario"],
                        subtotal=item["subtotal"],
                        producto_nombre=item["nombre"],
                        codigo_barra=item["codigo_barra"],
                    )
                )

            conn.commit()

            # Retornar objeto completo
            cursor.execute("SELECT nombre_completo FROM usuarios WHERE id = ?", (usuario_id,))
            usuario_nombre = cursor.fetchone()["nombre_completo"]

            return Venta(
                id=venta_id,
                codigo_boleta=codigo_boleta,
                usuario_id=usuario_id,
                cierre_caja_id=cierre_caja_id,
                total=total_calculado,
                metodo_pago=metodo_pago,
                monto_pagado=monto_pagado_final,
                vuelto=vuelto,
                estado="COMPLETADA",
                usuario_nombre=usuario_nombre,
                detalles=detalles_entidad,
            )
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    @staticmethod
    def obtener_por_id(venta_id: int) -> Optional[Venta]:
        conn = get_db_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT v.*, u.nombre_completo AS usuario_nombre
                FROM ventas v
                JOIN usuarios u ON v.usuario_id = u.id
                WHERE v.id = ?
                """,
                (venta_id,),
            )
            v_row = cursor.fetchone()
            if not v_row:
                return None

            cursor.execute(
                """
                SELECT d.*, p.nombre AS producto_nombre, p.codigo_barra
                FROM detalle_ventas d
                JOIN productos p ON d.producto_id = p.id
                WHERE d.venta_id = ?
                """,
                (venta_id,),
            )
            detalles = [DetalleVenta.from_row(d) for d in cursor.fetchall()]
            venta = Venta.from_row(v_row)
            venta.detalles = detalles
            return venta
        finally:
            conn.close()

    @staticmethod
    def listar_recientes(
        limit: int = 50,
        offset: int = 0,
        busqueda: Optional[str] = None,
        fecha_inicio: Optional[str] = None,
        fecha_fin: Optional[str] = None,
        metodo_pago: Optional[str] = None,
    ) -> List[Venta]:
        conn = get_db_connection()
        try:
            cursor = conn.cursor()
            query = """
                SELECT v.*, u.nombre_completo AS usuario_nombre
                FROM ventas v
                JOIN usuarios u ON v.usuario_id = u.id
                WHERE 1=1
            """
            params: List[Any] = []

            if busqueda and busqueda.strip():
                termino = f"%{busqueda.strip()}%"
                query += " AND (v.codigo_boleta LIKE ? OR u.nombre_completo LIKE ?)"
                params.extend([termino, termino])

            if fecha_inicio and fecha_inicio.strip():
                query += " AND date(v.fecha_hora, 'localtime') >= date(?)"
                params.append(fecha_inicio.strip())

            if fecha_fin and fecha_fin.strip():
                query += " AND date(v.fecha_hora, 'localtime') <= date(?)"
                params.append(fecha_fin.strip())

            if metodo_pago and metodo_pago.strip():
                query += " AND v.metodo_pago = ?"
                params.append(metodo_pago.strip().upper())

            query += " ORDER BY v.id DESC LIMIT ? OFFSET ?"
            params.extend([max(1, int(limit)), max(0, int(offset))])

            cursor.execute(query, tuple(params))
            ventas = [Venta.from_row(r) for r in cursor.fetchall()]
            return ventas
        finally:
            conn.close()

    @staticmethod
    def eliminar_venta(venta_id: int, devolver_stock: bool = True) -> Dict[str, Any]:
        """
        Elimina una boleta/venta específica (ej. boleta de prueba o emitida por error).
        Si devolver_stock=True, restituye las unidades vendidas al stock de bodega.
        Limpia el movimiento de inventario asociado y recalcula el cierre de caja si estaba cerrado.
        """
        conn = get_db_connection()
        try:
            cursor = conn.cursor()
            v_row = cursor.execute(
                "SELECT id, codigo_boleta, total, cierre_caja_id FROM ventas WHERE id = ?",
                (venta_id,),
            ).fetchone()
            if not v_row:
                raise LookupError("Boleta no encontrada.")

            codigo_boleta = v_row["codigo_boleta"]
            total_eliminado = int(v_row["total"])
            cierre_caja_id = v_row["cierre_caja_id"]

            detalles = cursor.execute(
                "SELECT producto_id, cantidad FROM detalle_ventas WHERE venta_id = ?",
                (venta_id,),
            ).fetchall()

            unidades_devueltas = 0
            if devolver_stock:
                for det in detalles:
                    cant = int(det["cantidad"])
                    cursor.execute(
                        """
                        UPDATE productos
                        SET stock_actual = stock_actual + ?, actualizado_en = CURRENT_TIMESTAMP
                        WHERE id = ?
                        """,
                        (cant, det["producto_id"]),
                    )
                    unidades_devueltas += cant

            # Eliminar bitácora de salida de esta boleta
            cursor.execute(
                "DELETE FROM movimientos_inventario WHERE tipo_movimiento = 'VENTA' AND motivo = ?",
                (f"Venta ticket {codigo_boleta}",),
            )

            # Eliminar detalles y encabezado de venta
            cursor.execute("DELETE FROM detalle_ventas WHERE venta_id = ?", (venta_id,))
            cursor.execute("DELETE FROM ventas WHERE id = ?", (venta_id,))

            # Si pertenecía a un turno de caja ya cerrado, recalcular sus totales
            if cierre_caja_id is not None:
                caja_row = cursor.execute(
                    "SELECT id, monto_inicial, total_declarado, estado FROM cierres_caja WHERE id = ?",
                    (cierre_caja_id,),
                ).fetchone()
                if caja_row and caja_row["estado"] == "CERRADA":
                    tots = cursor.execute(
                        """
                        SELECT
                            COALESCE(SUM(CASE WHEN metodo_pago = 'EFECTIVO' THEN total ELSE 0 END), 0) AS ef,
                            COALESCE(SUM(CASE WHEN metodo_pago = 'MERCADO_PAGO' THEN total ELSE 0 END), 0) AS mp,
                            COALESCE(SUM(CASE WHEN metodo_pago = 'TRANSFERENCIA' THEN total ELSE 0 END), 0) AS tr
                        FROM ventas
                        WHERE cierre_caja_id = ? AND estado = 'COMPLETADA'
                        """,
                        (cierre_caja_id,),
                    ).fetchone()
                    nuevo_esperado = int(caja_row["monto_inicial"]) + int(tots["ef"])
                    nueva_dif = int(caja_row["total_declarado"]) - nuevo_esperado
                    cursor.execute(
                        """
                        UPDATE cierres_caja SET
                            total_ventas_efectivo = ?,
                            total_ventas_mercado_pago = ?,
                            total_ventas_transferencia = ?,
                            total_esperado = ?,
                            diferencia = ?
                        WHERE id = ?
                        """,
                        (
                            int(tots["ef"]),
                            int(tots["mp"]),
                            int(tots["tr"]),
                            nuevo_esperado,
                            nueva_dif,
                            cierre_caja_id,
                        ),
                    )

            conn.commit()
            return {
                "ok": True,
                "venta_id": venta_id,
                "codigo_boleta": codigo_boleta,
                "total_eliminado": total_eliminado,
                "devolver_stock": bool(devolver_stock),
                "unidades_devueltas": unidades_devueltas,
                "mensaje": (
                    f"Boleta {codigo_boleta} eliminada correctamente"
                    + (f" ({unidades_devueltas} u. devueltas a bodega)." if devolver_stock else ".")
                ),
            }
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    @staticmethod
    def resetear_ventas(admin_id: int, password: str) -> Dict[str, Any]:
        """
        Resetea todas las ventas, detalles, cierres de caja y movimientos de tipo VENTA.
        Exige verificar la contraseña del administrador y crea un respaldo previo obligatorio.
        NO modifica el stock_actual de los productos (refleja el stock físico en bodega).
        """
        from .auth_service import verify_password
        from .backup_service import BackupService

        conn_check = get_db_connection()
        try:
            row = conn_check.execute(
                "SELECT id, rol, activo, password_hash FROM usuarios WHERE id = ?",
                (admin_id,),
            ).fetchone()
            if not row or row["activo"] != 1 or row["rol"] != "ADMINISTRADOR":
                raise PermissionError("Solo un administrador activo puede resetear las ventas.")
            valido, _ = verify_password(password or "", row["password_hash"])
            if not valido:
                raise PermissionError("Contraseña de administrador incorrecta.")
        finally:
            conn_check.close()

        # Respaldo obligatorio antes de borrar datos
        respaldo = BackupService.crear_respaldo(motivo="pre_reset_ventas", subir_a_drive=True)
        if not respaldo or not respaldo.get("ok"):
            raise RuntimeError("No se pudo crear el respaldo previo; reseteo abortado.")

        conn = get_db_connection()
        try:
            cursor = conn.cursor()
            n_detalles = int(cursor.execute("SELECT COUNT(*) FROM detalle_ventas").fetchone()[0])
            n_ventas = int(cursor.execute("SELECT COUNT(*) FROM ventas").fetchone()[0])
            n_cierres = int(cursor.execute("SELECT COUNT(*) FROM cierres_caja").fetchone()[0])
            n_movs = int(
                cursor.execute(
                    "SELECT COUNT(*) FROM movimientos_inventario WHERE tipo_movimiento = 'VENTA'"
                ).fetchone()[0]
            )

            cursor.execute("DELETE FROM detalle_ventas")
            cursor.execute("DELETE FROM ventas")
            cursor.execute("DELETE FROM cierres_caja")
            cursor.execute("DELETE FROM movimientos_inventario WHERE tipo_movimiento = 'VENTA'")
            cursor.execute(
                "DELETE FROM sqlite_sequence WHERE name IN ('ventas', 'detalle_ventas', 'cierres_caja')"
            )
            conn.commit()

            return {
                "ok": True,
                "respaldo_previo": respaldo["archivo"],
                "eliminados": {
                    "ventas": n_ventas,
                    "detalle_ventas": n_detalles,
                    "cierres_caja": n_cierres,
                    "movimientos_venta": n_movs,
                },
                "mensaje": (
                    f"Ventas reseteadas correctamente ({n_ventas} ventas eliminadas). "
                    f"Respaldo previo guardado: {respaldo['archivo']}."
                ),
            }
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
