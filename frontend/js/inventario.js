/**
 * Módulo de Inventario, Catálogo y Bodega para Minimarket Patty
 */

const invState = {
  productos: [],
  categorias: [],
  inicializado: false,
};

async function cargarInventario() {
  if (!invState.inicializado) {
    inicializarEventosInventario();
    invState.inicializado = true;
  }

  try {
    const [productos, categorias, movimientos] = await Promise.all([
      API.buscarProductos(""),
      API.getCategorias(),
      API.getMovimientosInventario(12),
    ]);

    invState.productos = productos;
    invState.categorias = categorias;

    poblarSelectCategorias(categorias);
    aplicarFiltrosInventario();
    renderMovimientosInventario(movimientos);
  } catch (err) {
    mostrarToast(`Error cargando inventario: ${err.message}`, "error");
  }
}

function inicializarEventosInventario() {
  document.getElementById("inv-search").addEventListener("input", debounce(aplicarFiltrosInventario, 250));
  document.getElementById("inv-filter-cat").addEventListener("change", aplicarFiltrosInventario);
  document.getElementById("inv-only-low").addEventListener("change", aplicarFiltrosInventario);

  // Escaneo rápido de código de barras en inventario (entrada de mercadería / alta)
  const scanInput = document.getElementById("inv-scan-input");
  if (scanInput) {
    scanInput.addEventListener("keydown", async (e) => {
      if (e.key !== "Enter") return;
      e.preventDefault();
      const codigo = scanInput.value.trim();
      if (!codigo) return;
      scanInput.value = "";
      try {
        const prod = await API.buscarPorCodigo(codigo);
        if (typeof reproducirBeep === "function") reproducirBeep("ok");
        abrirModalAjuste(prod, "ENTRADA_COMPRA");
      } catch {
        if (typeof reproducirBeep === "function") reproducirBeep("error");
        mostrarToast(`Código "${codigo}" no existe. Completa el alta del producto.`, "info");
        abrirModalProducto(null);
        document.getElementById("prod-codigo").value = codigo;
        setTimeout(() => document.getElementById("prod-nombre").focus(), 60);
      }
    });
  }

  document.getElementById("btn-nuevo-producto").addEventListener("click", () => {
    abrirModalProducto(null);
  });

  document.getElementById("btn-cancelar-producto").addEventListener("click", () => {
    document.getElementById("modal-producto").classList.add("hidden");
  });

  document.getElementById("form-producto").addEventListener("submit", guardarProductoSubmit);

  // Vista previa de margen al escribir costos/precios
  const costoInput = document.getElementById("prod-costo");
  const ventaInput = document.getElementById("prod-venta");
  [costoInput, ventaInput].forEach((el) => {
    el.addEventListener("input", actualizarPreviewMargen);
  });

  // Modal de Ajuste de Stock
  document.getElementById("btn-cancelar-ajuste").addEventListener("click", () => {
    document.getElementById("modal-ajuste").classList.add("hidden");
  });
  document.getElementById("form-ajuste").addEventListener("submit", guardarAjusteSubmit);
}

function poblarSelectCategorias(categorias) {
  const filterSelect = document.getElementById("inv-filter-cat");
  const modalSelect = document.getElementById("prod-categoria");

  const prevFilter = filterSelect.value;
  filterSelect.textContent = "";
  const optAll = document.createElement("option");
  optAll.value = "";
  optAll.textContent = "Todas las categorías";
  filterSelect.appendChild(optAll);

  modalSelect.textContent = "";
  categorias.forEach((cat) => {
    const o1 = document.createElement("option");
    o1.value = cat.id;
    o1.textContent = cat.nombre;
    filterSelect.appendChild(o1);

    const o2 = document.createElement("option");
    o2.value = cat.id;
    o2.textContent = cat.nombre;
    modalSelect.appendChild(o2);
  });

  filterSelect.value = prevFilter;
}

function aplicarFiltrosInventario() {
  const term = document.getElementById("inv-search").value.trim().toLowerCase();
  const catId = document.getElementById("inv-filter-cat").value;
  const soloBajo = document.getElementById("inv-only-low").checked;

  const filtrados = invState.productos.filter((p) => {
    const matchTerm =
      !term ||
      p.nombre.toLowerCase().includes(term) ||
      p.codigo_barra.toLowerCase().includes(term);
    const matchCat = !catId || String(p.categoria_id) === catId;
    const matchLow = !soloBajo || p.stock_bajo;
    return matchTerm && matchCat && matchLow;
  });

  renderTablaInventario(filtrados);
}

function renderTablaInventario(productos) {
  const tbody = document.getElementById("inv-table-body");
  const countBadge = document.getElementById("inv-count-badge");
  tbody.textContent = "";
  countBadge.textContent = `${productos.length} productos`;

  if (productos.length === 0) {
    const tr = document.createElement("tr");
    const td = document.createElement("td");
    td.colSpan = 7;
    td.className = "empty-state";
    td.style.textAlign = "center";
    td.textContent = "No se encontraron productos con los filtros aplicados.";
    tr.appendChild(td);
    tbody.appendChild(tr);
    return;
  }

  productos.forEach((p) => {
    const tr = document.createElement("tr");

    // Código
    const tdCode = document.createElement("td");
    tdCode.className = "mono-code";
    tdCode.textContent = p.codigo_barra;

    // Nombre
    const tdName = document.createElement("td");
    const nStrong = document.createElement("div");
    nStrong.className = "cart-prod-name";
    nStrong.textContent = p.nombre;
    const nCat = document.createElement("small");
    nCat.className = "cart-prod-code";
    nCat.textContent = p.categoria_nombre || "General";
    tdName.appendChild(nStrong);
    tdName.appendChild(nCat);

    // Costo
    const tdCosto = document.createElement("td");
    tdCosto.textContent = formatCLP(p.precio_costo);

    // Venta
    const tdVenta = document.createElement("td");
    tdVenta.style.fontWeight = "700";
    tdVenta.textContent = formatCLP(p.precio_venta);

    // Margen
    const tdMargen = document.createElement("td");
    tdMargen.textContent = `${formatCLP(p.margen_ganancia)} (${p.porcentaje_margen}%)`;

    // Stock badge
    const tdStock = document.createElement("td");
    const badge = document.createElement("span");
    badge.className = `stock-badge ${p.stock_bajo ? "low" : "ok"}`;
    badge.textContent = `${p.stock_actual} u.`;
    badge.title = `Stock mínimo: ${p.stock_minimo}`;
    tdStock.appendChild(badge);

    // Acciones
    const tdAcc = document.createElement("td");
    const accBox = document.createElement("div");
    accBox.className = "table-actions";

    const btnAjustar = document.createElement("button");
    btnAjustar.type = "button";
    btnAjustar.className = "btn-sm btn-sm-blue";
    btnAjustar.textContent = "Stock";
    btnAjustar.addEventListener("click", () => abrirModalAjuste(p));

    const btnEditar = document.createElement("button");
    btnEditar.type = "button";
    btnEditar.className = "btn-sm";
    btnEditar.textContent = "Editar";
    btnEditar.addEventListener("click", () => abrirModalProducto(p));

    const btnEliminar = document.createElement("button");
    btnEliminar.type = "button";
    btnEliminar.className = "btn-sm btn-sm-red";
    btnEliminar.textContent = "Quitar";
    btnEliminar.addEventListener("click", () => desactivarProductoConfirm(p));

    accBox.appendChild(btnAjustar);
    accBox.appendChild(btnEditar);
    accBox.appendChild(btnEliminar);
    tdAcc.appendChild(accBox);

    tr.appendChild(tdCode);
    tr.appendChild(tdName);
    tr.appendChild(tdCosto);
    tr.appendChild(tdVenta);
    tr.appendChild(tdMargen);
    tr.appendChild(tdStock);
    tr.appendChild(tdAcc);
    tbody.appendChild(tr);
  });
}

function abrirModalProducto(prod) {
  const form = document.getElementById("form-producto");
  form.reset();

  document.getElementById("prod-id").value = prod ? prod.id : "";
  document.getElementById("modal-producto-title").textContent = prod
    ? "Editar Producto"
    : "Nuevo Producto";

  const stockInicialWrap = document.getElementById("prod-stock-inicial-wrap");
  if (prod) {
    document.getElementById("prod-codigo").value = prod.codigo_barra;
    document.getElementById("prod-nombre").value = prod.nombre;
    document.getElementById("prod-categoria").value = prod.categoria_id;
    document.getElementById("prod-costo").value = prod.precio_costo;
    document.getElementById("prod-venta").value = prod.precio_venta;
    document.getElementById("prod-stock-min").value = prod.stock_minimo;
    document.getElementById("prod-unidad").value = prod.unidad_medida || "UNIDAD";
    stockInicialWrap.classList.add("hidden");
  } else {
    document.getElementById("prod-stock-min").value = 5;
    document.getElementById("prod-stock-inicial").value = 0;
    stockInicialWrap.classList.remove("hidden");
  }

  actualizarPreviewMargen();
  document.getElementById("modal-producto").classList.remove("hidden");
}

function actualizarPreviewMargen() {
  const costo = parseInt(document.getElementById("prod-costo").value || "0", 10);
  const venta = parseInt(document.getElementById("prod-venta").value || "0", 10);
  const ganancia = venta - costo;
  const pct = costo > 0 ? Math.round((ganancia / costo) * 100) : 0;
  document.getElementById("prod-margen-preview").textContent =
    `Margen unitario: ${formatCLP(ganancia)} (${pct}%)`;
}

async function guardarProductoSubmit(e) {
  e.preventDefault();
  const id = document.getElementById("prod-id").value;
  const payload = {
    codigo_barra: document.getElementById("prod-codigo").value.trim(),
    nombre: document.getElementById("prod-nombre").value.trim(),
    categoria_id: parseInt(document.getElementById("prod-categoria").value, 10),
    precio_costo: parseInt(document.getElementById("prod-costo").value, 10),
    precio_venta: parseInt(document.getElementById("prod-venta").value, 10),
    stock_minimo: parseInt(document.getElementById("prod-stock-min").value || "5", 10),
    unidad_medida: document.getElementById("prod-unidad").value,
  };

  if (!id) {
    payload.stock_actual = parseInt(
      document.getElementById("prod-stock-inicial").value || "0",
      10
    );
  }

  try {
    if (id) {
      await API.actualizarProducto(id, payload);
      mostrarToast("Producto actualizado correctamente.", "success");
    } else {
      await API.crearProducto(payload);
      mostrarToast("Producto agregado al catálogo.", "success");
    }
    document.getElementById("modal-producto").classList.add("hidden");
    cargarInventario();
  } catch (err) {
    mostrarToast(err.message, "error");
  }
}

async function desactivarProductoConfirm(prod) {
  if (!window.confirm(`¿Deseas quitar "${prod.nombre}" del catálogo activo?`)) return;
  try {
    await API.desactivarProducto(prod.id);
    mostrarToast(`"${prod.nombre}" desactivado.`, "info");
    cargarInventario();
  } catch (err) {
    mostrarToast(err.message, "error");
  }
}

function abrirModalAjuste(prod, tipoPredeterminado = null) {
  document.getElementById("form-ajuste").reset();
  document.getElementById("ajuste-prod-id").value = prod.id;
  document.getElementById("ajuste-prod-nombre").textContent =
    `${prod.nombre} (Stock actual: ${prod.stock_actual} u.)`;
  if (tipoPredeterminado) {
    document.getElementById("ajuste-tipo").value = tipoPredeterminado;
  }
  document.getElementById("modal-ajuste").classList.remove("hidden");
  setTimeout(() => document.getElementById("ajuste-cantidad").focus(), 60);
}

async function guardarAjusteSubmit(e) {
  e.preventDefault();
  const payload = {
    producto_id: parseInt(document.getElementById("ajuste-prod-id").value, 10),
    tipo_movimiento: document.getElementById("ajuste-tipo").value,
    cantidad: parseInt(document.getElementById("ajuste-cantidad").value, 10),
    motivo: document.getElementById("ajuste-motivo").value.trim(),
  };

  try {
    await API.registrarAjusteInventario(payload);
    mostrarToast("Stock actualizado en bodega.", "success");
    document.getElementById("modal-ajuste").classList.add("hidden");
    cargarInventario();
  } catch (err) {
    mostrarToast(err.message, "error");
  }
}

function renderMovimientosInventario(movimientos) {
  const tbody = document.getElementById("inv-movs-body");
  tbody.textContent = "";

  if (!movimientos || movimientos.length === 0) {
    const tr = document.createElement("tr");
    const td = document.createElement("td");
    td.colSpan = 5;
    td.className = "empty-state";
    td.textContent = "Sin movimientos registrados recientemente.";
    tr.appendChild(td);
    tbody.appendChild(tr);
    return;
  }

  movimientos.forEach((m) => {
    const tr = document.createElement("tr");

    const tdFecha = document.createElement("td");
    tdFecha.textContent = m.fecha_hora || "-";

    const tdProd = document.createElement("td");
    tdProd.textContent = m.producto_nombre;

    const tdTipo = document.createElement("td");
    const badge = document.createElement("span");
    const esEntrada = m.tipo_movimiento === "ENTRADA_COMPRA" || m.tipo_movimiento === "AJUSTE_POSITIVO";
    badge.className = `stock-badge ${esEntrada ? "ok" : "low"}`;
    badge.textContent = m.tipo_movimiento.replace("_", " ");
    tdTipo.appendChild(badge);

    const tdCambio = document.createElement("td");
    tdCambio.textContent = `${m.stock_anterior} → ${m.stock_nuevo}`;

    const tdMotivo = document.createElement("td");
    tdMotivo.textContent = m.motivo || "-";

    tr.appendChild(tdFecha);
    tr.appendChild(tdProd);
    tr.appendChild(tdTipo);
    tr.appendChild(tdCambio);
    tr.appendChild(tdMotivo);
    tbody.appendChild(tr);
  });
}
