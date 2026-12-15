/**
 * Módulo de Reportes Detallados (Semanal / Mensual / Semestral / Personalizado)
 * y exportación de informe gerencial PDF (Solo Administrador).
 */

const repState = {
  inicializado: false,
  periodo: "mensual",
  soloVendidos: false,
  ultimoProductos: [],
};

async function cargarReportes() {
  if (!repState.inicializado) {
    repInicializarEventos();
    repState.inicializado = true;
  }
  await repConsultarDatos();
}

function repInicializarEventos() {
  const selectPeriodo = document.getElementById("rep-periodo");
  const customWrap = document.getElementById("rep-custom-dates");
  const btnConsultar = document.getElementById("btn-rep-consultar");
  const btnPdf = document.getElementById("btn-rep-pdf");
  const chkVendidos = document.getElementById("rep-solo-vendidos");

  selectPeriodo.addEventListener("change", () => {
    repState.periodo = selectPeriodo.value;
    const esCustom = repState.periodo === "personalizado";
    customWrap.classList.toggle("hidden", !esCustom);
    if (!esCustom) {
      repConsultarDatos();
    }
  });

  btnConsultar.addEventListener("click", () => {
    repConsultarDatos();
  });

  chkVendidos.addEventListener("change", () => {
    repState.soloVendidos = chkVendidos.checked;
    repRenderTablaProductos(repState.ultimoProductos);
  });

  btnPdf.addEventListener("click", async () => {
    const { periodo, fechaInicio, fechaFin } = repObtenerFiltros();
    if (periodo === "personalizado" && (!fechaInicio || !fechaFin)) {
      mostrarToast("Selecciona fecha de inicio y fin antes de generar el PDF.", "error");
      return;
    }

    btnPdf.disabled = true;
    btnPdf.textContent = "Generando PDF...";
    try {
      if (window.pywebview && window.pywebview.api && window.pywebview.api.guardar_informe_pdf) {
        const ruta = await window.pywebview.api.guardar_informe_pdf(
          periodo,
          fechaInicio || null,
          fechaFin || null
        );
        if (ruta) {
          mostrarToast(`Informe PDF guardado en: ${ruta}`, "success");
        }
      } else {
        const params = new URLSearchParams({ periodo });
        if (periodo === "personalizado") {
          params.set("fecha_inicio", fechaInicio);
          params.set("fecha_fin", fechaFin);
        }
        const link = document.createElement("a");
        link.href = `/api/reportes/pdf?${params.toString()}`;
        link.download = `informe_${periodo}.pdf`;
        document.body.appendChild(link);
        link.click();
        link.remove();
        mostrarToast("Descargando informe PDF...", "success");
      }
    } catch (err) {
      mostrarToast(`Error generando PDF: ${err.message}`, "error");
    } finally {
      btnPdf.disabled = false;
      btnPdf.textContent = "Descargar Informe PDF";
    }
  });
}

function repObtenerFiltros() {
  const periodo = document.getElementById("rep-periodo").value;
  const fechaInicio = document.getElementById("rep-fecha-inicio").value;
  const fechaFin = document.getElementById("rep-fecha-fin").value;
  return { periodo, fechaInicio, fechaFin };
}

async function repConsultarDatos() {
  const { periodo, fechaInicio, fechaFin } = repObtenerFiltros();
  if (periodo === "personalizado" && (!fechaInicio || !fechaFin)) {
    mostrarToast("Ingresa ambas fechas para consultar un rango personalizado.", "info");
    return;
  }

  try {
    const [fin, prods] = await Promise.all([
      API.getReporteFinanciero(periodo, fechaInicio, fechaFin),
      API.getReporteProductos(periodo, fechaInicio, fechaFin),
    ]);

    repRenderResumen(fin);
    repState.ultimoProductos = prods.productos || [];
    repRenderTablaProductos(repState.ultimoProductos);
  } catch (err) {
    mostrarToast(`Error cargando reporte: ${err.message}`, "error");
  }
}

function repRenderResumen(fin) {
  document.getElementById("rep-rango-badge").textContent =
    `${fin.etiqueta} (${fin.fecha_inicio} a ${fin.fecha_fin})`;
  document.getElementById("rep-kpi-ventas").textContent = formatCLP(fin.total_ventas);
  document.getElementById("rep-kpi-boletas").textContent =
    `${fin.n_boletas} boleta(s) · Ticket prom. ${formatCLP(fin.ticket_promedio)}`;
  document.getElementById("rep-kpi-costo").textContent = formatCLP(fin.costo_mercaderia_vendida);
  document.getElementById("rep-kpi-utilidad").textContent = formatCLP(fin.utilidad_bruta);
  document.getElementById("rep-kpi-margen").textContent = `Margen bruto: ${fin.margen_pct}%`;

  const inv = fin.inversion || {};
  document.getElementById("rep-kpi-inv-costo").textContent = formatCLP(inv.valor_inventario_costo);
  document.getElementById("rep-kpi-inv-potencial").textContent =
    `Ganancia potencial: ${formatCLP(inv.ganancia_potencial)}`;
  document.getElementById("rep-kpi-compras").textContent = formatCLP(inv.compras_periodo);
  document.getElementById("rep-kpi-mermas").textContent =
    `Mermas período: ${formatCLP(inv.mermas_periodo)}`;
}

function repBadgeClass(rec) {
  if (rec === "INVERTIR MÁS") return "stock-badge rec-invertir";
  if (rec === "REDUCIR COMPRA") return "stock-badge rec-reducir";
  if (rec === "MANTENER") return "stock-badge ok";
  return "stock-badge rec-sinventas";
}

function repRenderTablaProductos(productos) {
  const tbody = document.getElementById("rep-productos-body");
  const badgeCount = document.getElementById("rep-prod-count");
  tbody.textContent = "";

  const lista = repState.soloVendidos
    ? productos.filter((p) => p.unidades_vendidas > 0)
    : productos;

  badgeCount.textContent = `${lista.length} producto(s)`;

  if (!lista || lista.length === 0) {
    const tr = document.createElement("tr");
    const td = document.createElement("td");
    td.colSpan = 9;
    td.className = "empty-state";
    td.textContent = "No hay datos de productos para el período seleccionado.";
    tr.appendChild(td);
    tbody.appendChild(tr);
    return;
  }

  lista.forEach((p) => {
    const tr = document.createElement("tr");

    const tdNombre = document.createElement("td");
    const nDiv = document.createElement("div");
    nDiv.className = "cart-prod-name";
    nDiv.textContent = p.nombre;
    const cSmall = document.createElement("small");
    cSmall.className = "cart-prod-code";
    cSmall.textContent = `${p.categoria} · ${p.codigo_barra}`;
    tdNombre.appendChild(nDiv);
    tdNombre.appendChild(cSmall);

    const tdUnid = document.createElement("td");
    tdUnid.style.fontWeight = "700";
    tdUnid.textContent = `${p.unidades_vendidas} u.`;

    const tdIng = document.createElement("td");
    tdIng.textContent = formatCLP(p.ingresos);

    const tdCosto = document.createElement("td");
    tdCosto.textContent = formatCLP(p.costo_total);

    const tdUtil = document.createElement("td");
    tdUtil.style.fontWeight = "700";
    tdUtil.textContent = formatCLP(p.utilidad);

    const tdMargen = document.createElement("td");
    tdMargen.textContent = `${p.margen_pct}%`;

    const tdProm = document.createElement("td");
    tdProm.textContent = `${p.promedio_diario}/día`;

    const tdStock = document.createElement("td");
    const cobTxt = p.dias_cobertura !== null ? ` (~${p.dias_cobertura}d)` : "";
    tdStock.textContent = `${p.stock_actual} u.${cobTxt}`;

    const tdRec = document.createElement("td");
    const spanRec = document.createElement("span");
    spanRec.className = repBadgeClass(p.recomendacion);
    spanRec.textContent = p.recomendacion;
    tdRec.appendChild(spanRec);

    tr.appendChild(tdNombre);
    tr.appendChild(tdUnid);
    tr.appendChild(tdIng);
    tr.appendChild(tdCosto);
    tr.appendChild(tdUtil);
    tr.appendChild(tdMargen);
    tr.appendChild(tdProm);
    tr.appendChild(tdStock);
    tr.appendChild(tdRec);
    tbody.appendChild(tr);
  });
}
