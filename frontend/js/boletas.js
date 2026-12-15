/**
 * Módulo de Revisión y Eliminación de Boletas Emitidas (Solo Administrador / Dueña).
 * Permite inspeccionar el detalle de cada boleta, reimprimirla o eliminarla
 * (por ejemplo boletas de prueba) devolviendo el stock a bodega.
 */

const bolState = {
  inicializado: false,
  boletas: [],
  ventaDetalleActual: null,
  ventaEliminarActual: null,
  onEliminadaCallback: null,
};

function _bolAsegurarEventosModales() {
  if (bolState.modalesListos) return;
  bolState.modalesListos = true;

  const modalDet = document.getElementById("modal-detalle-boleta");
  const btnCerrarDet = document.getElementById("btn-cerrar-detalle-boleta");
  const btnReimpDet = document.getElementById("btn-reimprimir-detalle-boleta");
  const btnElimDet = document.getElementById("btn-eliminar-desde-detalle");

  if (btnCerrarDet) {
    btnCerrarDet.addEventListener("click", () => modalDet.classList.add("hidden"));
  }
  if (btnReimpDet) {
    btnReimpDet.addEventListener("click", () => {
      if (bolState.ventaDetalleActual && typeof imprimirTicket === "function") {
        imprimirTicket(bolState.ventaDetalleActual.id);
      }
    });
  }
  if (btnElimDet) {
    btnElimDet.addEventListener("click", () => {
      const v = bolState.ventaDetalleActual;
      if (!v) return;
      modalDet.classList.add("hidden");
      bolAbrirModalEliminar(v);
    });
  }

  const modalElim = document.getElementById("modal-eliminar-boleta");
  const btnCancelarElim = document.getElementById("btn-cancelar-eliminar-boleta");
  const formElim = document.getElementById("form-eliminar-boleta");

  if (btnCancelarElim) {
    btnCancelarElim.addEventListener("click", () => modalElim.classList.add("hidden"));
  }
  if (formElim) {
    formElim.addEventListener("submit", async (e) => {
      e.preventDefault();
      const v = bolState.ventaEliminarActual;
      if (!v) return;
      const devolverStock = document.getElementById("bol-devolver-stock").checked;
      const btnConfirm = document.getElementById("btn-confirmar-eliminar-boleta");
      btnConfirm.disabled = true;
      btnConfirm.textContent = "Eliminando...";
      try {
        const res = await API.eliminarVenta(v.id, devolverStock);
        modalElim.classList.add("hidden");
        mostrarToast(res.mensaje || `Boleta ${v.codigo_boleta} eliminada.`, "success");

        if (typeof bolState.onEliminadaCallback === "function") {
          bolState.onEliminadaCallback();
        } else if (!document.getElementById("view-boletas").classList.contains("hidden")) {
          await bolConsultarBoletas();
        }
        // Si el gráfico del dashboard está cargado, refrescar su caché
        if (typeof window.recargarGraficoDashboard === "function") {
          window.recargarGraficoDashboard();
        }
      } catch (err) {
        mostrarToast(err.message, "error");
      } finally {
        btnConfirm.disabled = false;
        btnConfirm.textContent = "Eliminar Boleta";
      }
    });
  }
}

async function cargarBoletas() {
  _bolAsegurarEventosModales();
  if (!bolState.inicializado) {
    bolInicializarFiltros();
    bolState.inicializado = true;
  }
  await bolConsultarBoletas();
}

function bolInicializarFiltros() {
  const inputSearch = document.getElementById("bol-search");
  const selectMetodo = document.getElementById("bol-filter-metodo");
  const inputIni = document.getElementById("bol-fecha-inicio");
  const inputFin = document.getElementById("bol-fecha-fin");
  const btnLimpiar = document.getElementById("btn-bol-limpiar");

  inputSearch.addEventListener("input", debounce(() => bolConsultarBoletas(), 250));
  selectMetodo.addEventListener("change", () => bolConsultarBoletas());
  inputIni.addEventListener("change", () => bolConsultarBoletas());
  inputFin.addEventListener("change", () => bolConsultarBoletas());

  btnLimpiar.addEventListener("click", () => {
    inputSearch.value = "";
    selectMetodo.value = "";
    inputIni.value = "";
    inputFin.value = "";
    bolConsultarBoletas();
  });
}

async function bolConsultarBoletas() {
  const busqueda = document.getElementById("bol-search")?.value.trim() || "";
  const metodoPago = document.getElementById("bol-filter-metodo")?.value || "";
  const fechaInicio = document.getElementById("bol-fecha-inicio")?.value || "";
  const fechaFin = document.getElementById("bol-fecha-fin")?.value || "";

  try {
    const lista = await API.buscarVentas({
      limite: 100,
      offset: 0,
      busqueda,
      fechaInicio,
      fechaFin,
      metodoPago,
    });
    bolState.boletas = lista || [];
    bolRenderTabla(bolState.boletas);
  } catch (err) {
    mostrarToast(`Error cargando boletas: ${err.message}`, "error");
  }
}

function bolRenderTabla(boletas) {
  const tbody = document.getElementById("bol-table-body");
  const badge = document.getElementById("bol-count-badge");
  if (!tbody) return;
  tbody.textContent = "";
  if (badge) badge.textContent = `${boletas.length} boleta(s)`;

  if (!boletas || boletas.length === 0) {
    const tr = document.createElement("tr");
    const td = document.createElement("td");
    td.colSpan = 6;
    td.className = "empty-state";
    td.textContent = "No hay boletas registradas con los filtros seleccionados.";
    tr.appendChild(td);
    tbody.appendChild(tr);
    return;
  }

  boletas.forEach((v) => {
    const tr = document.createElement("tr");

    const tdCod = document.createElement("td");
    tdCod.className = "mono-code";
    tdCod.textContent = v.codigo_boleta || `#${v.id}`;

    const tdFecha = document.createElement("td");
    tdFecha.textContent = v.fecha_hora || "-";

    const tdCajero = document.createElement("td");
    tdCajero.textContent = v.usuario_nombre || "-";

    const tdMetodo = document.createElement("td");
    tdMetodo.textContent = (v.metodo_pago || "").replace(/_/g, " ");

    const tdTotal = document.createElement("td");
    tdTotal.style.fontWeight = "700";
    tdTotal.textContent = formatCLP(v.total);

    const tdAcc = document.createElement("td");
    const accBox = document.createElement("div");
    accBox.className = "table-actions";

    const btnVer = document.createElement("button");
    btnVer.type = "button";
    btnVer.className = "btn-sm";
    btnVer.textContent = "Revisar";
    btnVer.addEventListener("click", () => bolVerDetalle(v.id, () => bolConsultarBoletas()));

    const btnReimp = document.createElement("button");
    btnReimp.type = "button";
    btnReimp.className = "btn-sm btn-sm-blue";
    btnReimp.textContent = "Reimprimir";
    btnReimp.addEventListener("click", () => {
      if (typeof imprimirTicket === "function") imprimirTicket(v.id);
    });

    const btnElim = document.createElement("button");
    btnElim.type = "button";
    btnElim.className = "btn-sm btn-sm-danger";
    btnElim.textContent = "Eliminar";
    btnElim.addEventListener("click", () => bolAbrirModalEliminar(v, () => bolConsultarBoletas()));

    accBox.appendChild(btnVer);
    accBox.appendChild(btnReimp);
    accBox.appendChild(btnElim);
    tdAcc.appendChild(accBox);

    tr.appendChild(tdCod);
    tr.appendChild(tdFecha);
    tr.appendChild(tdCajero);
    tr.appendChild(tdMetodo);
    tr.appendChild(tdTotal);
    tr.appendChild(tdAcc);
    tbody.appendChild(tr);
  });
}

async function bolVerDetalle(ventaId, onEliminada = null) {
  _bolAsegurarEventosModales();
  try {
    const venta = await API.getDetalleVenta(ventaId);
    bolState.ventaDetalleActual = venta;
    bolState.onEliminadaCallback = onEliminada;

    document.getElementById("bol-det-codigo").textContent = venta.codigo_boleta;
    document.getElementById("bol-det-meta").textContent =
      `Fecha: ${venta.fecha_hora || "-"} · Cajero: ${venta.usuario_nombre || "-"}`;
    document.getElementById("bol-det-metodo").textContent = (venta.metodo_pago || "").replace(/_/g, " ");
    document.getElementById("bol-det-total").textContent = formatCLP(venta.total);
    document.getElementById("bol-det-pagado").textContent = formatCLP(venta.monto_pagado);
    document.getElementById("bol-det-vuelto").textContent = formatCLP(venta.vuelto);

    const tbody = document.getElementById("bol-det-items-body");
    tbody.textContent = "";
    (venta.detalles || []).forEach((d) => {
      const tr = document.createElement("tr");

      const tdProd = document.createElement("td");
      tdProd.textContent = d.producto_nombre || `Producto #${d.producto_id}`;

      const tdCant = document.createElement("td");
      tdCant.textContent = `${d.cantidad}`;

      const tdUnit = document.createElement("td");
      tdUnit.textContent = formatCLP(d.precio_unitario);

      const tdSub = document.createElement("td");
      tdSub.style.fontWeight = "700";
      tdSub.textContent = formatCLP(d.subtotal);

      tr.appendChild(tdProd);
      tr.appendChild(tdCant);
      tr.appendChild(tdUnit);
      tr.appendChild(tdSub);
      tbody.appendChild(tr);
    });

    const esAdmin = window.usuarioActual && window.usuarioActual.rol === "ADMINISTRADOR";
    const btnElimDet = document.getElementById("btn-eliminar-desde-detalle");
    if (btnElimDet) btnElimDet.classList.toggle("hidden", !esAdmin);

    document.getElementById("modal-detalle-boleta").classList.remove("hidden");
  } catch (err) {
    mostrarToast(`No se pudo cargar el detalle de la boleta: ${err.message}`, "error");
  }
}

function bolAbrirModalEliminar(venta, onEliminada = null) {
  _bolAsegurarEventosModales();
  bolState.ventaEliminarActual = venta;
  bolState.onEliminadaCallback = onEliminada;

  document.getElementById("bol-elim-resumen").textContent =
    `Boleta ${venta.codigo_boleta} por ${formatCLP(venta.total)} (${venta.fecha_hora || "hoy"}).`;
  document.getElementById("bol-devolver-stock").checked = true;
  document.getElementById("modal-eliminar-boleta").classList.remove("hidden");
}
