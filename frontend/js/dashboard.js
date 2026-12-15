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
    if (typeof window.recargarGraficoDashboard === "function") {
      await window.recargarGraficoDashboard();
    }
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

// === Cuadrados Originales de Días + Gráfico Derecha + Pop-up con 2 Recuadros Dinámicos ===
(function initSalesAnalyticsWidget() {
  const MESES = [
    'Enero', 'Febrero', 'Marzo', 'Abril', 'Mayo', 'Junio',
    'Julio', 'Agosto', 'Septiembre', 'Octubre', 'Noviembre', 'Diciembre'
  ];
  const DIAS_CORTO = ['Dom', 'Lun', 'Mar', 'Mié', 'Jue', 'Vie', 'Sáb'];

  let vistaActual = 'semanal'; // 'semanal' | 'mensual'
  let fechaReferencia = new Date();
  let fechaSeleccionada = toISODateLocal(new Date());
  let mesSeleccionado = new Date().getMonth();
  let ventasPorFecha = {};

  const btnPrev = document.getElementById('btn-prev-period');
  const btnNext = document.getElementById('btn-next-period');
  const monthLabel = document.getElementById('current-month-label');
  const btnSemanal = document.getElementById('btn-view-semanal');
  const btnMensual = document.getElementById('btn-view-mensual');
  const weekStrip = document.getElementById('week-strip');
  const barsContainer = document.getElementById('sales-chart-bars');
  const chartBoxTitle = document.getElementById('chart-box-title');
  const summaryBox = document.getElementById('selected-period-summary');

  const btnExpandChart = document.getElementById('btn-expand-chart');
  const popupModal = document.getElementById('modal-chart-popup');
  const btnClosePopup = document.getElementById('btn-close-chart-popup');
  const popupTitle = document.getElementById('popup-chart-title');
  const popupSubtitle = document.getElementById('popup-chart-subtitle');
  const popupBarsContainer = document.getElementById('popup-sales-chart-bars');
  const popupBtnSemanal = document.getElementById('popup-btn-semanal');
  const popupBtnMensual = document.getElementById('popup-btn-mensual');

  // Los 2 recuadros del Pop-up
  const popupLeftTitle = document.getElementById('popup-left-title');
  const popupLeftAmount = document.getElementById('popup-left-amount');
  const popupLeftSub = document.getElementById('popup-left-sub');
  const popupRightTitle = document.getElementById('popup-right-title');
  const popupRightAmount = document.getElementById('popup-right-amount');
  const popupRightSub = document.getElementById('popup-right-sub');

  if (!barsContainer) return;

  function toISODateLocal(d) {
    const year = d.getFullYear();
    const month = String(d.getMonth() + 1).padStart(2, '0');
    const day = String(d.getDate()).padStart(2, '0');
    return `${year}-${month}-${day}`;
  }

  const formatoCLP = (monto) => '$' + Math.round(monto || 0).toLocaleString('es-CL');

  function getLunesDeSemana(fecha) {
    const f = new Date(fecha);
    const dia = f.getDay();
    const diff = f.getDate() - dia + (dia === 0 ? -6 : 1);
    return new Date(f.setDate(diff));
  }

  function extraerNumero(texto) {
    if (!texto) return 0;
    return Number(String(texto).replace(/[^\d]/g, '')) || 0;
  }

  function sincronizarConKPIsEnPantalla() {
    const hoyKey = toISODateLocal(new Date());

    const kpiVentas = extraerNumero(document.getElementById('kpi-ventas-hoy')?.textContent);
    const kpiTx = extraerNumero(document.getElementById('kpi-transacciones')?.textContent);
    const efectivoHoy = extraerNumero(document.getElementById('label-efectivo')?.textContent);
    const mpHoy = extraerNumero(document.getElementById('label-mp')?.textContent);

    const totalCalculado = Math.max(kpiVentas, efectivoHoy + mpHoy);
    const txCalculadas = kpiTx > 0 ? kpiTx : (totalCalculado > 0 ? 1 : 0);

    const previo = ventasPorFecha[hoyKey] || { total: 0, transacciones: 0 };
    if (totalCalculado !== previo.total || txCalculadas !== previo.transacciones) {
      ventasPorFecha[hoyKey] = {
        total: totalCalculado,
        transacciones: txCalculadas
      };
      renderizarTodo();
    }
  }

  async function cargarDatosVentas() {
    ventasPorFecha = {};
    try {
      const resp = await fetch('/api/reportes/ventas-historial', { credentials: 'same-origin' });
      if (resp.ok) {
        const res = await resp.json();
        if (Array.isArray(res)) {
          res.forEach((item) => {
            ventasPorFecha[item.fecha] = {
              total: Number(item.total || 0),
              transacciones: Number(item.transacciones || 0)
            };
          });
        }
      }
    } catch (_) {}

    sincronizarConKPIsEnPantalla();
    renderizarTodo();
  }

  window.recargarGraficoDashboard = cargarDatosVentas;

  function renderizarTodo() {
    if (vistaActual === 'semanal') {
      renderizarSemanal();
    } else {
      renderizarMensual();
    }
  }

  function renderizarSemanal() {
    btnSemanal?.classList.add('active');
    btnMensual?.classList.remove('active');
    popupBtnSemanal?.classList.add('active');
    popupBtnMensual?.classList.remove('active');

    if (weekStrip) weekStrip.style.display = '';
    if (chartBoxTitle) chartBoxTitle.textContent = 'Ventas de la Semana';

    const lunes = getLunesDeSemana(fechaReferencia);
    const diasSemana = [];
    for (let i = 0; i < 7; i++) {
      const d = new Date(lunes);
      d.setDate(lunes.getDate() + i);
      diasSemana.push(d);
    }

    const keysSemana = diasSemana.map(toISODateLocal);
    if (!keysSemana.includes(fechaSeleccionada)) {
      const hoyKey = toISODateLocal(new Date());
      fechaSeleccionada = keysSemana.includes(hoyKey) ? hoyKey : keysSemana[0];
    }

    monthLabel.textContent = `${MESES[lunes.getMonth()]} ${lunes.getFullYear()}`;
    const maxVenta = Math.max(...diasSemana.map((d) => ventasPorFecha[toISODateLocal(d)]?.total || 0), 1);

    // Cálculo total de la semana (7 días)
    let totalSemana = 0;
    let txSemana = 0;
    diasSemana.forEach((d) => {
      const info = ventasPorFecha[toISODateLocal(d)] || { total: 0, transacciones: 0 };
      totalSemana += info.total;
      txSemana += info.transacciones;
    });

    if (weekStrip && weekStrip.children.length === 7) {
      Array.from(weekStrip.children).forEach((cardEl, idx) => {
        const d = diasSemana[idx];
        const key = toISODateLocal(d);
        cardEl.dataset.date = key;
        cardEl.style.cursor = 'pointer';

        const spans = cardEl.querySelectorAll('span, div, p');
        const strongs = cardEl.querySelectorAll('strong, b, h4');
        if (spans.length > 0) spans[0].textContent = DIAS_CORTO[d.getDay()];
        if (strongs.length > 0) strongs[0].textContent = d.getDate();

        const esSeleccionado = key === fechaSeleccionada;
        cardEl.classList.toggle('active', esSeleccionado);
        cardEl.classList.toggle('selected-day', esSeleccionado);
      });
    }

    const generarBarrasHTML = () => diasSemana.map((d) => {
      const key = toISODateLocal(d);
      const info = ventasPorFecha[key] || { total: 0, transacciones: 0 };
      const pct = info.total > 0 ? Math.max((info.total / maxVenta) * 100, 14) : 6;
      const esSeleccionado = key === fechaSeleccionada;
      return `
        <div class="chart-col ${esSeleccionado ? 'selected' : ''}" data-key="${key}">
          <span class="chart-bar-val">${formatoCLP(info.total)}</span>
          <div class="chart-bar" style="height: ${pct}%;"></div>
          <span class="chart-bar-label">${DIAS_CORTO[d.getDay()]} ${d.getDate()}</span>
        </div>
      `;
    }).join('');

    barsContainer.innerHTML = generarBarrasHTML();
    if (popupBarsContainer) popupBarsContainer.innerHTML = generarBarrasHTML();
    if (popupTitle) popupTitle.textContent = `Ventas Diarias — ${MESES[lunes.getMonth()]} ${lunes.getFullYear()}`;
    if (popupSubtitle) popupSubtitle.textContent = 'Haz clic en cualquier día para comparar la venta diaria frente al total semanal';

    actualizarResumenDia(fechaSeleccionada, totalSemana, txSemana);
    enlazarEventosDias(totalSemana, txSemana);
  }

  function actualizarResumenDia(dateKey, totalSemana, txSemana) {
    const [y, m, d] = dateKey.split('-').map(Number);
    const fechaObj = new Date(y, m - 1, d);
    const etiqueta = `${DIAS_CORTO[fechaObj.getDay()]} ${d} de ${MESES[m - 1]}`;
    const info = ventasPorFecha[dateKey] || { total: 0, transacciones: 0 };

    // Actualiza la barra resumen del Dashboard principal
    if (summaryBox) {
      summaryBox.innerHTML = `
        <span><strong>${etiqueta}:</strong> ${info.transacciones} venta(s)</span>
        <strong>${formatoCLP(info.total)}</strong>
      `;
    }

    // Actualiza los 2 recuadros del Pop-up (Izquierda: Ventas Diarias | Derecha: Venta Semanal)
    if (popupLeftTitle) popupLeftTitle.textContent = 'Ventas Diarias';
    if (popupLeftAmount) popupLeftAmount.textContent = formatoCLP(info.total);
    if (popupLeftSub) popupLeftSub.textContent = `${etiqueta} (${info.transacciones} venta(s))`;

    if (popupRightTitle) popupRightTitle.textContent = 'Venta Semanal';
    if (popupRightAmount) popupRightAmount.textContent = formatoCLP(totalSemana);
    if (popupRightSub) popupRightSub.textContent = `Acumulado semana (${txSemana} venta(s))`;
  }

  function enlazarEventosDias(totalSemana, txSemana) {
    const seleccionarDia = (dateKey) => {
      fechaSeleccionada = dateKey;

      if (weekStrip) {
        Array.from(weekStrip.children).forEach((el) => {
          const match = el.dataset.date === dateKey;
          el.classList.toggle('active', match);
          el.classList.toggle('selected-day', match);
        });
      }

      [barsContainer, popupBarsContainer].forEach((contenedor) => {
        contenedor?.querySelectorAll('.chart-col').forEach((col) => {
          col.classList.toggle('selected', col.dataset.key === dateKey);
        });
      });

      actualizarResumenDia(dateKey, totalSemana, txSemana);
    };

    if (weekStrip) {
      Array.from(weekStrip.children).forEach((dayEl) => {
        dayEl.onclick = () => {
          if (dayEl.dataset.date) seleccionarDia(dayEl.dataset.date);
        };
      });
    }

    [barsContainer, popupBarsContainer].forEach((contenedor) => {
      contenedor?.querySelectorAll('.chart-col').forEach((col) => {
        col.addEventListener('click', () => seleccionarDia(col.dataset.key));
      });
    });
  }

  function renderizarMensual() {
    btnMensual?.classList.add('active');
    btnSemanal?.classList.remove('active');
    popupBtnMensual?.classList.add('active');
    popupBtnSemanal?.classList.remove('active');

    if (weekStrip) weekStrip.style.display = 'none';
    if (chartBoxTitle) chartBoxTitle.textContent = 'Ventas Mensuales';

    const anio = fechaReferencia.getFullYear();
    monthLabel.textContent = `Ventas Mensuales ${anio}`;

    let totalAnual = 0;
    let txAnual = 0;

    const totalesMes = MESES.map((nombre, idx) => {
      const prefijo = `${anio}-${String(idx + 1).padStart(2, '0')}`;
      let total = 0;
      let transacciones = 0;
      Object.entries(ventasPorFecha).forEach(([fecha, val]) => {
        if (fecha.startsWith(prefijo)) {
          total += val.total;
          transacciones += val.transacciones;
        }
      });
      totalAnual += total;
      txAnual += transacciones;
      return { idx, nombre, total, transacciones };
    });

    const maxMes = Math.max(...totalesMes.map((m) => m.total), 1);

    const generarBarrasMensualesHTML = () => totalesMes.map((m) => {
      const pct = m.total > 0 ? Math.max((m.total / maxMes) * 100, 14) : 6;
      const esSeleccionado = m.idx === mesSeleccionado;
      return `
        <div class="chart-col ${esSeleccionado ? 'selected' : ''}" data-mes="${m.idx}">
          <span class="chart-bar-val">${m.total > 0 ? formatoCLP(m.total) : ''}</span>
          <div class="chart-bar" style="height: ${pct}%;"></div>
          <span class="chart-bar-label">${m.nombre.slice(0, 3)}</span>
        </div>
      `;
    }).join('');

    barsContainer.innerHTML = generarBarrasMensualesHTML();
    if (popupBarsContainer) popupBarsContainer.innerHTML = generarBarrasMensualesHTML();
    if (popupTitle) popupTitle.textContent = `Ventas Mensuales — Año ${anio}`;
    if (popupSubtitle) popupSubtitle.textContent = 'Haz clic en cualquier mes para comparar la venta mensual frente al total anual';

    const actualizarResumenMes = (idxMes) => {
      mesSeleccionado = idxMes;
      const m = totalesMes[idxMes];
      [barsContainer, popupBarsContainer].forEach((contenedor) => {
        contenedor?.querySelectorAll('.chart-col').forEach((col) => {
          col.classList.toggle('selected', Number(col.dataset.mes) === idxMes);
        });
      });

      if (summaryBox) {
        summaryBox.innerHTML = `
          <span><strong>${m.nombre} ${anio}:</strong> ${m.transacciones} venta(s) acumulada(s)</span>
          <strong>Total Mensual: ${formatoCLP(m.total)}</strong>
        `;
      }

      // Actualiza los 2 recuadros del Pop-up (Izquierda: Venta del Mes | Derecha: Ventas Anuales)
      if (popupLeftTitle) popupLeftTitle.textContent = 'Venta del Mes';
      if (popupLeftAmount) popupLeftAmount.textContent = formatoCLP(m.total);
      if (popupLeftSub) popupLeftSub.textContent = `${m.nombre} ${anio} (${m.transacciones} venta(s))`;

      if (popupRightTitle) popupRightTitle.textContent = 'Ventas Anuales';
      if (popupRightAmount) popupRightAmount.textContent = formatoCLP(totalAnual);
      if (popupRightSub) popupRightSub.textContent = `Acumulado año ${anio} (${txAnual} venta(s))`;
    };

    actualizarResumenMes(mesSeleccionado);

    [barsContainer, popupBarsContainer].forEach((contenedor) => {
      contenedor?.querySelectorAll('.chart-col').forEach((col) => {
        col.addEventListener('click', () => actualizarResumenMes(Number(col.dataset.mes)));
      });
    });
  }

  btnPrev?.addEventListener('click', () => {
    if (vistaActual === 'semanal') {
      fechaReferencia.setDate(fechaReferencia.getDate() - 7);
    } else {
      fechaReferencia.setFullYear(fechaReferencia.getFullYear() - 1);
    }
    renderizarTodo();
  });

  btnNext?.addEventListener('click', () => {
    if (vistaActual === 'semanal') {
      fechaReferencia.setDate(fechaReferencia.getDate() + 7);
    } else {
      fechaReferencia.setFullYear(fechaReferencia.getFullYear() + 1);
    }
    renderizarTodo();
  });

  [btnSemanal, popupBtnSemanal].forEach((btn) => {
    btn?.addEventListener('click', () => {
      vistaActual = 'semanal';
      renderizarTodo();
    });
  });

  [btnMensual, popupBtnMensual].forEach((btn) => {
    btn?.addEventListener('click', () => {
      vistaActual = 'mensual';
      renderizarTodo();
    });
  });

  monthLabel?.addEventListener('click', () => {
    vistaActual = vistaActual === 'semanal' ? 'mensual' : 'semanal';
    renderizarTodo();
  });

  btnExpandChart?.addEventListener('click', () => {
    sincronizarConKPIsEnPantalla();
    renderizarTodo();
    popupModal?.classList.remove('hidden');
  });

  btnClosePopup?.addEventListener('click', () => {
    popupModal?.classList.add('hidden');
  });

  popupModal?.addEventListener('click', (e) => {
    if (e.target === popupModal) {
      popupModal.classList.add('hidden');
    }
  });

  const observer = new MutationObserver(() => {
    sincronizarConKPIsEnPantalla();
  });

  ['kpi-ventas-hoy', 'kpi-transacciones', 'label-efectivo', 'label-mp'].forEach((id) => {
    const el = document.getElementById(id);
    if (el) observer.observe(el, { childList: true, characterData: true, subtree: true });
  });

  cargarDatosVentas();
  setTimeout(cargarDatosVentas, 500);
  setTimeout(cargarDatosVentas, 1200);

  document.querySelector('[data-view="dashboard"]')?.addEventListener('click', () => {
    setTimeout(cargarDatosVentas, 250);
    setTimeout(cargarDatosVentas, 800);
  });
})();
