/**
 * Utilidades de impresión de tickets térmicos (80mm / 58mm) y feedback sonoro
 * para lector de código de barras.
 */

window.ticketConfig = {
  nombre_local: "Almacén LA YEMA - Minimarket Patty",
  ticket_ancho_mm: 80,
  ticket_auto_imprimir: false,
};

async function cargarConfigTicket() {
  try {
    const cfg = await API.getConfigTicket();
    window.ticketConfig = { ...window.ticketConfig, ...cfg };
  } catch {
    // Mantener valores por defecto si no hay sesión o falla
  }
  return window.ticketConfig;
}

function reproducirBeep(tipo = "ok") {
  try {
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    if (!AudioCtx) return;
    if (!window._posAudioCtx) {
      window._posAudioCtx = new AudioCtx();
    }
    const ctx = window._posAudioCtx;
    if (ctx.state === "suspended") {
      ctx.resume().catch(() => {});
    }
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = tipo === "ok" ? "sine" : "sawtooth";
    osc.frequency.value = tipo === "ok" ? 1046 : 220;
    gain.gain.value = tipo === "ok" ? 0.08 : 0.12;
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start();
    const duracion = tipo === "ok" ? 0.08 : 0.18;
    osc.stop(ctx.currentTime + duracion);
  } catch {
    // Ignorar si el navegador/WebView bloquea audio
  }
}

function _escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function _construirHtmlTicket(ticket) {
  const ancho = Number(ticket.ticket_ancho_mm) === 58 ? 58 : 80;
  const fontSize = ancho === 58 ? "10px" : "12px";
  const nombreLocal = _escapeHtml(ticket.nombre_local || "Minimarket Patty");
  const codigo = _escapeHtml(ticket.codigo_boleta || "");
  const fecha = _escapeHtml(ticket.fecha_hora || new Date().toLocaleString("es-CL"));
  const cajero = _escapeHtml(ticket.usuario_nombre || "Cajero");
  const metodo = _escapeHtml((ticket.metodo_pago || "EFECTIVO").replace(/_/g, " "));

  const filas = (ticket.detalles || [])
    .map((det) => {
      const nombre = _escapeHtml(det.producto_nombre || "Producto");
      const qty = Number(det.cantidad) || 0;
      const unit = formatCLP(det.precio_unitario);
      const sub = formatCLP(det.subtotal);
      return `
        <tr>
          <td colspan="2" class="item-name">${nombre}</td>
        </tr>
        <tr>
          <td class="item-qty">${qty} x ${unit}</td>
          <td class="right">${sub}</td>
        </tr>
      `;
    })
    .join("");

  return `<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8">
  <title>Ticket ${codigo}</title>
  <style>
    @page {
      size: ${ancho}mm auto;
      margin: 0;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      padding: 3mm 2mm;
      width: ${ancho}mm;
      font-family: "Consolas", "Courier New", monospace;
      font-size: ${fontSize};
      color: #000;
      background: #fff;
      line-height: 1.3;
    }
    .center { text-align: center; }
    .right { text-align: right; }
    .bold { font-weight: 700; }
    .title { font-size: 1.15em; font-weight: 700; margin-bottom: 2px; }
    .divider { border-top: 1px dashed #000; margin: 6px 0; }
    .meta { font-size: 0.92em; }
    table { width: 100%; border-collapse: collapse; }
    td { padding: 1px 0; vertical-align: top; }
    .item-name { font-weight: 700; padding-top: 3px; }
    .item-qty { padding-left: 6px; font-size: 0.92em; }
    .totals td { padding: 2px 0; }
    .grand-total td { font-size: 1.2em; font-weight: 700; padding-top: 4px; }
    .footer { margin-top: 10px; font-size: 0.88em; text-align: center; }
  </style>
</head>
<body>
  <div class="center">
    <div class="title">${nombreLocal}</div>
    <div class="meta">Comprobante Interno de Venta</div>
  </div>
  <div class="divider"></div>
  <div class="meta">
    <div>Boleta: <strong>${codigo}</strong></div>
    <div>Fecha: ${fecha}</div>
    <div>Atendido por: ${cajero}</div>
  </div>
  <div class="divider"></div>
  <table>
    <tbody>
      ${filas}
    </tbody>
  </table>
  <div class="divider"></div>
  <table class="totals">
    <tr class="grand-total">
      <td>TOTAL</td>
      <td class="right">${formatCLP(ticket.total)}</td>
    </tr>
    <tr>
      <td>Medio de pago</td>
      <td class="right">${metodo}</td>
    </tr>
    <tr>
      <td>Pagado</td>
      <td class="right">${formatCLP(ticket.monto_pagado)}</td>
    </tr>
    <tr>
      <td>Vuelto</td>
      <td class="right">${formatCLP(ticket.vuelto)}</td>
    </tr>
  </table>
  <div class="divider"></div>
  <div class="footer">
    ¡Gracias por su compra!
  </div>
</body>
</html>`;
}

async function imprimirTicket(ventaId) {
  if (!ventaId) return;
  try {
    const ticket = await API.getTicketVenta(ventaId);
    const html = _construirHtmlTicket(ticket);

    const iframe = document.createElement("iframe");
    iframe.style.position = "fixed";
    iframe.style.right = "0";
    iframe.style.bottom = "0";
    iframe.style.width = "0";
    iframe.style.height = "0";
    iframe.style.border = "0";
    iframe.setAttribute("aria-hidden", "true");
    document.body.appendChild(iframe);

    const limpiar = () => {
      setTimeout(() => {
        if (iframe.parentNode) {
          iframe.parentNode.removeChild(iframe);
        }
      }, 1500);
    };

    iframe.onload = () => {
      try {
        const win = iframe.contentWindow;
        win.onafterprint = limpiar;
        win.focus();
        win.print();
      } catch (err) {
        mostrarToast(`Error al abrir diálogo de impresión: ${err.message}`, "error");
      } finally {
        limpiar();
      }
    };

    const doc = iframe.contentDocument || iframe.contentWindow.document;
    doc.open();
    doc.write(html);
    doc.close();
  } catch (err) {
    mostrarToast(`No se pudo imprimir el ticket: ${err.message}`, "error");
  }
}
