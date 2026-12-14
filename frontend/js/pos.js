/**
 * Módulo Punto de Venta (POS) para Minimarket Patty
 * Optimizado para lector de códigos de barras USB y pantalla/botones grandes.
 */

const posState = {
  carrito: [], // [{ id, codigo_barra, nombre, precio_venta, stock_actual, cantidad }]
  productosCatalogo: [],
  metodoPago: "EFECTIVO",
  ultimaVentaId: null,
  inicializado: false,
};

function mostrarToast(mensaje, tipo = "info") {
  const container = document.getElementById("toast-container");
  if (!container) return;

  const toast = document.createElement("div");
  toast.className = `toast toast-${tipo}`;
  toast.textContent = mensaje;
  container.appendChild(toast);

  setTimeout(() => {
    toast.classList.add("toast-hide");
    setTimeout(() => toast.remove(), 250);
  }, 3200);
}

async function cargarPOS() {
  if (!posState.inicializado) {
    inicializarEventosPOS();
    posState.inicializado = true;
  }

  try {
    const [productos, caja] = await Promise.all([
      API.buscarProductos(""),
      API.getCajaActiva().catch(() => ({ abierta: false })),
      typeof cargarConfigTicket === "function" ? cargarConfigTicket() : Promise.resolve(),
    ]);

    posState.productosCatalogo = productos;
    renderAccesoRapidoPOS(productos);

    const bannerCaja = document.getElementById("pos-caja-warning");
    if (bannerCaja) {
      bannerCaja.classList.toggle("hidden", Boolean(caja && caja.abierta));
    }
  } catch (err) {
    mostrarToast(`Error al cargar catálogo: ${err.message}`, "error");
  }

  enfocarEscaner();
}

function enfocarEscaner() {
  const input = document.getElementById("pos-barcode-input");
  if (input) {
    setTimeout(() => input.focus(), 80);
  }
}

function inicializarEventosPOS() {
  const inputScanner = document.getElementById("pos-barcode-input");
  const btnBuscar = document.getElementById("btn-pos-buscar");
  const btnLimpiar = document.getElementById("btn-pos-limpiar");
  const btnConfirmar = document.getElementById("btn-pos-confirmar");
  const inputPagado = document.getElementById("pos-monto-pagado");
  const btnCerrarTicket = document.getElementById("btn-cerrar-ticket");

  // Escaneo con Enter (pistola USB) o búsqueda manual
  inputScanner.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      procesarEntradaScanner(inputScanner.value);
    }
  });

  // Búsqueda en vivo con debounce (250ms) para mejor rendimiento en equipos modestos
  inputScanner.addEventListener(
    "input",
    debounce(() => {
      const term = inputScanner.value.trim().toLowerCase();
      if (!term) {
        renderAccesoRapidoPOS(posState.productosCatalogo);
        return;
      }
      const filtrados = posState.productosCatalogo.filter(
        (p) =>
          p.nombre.toLowerCase().includes(term) ||
          p.codigo_barra.toLowerCase().includes(term)
      );
      renderAccesoRapidoPOS(filtrados);
    }, 250)
  );

  btnBuscar.addEventListener("click", () => {
    procesarEntradaScanner(inputScanner.value);
  });

  // Botones de método de pago
  document.querySelectorAll(".pay-method-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      seleccionarMetodoPago(btn.dataset.method);
    });
  });

  // Cálculo de vuelto en tiempo real
  inputPagado.addEventListener("input", actualizarResumenCobro);

  // Botones de billetes rápidos
  document.querySelectorAll(".quick-cash-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const val = btn.dataset.amount;
      if (val === "exacto") {
        inputPagado.value = calcularTotalCarrito();
      } else {
        const actual = parseInt(inputPagado.value || "0", 10);
        inputPagado.value = actual + parseInt(val, 10);
      }
      actualizarResumenCobro();
    });
  });

  btnLimpiar.addEventListener("click", () => {
    posState.carrito = [];
    inputPagado.value = "";
    renderCarritoPOS();
    enfocarEscaner();
  });

  btnConfirmar.addEventListener("click", confirmarVentaPOS);

  btnCerrarTicket.addEventListener("click", () => {
    document.getElementById("pos-ticket-modal").classList.add("hidden");
    enfocarEscaner();
  });

  const btnImprimirTicket = document.getElementById("btn-imprimir-ticket");
  if (btnImprimirTicket) {
    btnImprimirTicket.addEventListener("click", () => {
      if (posState.ultimaVentaId && typeof imprimirTicket === "function") {
        imprimirTicket(posState.ultimaVentaId);
      }
    });
  }

  // Re-enfocar escáner al hacer clic en áreas vacías del POS
  const viewPos = document.getElementById("view-pos");
  if (viewPos) {
    viewPos.addEventListener("click", (e) => {
      const target = e.target;
      if (
        target.closest("input, select, textarea, button, a") ||
        !document.getElementById("pos-ticket-modal").classList.contains("hidden")
      ) {
        return;
      }
      enfocarEscaner();
    });
  }

  // Re-enfocar escáner cuando la ventana vuelve a tomar foco
  window.addEventListener("focus", () => {
    const posEl = document.getElementById("view-pos");
    const ticketModal = document.getElementById("pos-ticket-modal");
    if (
      posEl &&
      !posEl.classList.contains("hidden") &&
      ticketModal &&
      ticketModal.classList.contains("hidden")
    ) {
      enfocarEscaner();
    }
  });
}

async function procesarEntradaScanner(valorCrudo) {
  const codigo = valorCrudo.trim();
  const inputScanner = document.getElementById("pos-barcode-input");
  if (!codigo) return;

  try {
    // 1. Intentar coincidencia exacta por código de barras en backend
    const prod = await API.buscarPorCodigo(codigo);
    agregarAlCarrito(prod);
    inputScanner.value = "";
    renderAccesoRapidoPOS(posState.productosCatalogo);
    enfocarEscaner();
  } catch {
    // 2. Si no es código exacto, verificar si hay coincidencia única por nombre en caché local
    const term = codigo.toLowerCase();
    const matches = posState.productosCatalogo.filter(
      (p) =>
        p.nombre.toLowerCase().includes(term) ||
        p.codigo_barra.toLowerCase().includes(term)
    );

    if (matches.length === 1) {
      agregarAlCarrito(matches[0]);
      inputScanner.value = "";
      renderAccesoRapidoPOS(posState.productosCatalogo);
      enfocarEscaner();
    } else if (matches.length > 1) {
      renderAccesoRapidoPOS(matches);
      mostrarToast(`Se encontraron ${matches.length} productos. Selecciona uno abajo.`, "info");
    } else {
      if (typeof reproducirBeep === "function") reproducirBeep("error");
      mostrarToast(`No se encontró ningún producto con "${codigo}".`, "error");
      inputScanner.select();
    }
  }
}

function agregarAlCarrito(producto) {
  if (producto.stock_actual <= 0) {
    if (typeof reproducirBeep === "function") reproducirBeep("error");
    mostrarToast(`Sin stock disponible para "${producto.nombre}".`, "error");
    enfocarEscaner();
    return;
  }

  const existente = posState.carrito.find((item) => item.id === producto.id);
  if (existente) {
    if (existente.cantidad + 1 > producto.stock_actual) {
      if (typeof reproducirBeep === "function") reproducirBeep("error");
      mostrarToast(
        `Stock máximo alcanzado para "${producto.nombre}" (${producto.stock_actual} u.).`,
        "error"
      );
      enfocarEscaner();
      return;
    }
    existente.cantidad += 1;
  } else {
    posState.carrito.push({
      id: producto.id,
      codigo_barra: producto.codigo_barra,
      nombre: producto.nombre,
      precio_venta: producto.precio_venta,
      stock_actual: producto.stock_actual,
      cantidad: 1,
    });
  }

  if (typeof reproducirBeep === "function") reproducirBeep("ok");
  mostrarToast(`+1 ${producto.nombre}`, "success");
  renderCarritoPOS();
  enfocarEscaner();
}

function cambiarCantidadCarrito(productoId, delta) {
  const idx = posState.carrito.findIndex((i) => i.id === productoId);
  if (idx === -1) return;

  const item = posState.carrito[idx];
  const nuevaCantidad = item.cantidad + delta;

  if (nuevaCantidad <= 0) {
    posState.carrito.splice(idx, 1);
  } else if (nuevaCantidad > item.stock_actual) {
    mostrarToast(`Solo hay ${item.stock_actual} unidades en bodega.`, "error");
    return;
  } else {
    item.cantidad = nuevaCantidad;
  }

  renderCarritoPOS();
  enfocarEscaner();
}

function calcularTotalCarrito() {
  return posState.carrito.reduce(
    (sum, item) => sum + item.precio_venta * item.cantidad,
    0
  );
}

function renderAccesoRapidoPOS(productos) {
  const grid = document.getElementById("pos-quick-grid");
  grid.textContent = "";

  if (!productos || productos.length === 0) {
    const empty = document.createElement("div");
    empty.className = "empty-state";
    empty.textContent = "No hay productos que coincidan con la búsqueda.";
    grid.appendChild(empty);
    return;
  }

  productos.slice(0, 8).forEach((prod) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = `quick-prod-card${prod.stock_actual <= 0 ? " out-of-stock" : ""}`;
    btn.disabled = prod.stock_actual <= 0;

    const name = document.createElement("span");
    name.className = "quick-prod-name";
    name.textContent = prod.nombre;

    const meta = document.createElement("div");
    meta.className = "quick-prod-meta";

    const price = document.createElement("strong");
    price.textContent = formatCLP(prod.precio_venta);

    const stock = document.createElement("small");
    stock.textContent = `Stock: ${prod.stock_actual}`;

    meta.appendChild(price);
    meta.appendChild(stock);
    btn.appendChild(name);
    btn.appendChild(meta);

    btn.addEventListener("click", () => {
      agregarAlCarrito(prod);
      enfocarEscaner();
    });

    grid.appendChild(btn);
  });
}

function renderCarritoPOS() {
  const tbody = document.getElementById("pos-cart-body");
  const emptyBox = document.getElementById("pos-cart-empty");
  const tableWrap = document.getElementById("pos-cart-table-wrap");
  tbody.textContent = "";

  if (posState.carrito.length === 0) {
    emptyBox.classList.remove("hidden");
    tableWrap.classList.add("hidden");
  } else {
    emptyBox.classList.add("hidden");
    tableWrap.classList.remove("hidden");

    posState.carrito.forEach((item) => {
      const tr = document.createElement("tr");

      // Producto
      const tdProd = document.createElement("td");
      const title = document.createElement("div");
      title.className = "cart-prod-name";
      title.textContent = item.nombre;
      const code = document.createElement("small");
      code.className = "cart-prod-code";
      code.textContent = item.codigo_barra;
      tdProd.appendChild(title);
      tdProd.appendChild(code);

      // Precio unitario
      const tdPrecio = document.createElement("td");
      tdPrecio.textContent = formatCLP(item.precio_venta);

      // Controles cantidad
      const tdQty = document.createElement("td");
      const qtyBox = document.createElement("div");
      qtyBox.className = "qty-controls";

      const btnMenos = document.createElement("button");
      btnMenos.type = "button";
      btnMenos.className = "btn-qty";
      btnMenos.textContent = "−";
      btnMenos.addEventListener("click", () => cambiarCantidadCarrito(item.id, -1));

      const spanQty = document.createElement("span");
      spanQty.className = "qty-val";
      spanQty.textContent = item.cantidad;

      const btnMas = document.createElement("button");
      btnMas.type = "button";
      btnMas.className = "btn-qty";
      btnMas.textContent = "+";
      btnMas.addEventListener("click", () => cambiarCantidadCarrito(item.id, 1));

      qtyBox.appendChild(btnMenos);
      qtyBox.appendChild(spanQty);
      qtyBox.appendChild(btnMas);
      tdQty.appendChild(qtyBox);

      // Subtotal
      const tdSub = document.createElement("td");
      tdSub.className = "cart-subtotal";
      tdSub.textContent = formatCLP(item.precio_venta * item.cantidad);

      // Quitar
      const tdDel = document.createElement("td");
      const btnDel = document.createElement("button");
      btnDel.type = "button";
      btnDel.className = "btn-remove-item";
      btnDel.textContent = "×";
      btnDel.title = "Quitar producto";
      btnDel.addEventListener("click", () => cambiarCantidadCarrito(item.id, -item.cantidad));
      tdDel.appendChild(btnDel);

      tr.appendChild(tdProd);
      tr.appendChild(tdPrecio);
      tr.appendChild(tdQty);
      tr.appendChild(tdSub);
      tr.appendChild(tdDel);
      tbody.appendChild(tr);
    });
  }

  actualizarResumenCobro();
}

function seleccionarMetodoPago(metodo) {
  posState.metodoPago = metodo;
  document.querySelectorAll(".pay-method-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.method === metodo);
  });

  const efectivoBox = document.getElementById("pos-efectivo-box");
  const mpNote = document.getElementById("pos-mp-note");

  if (metodo === "EFECTIVO") {
    efectivoBox.classList.remove("hidden");
    mpNote.classList.add("hidden");
  } else {
    efectivoBox.classList.add("hidden");
    mpNote.classList.remove("hidden");
  }

  actualizarResumenCobro();
}

function actualizarResumenCobro() {
  const total = calcularTotalCarrito();
  const totalItems = posState.carrito.reduce((sum, i) => sum + i.cantidad, 0);

  document.getElementById("pos-total-display").textContent = formatCLP(total);
  document.getElementById("pos-items-count").textContent = `${totalItems} producto(s)`;

  const inputPagado = document.getElementById("pos-monto-pagado");
  const vueltoEl = document.getElementById("pos-vuelto-display");

  if (posState.metodoPago === "EFECTIVO") {
    const pagado = parseInt(inputPagado.value || "0", 10);
    if (pagado > 0 && pagado >= total) {
      vueltoEl.textContent = formatCLP(pagado - total);
      vueltoEl.classList.remove("vuelto-faltante");
    } else if (pagado > 0 && pagado < total) {
      vueltoEl.textContent = `Faltan ${formatCLP(total - pagado)}`;
      vueltoEl.classList.add("vuelto-faltante");
    } else {
      vueltoEl.textContent = "$0";
      vueltoEl.classList.remove("vuelto-faltante");
    }
  }
}

async function confirmarVentaPOS() {
  if (posState.carrito.length === 0) {
    mostrarToast("Agrega al menos un producto antes de cobrar.", "error");
    enfocarEscaner();
    return;
  }

  const total = calcularTotalCarrito();
  const inputPagado = document.getElementById("pos-monto-pagado");
  let montoPagado = total;

  if (posState.metodoPago === "EFECTIVO") {
    const ingresado = parseInt(inputPagado.value || "0", 10);
    if (ingresado > 0) {
      if (ingresado < total) {
        mostrarToast("El monto recibido es menor al total a pagar.", "error");
        inputPagado.focus();
        return;
      }
      montoPagado = ingresado;
    }
  }

  const btnConfirmar = document.getElementById("btn-pos-confirmar");
  btnConfirmar.disabled = true;
  btnConfirmar.textContent = "Procesando...";

  try {
    const payload = {
      items: posState.carrito.map((i) => ({
        producto_id: i.id,
        cantidad: i.cantidad,
      })),
      metodo_pago: posState.metodoPago,
      monto_pagado: montoPagado,
    };

    const resp = await API.registrarVenta(payload);
    const venta = resp.venta;

    // Limpiar carrito y recargar catálogo para actualizar stocks
    posState.carrito = [];
    inputPagado.value = "";
    renderCarritoPOS();
    mostrarTicketVenta(venta);
    mostrarToast(`Venta ${venta.codigo_boleta} registrada con éxito.`, "success");

    const productosActualizados = await API.buscarProductos("");
    posState.productosCatalogo = productosActualizados;
    renderAccesoRapidoPOS(productosActualizados);
  } catch (err) {
    mostrarToast(err.message, "error");
  } finally {
    btnConfirmar.disabled = false;
    btnConfirmar.textContent = "CONFIRMAR VENTA";
  }
}

function mostrarTicketVenta(venta) {
  posState.ultimaVentaId = venta.id;
  document.getElementById("ticket-codigo").textContent = venta.codigo_boleta;
  document.getElementById("ticket-metodo").textContent = venta.metodo_pago.replace("_", " ");
  document.getElementById("ticket-total").textContent = formatCLP(venta.total);
  document.getElementById("ticket-pagado").textContent = formatCLP(venta.monto_pagado);
  document.getElementById("ticket-vuelto").textContent = formatCLP(venta.vuelto);

  const lista = document.getElementById("ticket-items-list");
  lista.textContent = "";
  (venta.detalles || []).forEach((det) => {
    const li = document.createElement("li");
    const desc = document.createElement("span");
    desc.textContent = `${det.cantidad}x ${det.producto_nombre}`;
    const sub = document.createElement("strong");
    sub.textContent = formatCLP(det.subtotal);
    li.appendChild(desc);
    li.appendChild(sub);
    lista.appendChild(li);
  });

  document.getElementById("pos-ticket-modal").classList.remove("hidden");

  if (
    window.ticketConfig &&
    window.ticketConfig.ticket_auto_imprimir &&
    typeof imprimirTicket === "function"
  ) {
    imprimirTicket(venta.id);
  }
}
