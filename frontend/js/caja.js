/**
 * Módulo de Apertura y Cierre de Caja para Minimarket Patty
 */

const cajaState = {
  cajaActiva: null,
  inicializado: false,
};

async function cargarCaja() {
  if (!cajaState.inicializado) {
    inicializarEventosCaja();
    cajaState.inicializado = true;
  }

  try {
    const [activa, diario, historial] = await Promise.all([
      API.getCajaActiva(),
      API.getReporteDiario(),
      API.getHistorialCaja(15),
    ]);

    cajaState.cajaActiva = activa && activa.abierta ? activa : null;
    renderEstadoCaja(cajaState.cajaActiva, diario);
    renderResumenDiarioCaja(diario);
    renderHistorialCierres(historial);
  } catch (err) {
    mostrarToast(`Error cargando datos de caja: ${err.message}`, "error");
  }
}

function inicializarEventosCaja() {
  document.getElementById("form-abrir-caja").addEventListener("submit", async (e) => {
    e.preventDefault();
    const monto = parseInt(document.getElementById("caja-monto-inicial").value || "0", 10);
    try {
      await API.abrirCaja(monto);
      mostrarToast("Turno de caja abierto correctamente.", "success");
      cargarCaja();
    } catch (err) {
      mostrarToast(err.message, "error");
    }
  });

  document.getElementById("form-cerrar-caja").addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!cajaState.cajaActiva) return;

    const declarado = parseInt(document.getElementById("caja-total-declarado").value || "0", 10);
    const observaciones = document.getElementById("caja-observaciones").value.trim();

    try {
      const resp = await API.cerrarCaja({
        cierre_id: cajaState.cajaActiva.id,
        total_declarado: declarado,
        observaciones,
      });
      const cierre = resp.cierre;
      mostrarToast(
        `Caja cerrada. Diferencia: ${formatCLP(cierre.diferencia)}.`,
        cierre.diferencia === 0 ? "success" : "info"
      );
      document.getElementById("form-cerrar-caja").reset();
      cargarCaja();
    } catch (err) {
      mostrarToast(err.message, "error");
    }
  });
}

function renderEstadoCaja(activa, diario) {
  const badge = document.getElementById("caja-status-badge");
  const boxAbrir = document.getElementById("caja-abrir-box");
  const boxCerrar = document.getElementById("caja-cerrar-box");

  if (!activa) {
    badge.textContent = "CERRADA";
    badge.className = "stock-badge low";
    boxAbrir.classList.remove("hidden");
    boxCerrar.classList.add("hidden");
    return;
  }

  badge.textContent = "ABIERTA";
  badge.className = "stock-badge ok";
  boxAbrir.classList.add("hidden");
  boxCerrar.classList.remove("hidden");

  document.getElementById("caja-apertura-info").textContent =
    `Abierta por ${activa.usuario_nombre || "Usuario"} el ${activa.fecha_apertura}`;
  document.getElementById("caja-fondo-display").textContent = formatCLP(activa.monto_inicial);

  const esperadoAprox = (activa.monto_inicial || 0) + (diario.total_efectivo || 0);
  document.getElementById("caja-esperado-aprox").textContent = formatCLP(esperadoAprox);
}

function renderResumenDiarioCaja(diario) {
  document.getElementById("caja-diario-fecha").textContent = diario.fecha || "Hoy";
  document.getElementById("caja-diario-total").textContent = formatCLP(diario.total_recaudado);
  document.getElementById("caja-diario-boletas").textContent =
    `${diario.total_ventas || 0} venta(s) completada(s)`;
  document.getElementById("caja-diario-efectivo").textContent = formatCLP(diario.total_efectivo);
  document.getElementById("caja-diario-mp").textContent = formatCLP(diario.total_mercado_pago);
  document.getElementById("caja-diario-transf").textContent = formatCLP(diario.total_transferencia);
  document.getElementById("caja-diario-ganancia").textContent = formatCLP(diario.ganancia_bruta);
}

function renderHistorialCierres(cierres) {
  const tbody = document.getElementById("caja-historial-body");
  tbody.textContent = "";

  if (!cierres || cierres.length === 0) {
    const tr = document.createElement("tr");
    const td = document.createElement("td");
    td.colSpan = 7;
    td.className = "empty-state";
    td.textContent = "Aún no existen cierres de caja registrados.";
    tr.appendChild(td);
    tbody.appendChild(tr);
    return;
  }

  cierres.forEach((c) => {
    const tr = document.createElement("tr");

    const tdAper = document.createElement("td");
    tdAper.textContent = c.fecha_apertura || "-";

    const tdResp = document.createElement("td");
    tdResp.textContent = c.usuario_nombre || "-";

    const tdFondo = document.createElement("td");
    tdFondo.textContent = formatCLP(c.monto_inicial);

    const tdEsp = document.createElement("td");
    tdEsp.textContent = formatCLP(c.total_esperado);

    const tdDecl = document.createElement("td");
    tdDecl.textContent = formatCLP(c.total_declarado);

    const tdDif = document.createElement("td");
    const dif = c.diferencia || 0;
    tdDif.textContent = formatCLP(dif);
    tdDif.style.fontWeight = "700";
    tdDif.style.color = dif === 0 ? "#065F46" : dif < 0 ? "#B91C1C" : "#1D4ED8";

    const tdEst = document.createElement("td");
    const estBadge = document.createElement("span");
    estBadge.className = `stock-badge ${c.estado === "ABIERTA" ? "ok" : ""}`;
    estBadge.textContent = c.estado;
    tdEst.appendChild(estBadge);

    tr.appendChild(tdAper);
    tr.appendChild(tdResp);
    tr.appendChild(tdFondo);
    tr.appendChild(tdEsp);
    tr.appendChild(tdDecl);
    tr.appendChild(tdDif);
    tr.appendChild(tdEst);
    tbody.appendChild(tr);
  });
}
