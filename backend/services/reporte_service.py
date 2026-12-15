"""
Servicio para reportes analíticos, cierres consolidados e inteligencia de inventario
"""

import math
from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Tuple
from ..database import get_db_connection


class ReporteService:
    @staticmethod
    def resumen_dashboard() -> Dict[str, Any]:
        """Resumen ejecutivo para la pantalla principal del administrador."""
        conn = get_db_connection()
        try:
            cursor = conn.cursor()

            # 1. Cantidad y valorización del inventario
            cursor.execute(
                """
                SELECT 
                    COUNT(*) AS total_productos,
                    COALESCE(SUM(stock_actual), 0) AS total_unidades_bodega,
                    COALESCE(SUM(stock_actual * precio_costo), 0) AS valor_inventario_costo,
                    COALESCE(SUM(stock_actual * precio_venta), 0) AS valor_inventario_venta
                FROM productos
                WHERE activo = 1
                """
            )
            inv_stats = dict(cursor.fetchone())

            # 2. Cantidad de productos con stock bajo
            cursor.execute("SELECT COUNT(*) FROM productos WHERE activo = 1 AND stock_actual <= stock_minimo")
            inv_stats["productos_stock_bajo"] = cursor.fetchone()[0]

            # 3. Ventas de hoy
            cursor.execute(
                """
                SELECT 
                    COUNT(*) AS transacciones_hoy,
                    COALESCE(SUM(total), 0) AS total_ventas_hoy,
                    COALESCE(SUM(CASE WHEN metodo_pago = 'EFECTIVO' THEN total ELSE 0 END), 0) AS efectivo_hoy,
                    COALESCE(SUM(CASE WHEN metodo_pago = 'MERCADO_PAGO' THEN total ELSE 0 END), 0) AS mercado_pago_hoy
                FROM ventas
                WHERE date(fecha_hora) = date('now') AND estado = 'COMPLETADA'
                """
            )
            ventas_hoy = dict(cursor.fetchone())

            # 4. Utilidad estimada de hoy
            cursor.execute(
                """
                SELECT 
                    COALESCE(SUM((d.precio_unitario - d.costo_unitario) * d.cantidad), 0) AS utilidad_estimada_hoy
                FROM detalle_ventas d
                JOIN ventas v ON d.venta_id = v.id
                WHERE date(v.fecha_hora) = date('now') AND v.estado = 'COMPLETADA'
                """
            )
            ventas_hoy["utilidad_estimada_hoy"] = cursor.fetchone()[0]

            return {
                "inventario": inv_stats,
                "ventas_hoy": ventas_hoy,
            }
        finally:
            conn.close()

    @staticmethod
    def reporte_mas_vendidos(limite: int = 10, fecha_inicio: Optional[str] = None, fecha_fin: Optional[str] = None) -> List[Dict[str, Any]]:
        """Identifica los artículos de mayor rotación (unidades vendidas e ingresos generados)."""
        conn = get_db_connection()
        try:
            cursor = conn.cursor()
            query = """
                SELECT 
                    p.id,
                    p.codigo_barra,
                    p.nombre,
                    c.nombre AS categoria,
                    p.stock_actual,
                    SUM(d.cantidad) AS unidades_vendidas,
                    SUM(d.subtotal) AS total_recaudado,
                    SUM((d.precio_unitario - d.costo_unitario) * d.cantidad) AS utilidad_generada
                FROM detalle_ventas d
                JOIN ventas v ON d.venta_id = v.id
                JOIN productos p ON d.producto_id = p.id
                JOIN categorias c ON p.categoria_id = c.id
                WHERE v.estado = 'COMPLETADA'
            """
            params: List[Any] = []
            if fecha_inicio:
                query += " AND date(v.fecha_hora) >= date(?)"
                params.append(fecha_inicio)
            if fecha_fin:
                query += " AND date(v.fecha_hora) <= date(?)"
                params.append(fecha_fin)

            query += """
                GROUP BY p.id, p.codigo_barra, p.nombre, c.nombre, p.stock_actual
                ORDER BY unidades_vendidas DESC
                LIMIT ?
            """
            params.append(limite)

            cursor.execute(query, tuple(params))
            return [dict(r) for r in cursor.fetchall()]
        finally:
            conn.close()

    @staticmethod
    def reporte_diario(fecha: Optional[str] = None) -> Dict[str, Any]:
        """Genera el consolidado diario de ventas (tipo cierre de jornada)."""
        fecha_consulta = fecha or date.today().isoformat()
        conn = get_db_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT 
                    COUNT(*) AS total_ventas,
                    COALESCE(SUM(total), 0) AS total_recaudado,
                    COALESCE(SUM(CASE WHEN metodo_pago = 'EFECTIVO' THEN total ELSE 0 END), 0) AS total_efectivo,
                    COALESCE(SUM(CASE WHEN metodo_pago = 'MERCADO_PAGO' THEN total ELSE 0 END), 0) AS total_mercado_pago,
                    COALESCE(SUM(CASE WHEN metodo_pago = 'TRANSFERENCIA' THEN total ELSE 0 END), 0) AS total_transferencia
                FROM ventas
                WHERE date(fecha_hora) = date(?) AND estado = 'COMPLETADA'
                """,
                (fecha_consulta,),
            )
            totales = dict(cursor.fetchone())

            cursor.execute(
                """
                SELECT 
                    COALESCE(SUM((d.precio_unitario - d.costo_unitario) * d.cantidad), 0) AS ganancia_bruta
                FROM detalle_ventas d
                JOIN ventas v ON d.venta_id = v.id
                WHERE date(v.fecha_hora) = date(?) AND v.estado = 'COMPLETADA'
                """,
                (fecha_consulta,),
            )
            totales["ganancia_bruta"] = cursor.fetchone()[0]
            totales["fecha"] = fecha_consulta

            return totales
        finally:
            conn.close()

    @staticmethod
    def resolver_periodo(
        periodo: str = "mensual",
        fecha_inicio: Optional[str] = None,
        fecha_fin: Optional[str] = None,
    ) -> Tuple[str, str, str, int]:
        """
        Resuelve el rango de fechas (inicio_iso, fin_iso, etiqueta, dias) para un período:
        - semanal: últimos 7 días (incluye hoy)
        - mensual: últimos 30 días (incluye hoy)
        - semestral: últimos 182 días (incluye hoy)
        - personalizado: requiere fecha_inicio y fecha_fin (YYYY-MM-DD)
        """
        p = (periodo or "mensual").strip().lower()
        hoy = date.today()

        if p == "semanal":
            inicio = hoy - timedelta(days=6)
            return inicio.isoformat(), hoy.isoformat(), "Últimos 7 días (Semanal)", 7
        if p == "mensual":
            inicio = hoy - timedelta(days=29)
            return inicio.isoformat(), hoy.isoformat(), "Últimos 30 días (Mensual)", 30
        if p == "semestral":
            inicio = hoy - timedelta(days=181)
            return inicio.isoformat(), hoy.isoformat(), "Últimos 6 meses (Semestral)", 182
        if p == "personalizado":
            if not fecha_inicio or not fecha_fin:
                raise ValueError("Para período personalizado debe indicar fecha_inicio y fecha_fin.")
            try:
                d_ini = date.fromisoformat(str(fecha_inicio).strip())
                d_fin = date.fromisoformat(str(fecha_fin).strip())
            except ValueError as exc:
                raise ValueError("Formato de fecha inválido. Use YYYY-MM-DD.") from exc
            if d_ini > d_fin:
                raise ValueError("La fecha de inicio no puede ser posterior a la fecha de fin.")
            dias = (d_fin - d_ini).days + 1
            return d_ini.isoformat(), d_fin.isoformat(), f"Del {d_ini.isoformat()} al {d_fin.isoformat()}", dias

        raise ValueError(
            f"Período '{periodo}' no válido. Use: semanal, mensual, semestral o personalizado."
        )

    @staticmethod
    def reporte_productos_periodo(
        periodo: str = "mensual",
        fecha_inicio: Optional[str] = None,
        fecha_fin: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Detalle por producto de ventas, costos, utilidad, cobertura de stock
        y recomendación de inversión en el período consultado.
        """
        ini, fin, etiqueta, dias = ReporteService.resolver_periodo(periodo, fecha_inicio, fecha_fin)
        conn = get_db_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT
                    p.id,
                    p.codigo_barra,
                    p.nombre,
                    c.nombre AS categoria,
                    p.stock_actual,
                    p.stock_minimo,
                    p.precio_costo,
                    p.precio_venta,
                    COALESCE(SUM(CASE WHEN v.id IS NOT NULL THEN d.cantidad ELSE 0 END), 0) AS unidades_vendidas,
                    COALESCE(SUM(CASE WHEN v.id IS NOT NULL THEN d.subtotal ELSE 0 END), 0) AS ingresos,
                    COALESCE(SUM(CASE WHEN v.id IS NOT NULL THEN d.costo_unitario * d.cantidad ELSE 0 END), 0) AS costo_total
                FROM productos p
                JOIN categorias c ON p.categoria_id = c.id
                LEFT JOIN detalle_ventas d ON d.producto_id = p.id
                LEFT JOIN ventas v ON d.venta_id = v.id
                    AND v.estado = 'COMPLETADA'
                    AND date(v.fecha_hora, 'localtime') BETWEEN date(?) AND date(?)
                WHERE p.activo = 1 OR v.id IS NOT NULL
                GROUP BY p.id, p.codigo_barra, p.nombre, c.nombre,
                         p.stock_actual, p.stock_minimo, p.precio_costo, p.precio_venta
                ORDER BY unidades_vendidas DESC, ingresos DESC, p.nombre ASC
                """,
                (ini, fin),
            )
            filas = [dict(r) for r in cursor.fetchall()]

            total_ingresos = sum(f["ingresos"] for f in filas)
            con_ventas = [f for f in filas if f["unidades_vendidas"] > 0]
            top_count = max(1, math.ceil(len(con_ventas) * 0.2)) if con_ventas else 0
            top_ids = {f["id"] for f in con_ventas[:top_count]}

            productos = []
            for f in filas:
                unidades = int(f["unidades_vendidas"])
                ingresos = int(f["ingresos"])
                costo_total = int(f["costo_total"])
                utilidad = ingresos - costo_total
                margen_pct = round((utilidad / ingresos) * 100, 1) if ingresos > 0 else 0.0
                promedio_diario = round(unidades / dias, 2) if dias > 0 else 0.0
                stock_actual = int(f["stock_actual"])
                stock_minimo = int(f["stock_minimo"])
                dias_cobertura = (
                    round(stock_actual / promedio_diario, 1) if promedio_diario > 0 else None
                )
                participacion_pct = (
                    round((ingresos / total_ingresos) * 100, 1) if total_ingresos > 0 else 0.0
                )

                if unidades == 0:
                    recomendacion = "SIN VENTAS"
                elif (
                    f["id"] in top_ids
                    and (
                        (dias_cobertura is not None and dias_cobertura < 14)
                        or stock_actual <= stock_minimo
                    )
                ):
                    recomendacion = "INVERTIR MÁS"
                elif (
                    f["id"] not in top_ids
                    and dias_cobertura is not None
                    and dias_cobertura > 60
                ):
                    recomendacion = "REDUCIR COMPRA"
                else:
                    recomendacion = "MANTENER"

                productos.append({
                    "id": f["id"],
                    "codigo_barra": f["codigo_barra"],
                    "nombre": f["nombre"],
                    "categoria": f["categoria"],
                    "unidades_vendidas": unidades,
                    "ingresos": ingresos,
                    "costo_total": costo_total,
                    "utilidad": utilidad,
                    "margen_pct": margen_pct,
                    "promedio_diario": promedio_diario,
                    "stock_actual": stock_actual,
                    "stock_minimo": stock_minimo,
                    "dias_cobertura": dias_cobertura,
                    "participacion_pct": participacion_pct,
                    "recomendacion": recomendacion,
                })

            return {
                "periodo": (periodo or "mensual").strip().lower(),
                "fecha_inicio": ini,
                "fecha_fin": fin,
                "etiqueta": etiqueta,
                "dias": dias,
                "total_ingresos": total_ingresos,
                "productos": productos,
            }
        finally:
            conn.close()

    @staticmethod
    def resumen_financiero_periodo(
        periodo: str = "mensual",
        fecha_inicio: Optional[str] = None,
        fecha_fin: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Consolidado financiero y de inversión del período: ventas, costos, utilidad,
        margen, desglose por medio de pago, día, categoría, inventario actual,
        compras de reposición y mermas.
        """
        ini, fin, etiqueta, dias = ReporteService.resolver_periodo(periodo, fecha_inicio, fecha_fin)
        conn = get_db_connection()
        try:
            cursor = conn.cursor()

            # 1. Totales de ventas completadas
            cursor.execute(
                """
                SELECT
                    COUNT(*) AS n_boletas,
                    COALESCE(SUM(total), 0) AS total_ventas
                FROM ventas
                WHERE estado = 'COMPLETADA'
                  AND date(fecha_hora, 'localtime') BETWEEN date(?) AND date(?)
                """,
                (ini, fin),
            )
            v_tot = dict(cursor.fetchone())
            n_boletas = int(v_tot["n_boletas"])
            total_ventas = int(v_tot["total_ventas"])
            ticket_promedio = round(total_ventas / n_boletas) if n_boletas > 0 else 0

            # 2. Costo de mercadería vendida (congelado en detalle_ventas)
            cursor.execute(
                """
                SELECT
                    COALESCE(SUM(d.costo_unitario * d.cantidad), 0) AS costo_mercaderia_vendida,
                    COALESCE(SUM(d.subtotal), 0) AS ingresos_detalle
                FROM detalle_ventas d
                JOIN ventas v ON d.venta_id = v.id
                WHERE v.estado = 'COMPLETADA'
                  AND date(v.fecha_hora, 'localtime') BETWEEN date(?) AND date(?)
                """,
                (ini, fin),
            )
            c_tot = cursor.fetchone()
            costo_vendido = int(c_tot["costo_mercaderia_vendida"])
            utilidad_bruta = total_ventas - costo_vendido
            margen_pct = round((utilidad_bruta / total_ventas) * 100, 1) if total_ventas > 0 else 0.0

            # 3. Ventas por método de pago
            cursor.execute(
                """
                SELECT
                    metodo_pago,
                    COUNT(*) AS boletas,
                    COALESCE(SUM(total), 0) AS total
                FROM ventas
                WHERE estado = 'COMPLETADA'
                  AND date(fecha_hora, 'localtime') BETWEEN date(?) AND date(?)
                GROUP BY metodo_pago
                """,
                (ini, fin),
            )
            metodos_map = {
                "EFECTIVO": {"metodo": "EFECTIVO", "boletas": 0, "total": 0},
                "MERCADO_PAGO": {"metodo": "MERCADO_PAGO", "boletas": 0, "total": 0},
                "TRANSFERENCIA": {"metodo": "TRANSFERENCIA", "boletas": 0, "total": 0},
            }
            for row in cursor.fetchall():
                metodos_map[row["metodo_pago"]] = {
                    "metodo": row["metodo_pago"],
                    "boletas": int(row["boletas"]),
                    "total": int(row["total"]),
                }
            por_metodo_pago = list(metodos_map.values())

            # 4. Ventas por día
            cursor.execute(
                """
                SELECT
                    date(fecha_hora, 'localtime') AS fecha,
                    COUNT(*) AS boletas,
                    COALESCE(SUM(total), 0) AS total
                FROM ventas
                WHERE estado = 'COMPLETADA'
                  AND date(fecha_hora, 'localtime') BETWEEN date(?) AND date(?)
                GROUP BY date(fecha_hora, 'localtime')
                ORDER BY fecha ASC
                """,
                (ini, fin),
            )
            por_dia = [
                {"fecha": r["fecha"], "boletas": int(r["boletas"]), "total": int(r["total"])}
                for r in cursor.fetchall()
            ]

            # 5. Ventas por categoría
            cursor.execute(
                """
                SELECT
                    c.nombre AS categoria,
                    COALESCE(SUM(d.cantidad), 0) AS unidades,
                    COALESCE(SUM(d.subtotal), 0) AS ingresos,
                    COALESCE(SUM(d.costo_unitario * d.cantidad), 0) AS costo
                FROM detalle_ventas d
                JOIN ventas v ON d.venta_id = v.id
                JOIN productos p ON d.producto_id = p.id
                JOIN categorias c ON p.categoria_id = c.id
                WHERE v.estado = 'COMPLETADA'
                  AND date(v.fecha_hora, 'localtime') BETWEEN date(?) AND date(?)
                GROUP BY c.id, c.nombre
                ORDER BY ingresos DESC
                """,
                (ini, fin),
            )
            por_categoria = []
            for r in cursor.fetchall():
                ing = int(r["ingresos"])
                cst = int(r["costo"])
                ut = ing - cst
                por_categoria.append({
                    "categoria": r["categoria"],
                    "unidades": int(r["unidades"]),
                    "ingresos": ing,
                    "costo": cst,
                    "utilidad": ut,
                    "margen_pct": round((ut / ing) * 100, 1) if ing > 0 else 0.0,
                })

            # 6. Valorización actual de inventario + compras y mermas del período
            cursor.execute(
                """
                SELECT
                    COALESCE(SUM(stock_actual * precio_costo), 0) AS valor_inventario_costo,
                    COALESCE(SUM(stock_actual * precio_venta), 0) AS valor_inventario_venta
                FROM productos
                WHERE activo = 1
                """
            )
            inv_row = cursor.fetchone()
            inv_costo = int(inv_row["valor_inventario_costo"])
            inv_venta = int(inv_row["valor_inventario_venta"])

            cursor.execute(
                """
                SELECT
                    COALESCE(SUM(CASE WHEN m.tipo_movimiento = 'ENTRADA_COMPRA' THEN m.cantidad * p.precio_costo ELSE 0 END), 0) AS compras_periodo,
                    COALESCE(SUM(CASE WHEN m.tipo_movimiento = 'MERMA_VENCIMIENTO' THEN m.cantidad * p.precio_costo ELSE 0 END), 0) AS mermas_periodo
                FROM movimientos_inventario m
                JOIN productos p ON m.producto_id = p.id
                WHERE date(m.fecha_hora, 'localtime') BETWEEN date(?) AND date(?)
                """,
                (ini, fin),
            )
            mov_row = cursor.fetchone()

            return {
                "periodo": (periodo or "mensual").strip().lower(),
                "fecha_inicio": ini,
                "fecha_fin": fin,
                "etiqueta": etiqueta,
                "dias": dias,
                "total_ventas": total_ventas,
                "n_boletas": n_boletas,
                "ticket_promedio": ticket_promedio,
                "costo_mercaderia_vendida": costo_vendido,
                "utilidad_bruta": utilidad_bruta,
                "margen_pct": margen_pct,
                "por_metodo_pago": por_metodo_pago,
                "por_dia": por_dia,
                "por_categoria": por_categoria,
                "inversion": {
                    "valor_inventario_costo": inv_costo,
                    "valor_inventario_venta": inv_venta,
                    "ganancia_potencial": inv_venta - inv_costo,
                    "compras_periodo": int(mov_row["compras_periodo"]),
                    "mermas_periodo": int(mov_row["mermas_periodo"]),
                    "nota_compras": "Compras y mermas valorizadas usando el precio de costo actual de cada producto.",
                },
            }
        finally:
            conn.close()

    @staticmethod
    def historial_ventas_por_fecha(dias: int = 365) -> List[Dict[str, Any]]:
        """Retorna ventas agrupadas por fecha local para poblar el gráfico del Dashboard."""
        dias = max(1, min(int(dias or 365), 1825))
        inicio = (date.today() - timedelta(days=dias - 1)).isoformat()
        conn = get_db_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT
                    date(fecha_hora, 'localtime') AS fecha,
                    COALESCE(SUM(total), 0) AS total,
                    COUNT(*) AS transacciones
                FROM ventas
                WHERE estado = 'COMPLETADA'
                  AND date(fecha_hora, 'localtime') >= date(?)
                GROUP BY date(fecha_hora, 'localtime')
                ORDER BY fecha ASC
                """,
                (inicio,),
            )
            return [
                {
                    "fecha": r["fecha"],
                    "total": int(r["total"]),
                    "transacciones": int(r["transacciones"]),
                }
                for r in cursor.fetchall()
            ]
        finally:
            conn.close()
