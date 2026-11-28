/**
 * Control de Dashboard y visualización de métricas en tiempo real
 */
const DONUT_COLORS = ["#0A26FF", "#0A0B0E", "#60A5FA", "#9CA3AF", "#CBD5E1"];

async function cargarDashboard() {
  try {
    const [resumen, topProductos, bajoStock] = await Promise.all([
      API.getDashboard(),
      API.getMasVendidos(4),
      API.getBajoStock(),
    ]);

    renderKPIs(resumen);
    renderBodegaYFlujo(resumen);
    renderDonutTopProductos(topProductos);
    renderAlertasStock(bajoStock);
    renderSemanaActual();
  } catch (err) {
    console.error("Error cargando dashboard:", err);
  }
}

function renderKPIs(resumen) {
  const { inventario, ventas_hoy } = resumen;

  document.getElementById("kpi-transacciones").textContent =
    ventas_hoy.transacciones_hoy ?? 0;
  document.getElementById("kpi-productos").textContent =
    inventario.total_productos ?? 0;
  document.getElementById("kpi-unidades").textContent =
    `${inventario.total_unidades_bodega ?? 0} unidades en bodega`;

  document.getElementById("kpi-ventas-hoy").textContent = formatCLP(
    ventas_hoy.total_ventas_hoy
  );
  document.getElementById("kpi-utilidad-hoy").textContent =
    `Utilidad est.: ${formatCLP(ventas_hoy.utilidad_estimada_hoy)}`;

  document.getElementById("topbar-alert-count").textContent =
    inventario.productos_stock_bajo ?? 0;
}

function renderBodegaYFlujo(resumen) {
  const { inventario, ventas_hoy } = resumen;
  const costo = inventario.valor_inventario_costo || 0;
  const venta = inventario.valor_inventario_venta || 0;

  document.getElementById("bodega-costo").textContent = formatCLP(costo);
  document.getElementById("bodega-venta").textContent = formatCLP(venta);
  document.getElementById("bodega-margen").textContent = formatCLP(venta - costo);

  const efectivo = ventas_hoy.efectivo_hoy || 0;
  const mp = ventas_hoy.mercado_pago_hoy || 0;
  const total = efectivo + mp;

  document.getElementById("label-efectivo").textContent =
    `Efectivo Hoy: ${formatCLP(efectivo)}`;
  document.getElementById("label-mp").textContent =
    `Mercado Pago Hoy: ${formatCLP(mp)}`;

  const pctEfectivo = total > 0 ? Math.round((efectivo / total) * 100) : 50;
  const pctMp = total > 0 ? 100 - pctEfectivo : 50;

  document.getElementById("bar-efectivo").style.width = `${pctEfectivo}%`;
  document.getElementById("bar-mp").style.width = `${pctMp}%`;
}

function renderDonutTopProductos(productos) {
  const donut = document.getElementById("top-donut");
  const totalUnitsEl = document.getElementById("top-total-units");
  const legend = document.getElementById("top-legend");
  legend.textContent = "";

  if (!productos || productos.length === 0) {
    totalUnitsEl.textContent = "0";
    donut.style.background = "conic-gradient(#E5E7EB 0% 100%)";
    const li = document.createElement("li");
    li.className = "empty-state";
    li.textContent = "Sin ventas registradas aún";
    legend.appendChild(li);
    return;
  }

  const totalUnidades = productos.reduce((acc, p) => acc + (p.unidades_vendidas || 0), 0);
  totalUnitsEl.textContent = totalUnidades;

  let acumulado = 0;
  const segmentos = [];

  productos.forEach((prod, idx) => {
    const color = DONUT_COLORS[idx % DONUT_COLORS.length];
    const pct = totalUnidades > 0 ? (prod.unidades_vendidas / totalUnidades) * 100 : 0;
    const inicio = acumulado;
    acumulado += pct;
    segmentos.push(`${color} ${inicio.toFixed(1)}% ${acumulado.toFixed(1)}%`);

    const li = document.createElement("li");

    const left = document.createElement("div");
    left.className = "legend-left";

    const dot = document.createElement("span");
    dot.className = "legend-dot";
    dot.style.backgroundColor = color;

    const name = document.createElement("span");
    name.className = "legend-name";
    name.title = prod.nombre;
    name.textContent = prod.nombre;

    left.appendChild(dot);
    left.appendChild(name);

    const qty = document.createElement("strong");
    qty.textContent = `${prod.unidades_vendidas} u.`;

    li.appendChild(left);
    li.appendChild(qty);
    legend.appendChild(li);
  });

  donut.style.background = `conic-gradient(${segmentos.join(", ")})`;
}

function renderAlertasStock(productos) {
  const badge = document.getElementById("badge-stock-bajo");
  const list = document.getElementById("stock-alert-list");
  list.textContent = "";
  badge.textContent = `${productos.length} alertas`;

  if (!productos || productos.length === 0) {
    const empty = document.createElement("div");
    empty.className = "empty-state";
    empty.textContent = "Todo el inventario tiene stock saludable.";
    list.appendChild(empty);
    return;
  }

  productos.slice(0, 5).forEach((prod) => {
    const row = document.createElement("div");
    row.className = "stock-alert-row";

    const name = document.createElement("span");
    name.className = "stock-alert-name";
    name.title = prod.nombre;
    name.textContent = prod.nombre;

    const track = document.createElement("div");
    track.className = "mini-track";
    const fill = document.createElement("div");
    fill.className = "mini-fill";
    const ratio = prod.stock_minimo > 0 ? Math.min(100, (prod.stock_actual / prod.stock_minimo) * 100) : 0;
    fill.style.width = `${Math.max(10, ratio)}%`;
    track.appendChild(fill);

    const qty = document.createElement("span");
    qty.className = "stock-alert-qty";
    qty.textContent = `${prod.stock_actual} / ${prod.stock_minimo}`;

    row.appendChild(name);
    row.appendChild(track);
    row.appendChild(qty);
    list.appendChild(row);
  });
}

function renderSemanaActual() {
  const hoy = new Date();
  const meses = [
    "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
    "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"
  ];
  document.getElementById("current-month-label").textContent =
    `${meses[hoy.getMonth()]} ${hoy.getFullYear()}`;

  const diasSemana = ["Dom", "Lun", "Mar", "Mié", "Jue", "Vie", "Sáb"];
  const strip = document.getElementById("week-strip");
  strip.textContent = "";

  // Calcular lunes de la semana actual
  const diffLunes = hoy.getDay() === 0 ? -6 : 1 - hoy.getDay();
  const lunes = new Date(hoy);
  lunes.setDate(hoy.getDate() + diffLunes);

  for (let i = 0; i < 7; i++) {
    const d = new Date(lunes);
    d.setDate(lunes.getDate() + i);
    const esHoy = d.toDateString() === hoy.toDateString();

    const pill = document.createElement("div");
    pill.className = `day-pill${esHoy ? " today" : ""}`;

    const label = document.createElement("span");
    label.textContent = diasSemana[d.getDay()];

    const num = document.createElement("strong");
    num.textContent = d.getDate();

    pill.appendChild(label);
    pill.appendChild(num);
    strip.appendChild(pill);
  }
}
