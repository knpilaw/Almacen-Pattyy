/**
 * Módulo de Respaldos (Local + Google Drive) y Configuración del Local (Solo Admin).
 */

const respaldosState = {
  inicializado: false,
};

function _formatBytes(bytes) {
  const n = Number(bytes) || 0;
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  return `${(n / (1024 * 1024)).toFixed(2)} MB`;
}

async function cargarRespaldos() {
  if (!respaldosState.inicializado) {
    inicializarEventosRespaldos();
    respaldosState.inicializado = true;
  }

  try {
    const [estado, cfg] = await Promise.all([
      API.getRespaldos(),
      API.getConfigRespaldos(),
    ]);

    document.getElementById("resp-ultimo-fecha").textContent =
      estado.ultimo_respaldo_diario || "Sin respaldos aún";
    document.getElementById("resp-carpeta-input").value = cfg.backup_local_dir || "";
    document.getElementById("resp-keep-daily").value = cfg.backup_keep_daily ?? 14;
    document.getElementById("resp-keep-weekly").value = cfg.backup_keep_weekly ?? 8;
    document.getElementById("resp-gdrive-enabled").checked = Boolean(cfg.gdrive_enabled);
    document.getElementById("resp-nombre-local").value = cfg.nombre_local || "";
    document.getElementById("resp-ticket-ancho").value = String(cfg.ticket_ancho_mm || 80);
    document.getElementById("resp-ticket-auto").checked = Boolean(cfg.ticket_auto_imprimir);

    renderEstadoDrive(estado.drive || cfg.drive);
    renderTablaRespaldos(estado.respaldos || []);
  } catch (err) {
    mostrarToast(`Error al cargar respaldos: ${err.message}`, "error");
  }
}

function inicializarEventosRespaldos() {
  const btnAhora = document.getElementById("btn-respaldar-ahora");
  btnAhora.addEventListener("click", async () => {
    btnAhora.disabled = true;
    btnAhora.textContent = "Respaldando...";
    try {
      const res = await API.crearRespaldo("manual");
      if (res.drive_error) {
        mostrarToast(
          `Respaldo local creado (${res.archivo}). Aviso Drive: ${res.drive_error}`,
          "info"
        );
      } else if (res.drive_subido) {
        mostrarToast(`Respaldo creado y subido a Google Drive (${res.archivo}).`, "success");
      } else {
        mostrarToast(`Respaldo local creado: ${res.archivo}`, "success");
      }
      cargarRespaldos();
    } catch (err) {
      mostrarToast(err.message, "error");
    } finally {
      btnAhora.disabled = false;
      btnAhora.textContent = "Respaldar Ahora";
    }
  });

  const btnElegirCarpeta = document.getElementById("btn-elegir-carpeta");
  btnElegirCarpeta.addEventListener("click", async () => {
    if (window.pywebview && window.pywebview.api && window.pywebview.api.elegir_carpeta) {
      try {
        const ruta = await window.pywebview.api.elegir_carpeta();
        if (ruta) {
          document.getElementById("resp-carpeta-input").value = ruta;
        }
      } catch (err) {
        mostrarToast(`No se pudo abrir el selector: ${err.message}`, "error");
      }
    } else {
      mostrarToast("Escribe la ruta manualmente (ej: D:\\Respaldos).", "info");
      document.getElementById("resp-carpeta-input").focus();
    }
  });

  document.getElementById("form-config-respaldos").addEventListener("submit", async (e) => {
    e.preventDefault();
    const payload = {
      backup_local_dir: document.getElementById("resp-carpeta-input").value.trim(),
      backup_keep_daily: parseInt(document.getElementById("resp-keep-daily").value || "14", 10),
      backup_keep_weekly: parseInt(document.getElementById("resp-keep-weekly").value || "8", 10),
      gdrive_enabled: document.getElementById("resp-gdrive-enabled").checked,
      nombre_local: document.getElementById("resp-nombre-local").value.trim(),
      ticket_ancho_mm: parseInt(document.getElementById("resp-ticket-ancho").value || "80", 10),
      ticket_auto_imprimir: document.getElementById("resp-ticket-auto").checked,
    };

    try {
      await API.guardarConfigRespaldos(payload);
      if (typeof cargarConfigTicket === "function") {
        await cargarConfigTicket();
      }
      mostrarToast("Configuración guardada correctamente.", "success");
      cargarRespaldos();
    } catch (err) {
      mostrarToast(err.message, "error");
    }
  });

  document.getElementById("btn-drive-conectar").addEventListener("click", async () => {
    const btn = document.getElementById("btn-drive-conectar");
    btn.disabled = true;
    btn.textContent = "Esperando autorización...";
    try {
      await API.conectarDrive();
      mostrarToast("Google Drive conectado exitosamente.", "success");
      cargarRespaldos();
    } catch (err) {
      mostrarToast(err.message, "error");
    } finally {
      btn.disabled = false;
      btn.textContent = "Conectar Google Drive";
    }
  });

  document.getElementById("btn-drive-desconectar").addEventListener("click", async () => {
    if (!window.confirm("¿Deseas desconectar la cuenta de Google Drive?")) return;
    try {
      await API.desconectarDrive();
      mostrarToast("Google Drive desconectado.", "info");
      cargarRespaldos();
    } catch (err) {
      mostrarToast(err.message, "error");
    }
  });

  // Zona de peligro: Reseteo de ventas
  const btnAbrirReset = document.getElementById("btn-abrir-reset-ventas");
  const modalReset = document.getElementById("modal-reset-ventas");
  const formReset = document.getElementById("form-reset-ventas");
  const btnCancelarReset = document.getElementById("btn-cancelar-reset-ventas");

  if (btnAbrirReset && modalReset && formReset) {
    btnAbrirReset.addEventListener("click", () => {
      formReset.reset();
      modalReset.classList.remove("hidden");
    });

    btnCancelarReset.addEventListener("click", () => {
      modalReset.classList.add("hidden");
    });

    formReset.addEventListener("submit", async (e) => {
      e.preventDefault();
      const confirmacion = document.getElementById("reset-confirmacion-input").value.trim();
      const password = document.getElementById("reset-password-input").value;
      const btnSubmit = document.getElementById("btn-confirmar-reset-ventas");
      btnSubmit.disabled = true;
      btnSubmit.textContent = "Respaldando y reseteando...";
      try {
        const res = await API.resetearVentas(password, confirmacion);
        modalReset.classList.add("hidden");
        mostrarToast(res.mensaje || "Ventas reseteadas correctamente.", "success");
        cargarRespaldos();
      } catch (err) {
        mostrarToast(err.message, "error");
      } finally {
        btnSubmit.disabled = false;
        btnSubmit.textContent = "Confirmar Reseteo";
      }
    });
  }
}

function renderEstadoDrive(drive) {
  if (!drive) return;
  const badge = document.getElementById("resp-drive-badge");
  const msg = document.getElementById("resp-drive-msg");
  const pend = document.getElementById("resp-drive-pendientes");
  const btnDesconectar = document.getElementById("btn-drive-desconectar");

  if (drive.conectado && drive.enabled) {
    badge.textContent = "CONECTADO";
    badge.className = "stock-badge ok";
  } else if (drive.conectado) {
    badge.textContent = "PAUSADO";
    badge.className = "stock-badge";
  } else {
    badge.textContent = "DESCONECTADO";
    badge.className = "stock-badge low";
  }

  msg.textContent = drive.mensaje || "";
  pend.textContent =
    drive.pendientes_count > 0
      ? `Pendientes por subir (sin conexión): ${drive.pendientes_count}`
      : "Sin archivos pendientes de sincronización.";

  btnDesconectar.classList.toggle("hidden", !drive.conectado);
}

function renderTablaRespaldos(lista) {
  const tbody = document.getElementById("resp-table-body");
  tbody.textContent = "";

  if (!lista || lista.length === 0) {
    const tr = document.createElement("tr");
    const td = document.createElement("td");
    td.colSpan = 5;
    td.className = "empty-state";
    td.textContent = "Aún no existen respaldos en la carpeta configurada.";
    tr.appendChild(td);
    tbody.appendChild(tr);
    return;
  }

  lista.forEach((item) => {
    const tr = document.createElement("tr");

    const tdArch = document.createElement("td");
    tdArch.className = "mono-code";
    tdArch.textContent = item.archivo;

    const tdFecha = document.createElement("td");
    tdFecha.textContent = item.fecha;

    const tdMotivo = document.createElement("td");
    tdMotivo.textContent = item.motivo;

    const tdTam = document.createElement("td");
    tdTam.textContent = _formatBytes(item.tamano_bytes);

    const tdAcc = document.createElement("td");
    const btnRest = document.createElement("button");
    btnRest.type = "button";
    btnRest.className = "btn-sm btn-sm-blue";
    btnRest.textContent = "Restaurar";
    btnRest.addEventListener("click", async () => {
      const ok = window.confirm(
        `¿Seguro que deseas restaurar "${item.archivo}"?\n` +
          "Se creará un respaldo de seguridad automático de los datos actuales antes de reemplazar la base de datos."
      );
      if (!ok) return;
      try {
        const res = await API.restaurarRespaldo(item.archivo);
        mostrarToast(res.mensaje || "Base de datos restaurada.", "success");
        cargarRespaldos();
      } catch (err) {
        mostrarToast(err.message, "error");
      }
    });
    tdAcc.appendChild(btnRest);

    tr.appendChild(tdArch);
    tr.appendChild(tdFecha);
    tr.appendChild(tdMotivo);
    tr.appendChild(tdTam);
    tr.appendChild(tdAcc);
    tbody.appendChild(tr);
  });
}
