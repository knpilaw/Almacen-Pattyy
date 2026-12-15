/**
 * Cliente API centralizado y utilidades de formato para Minimarket Patty
 */
const API = {
  async request(url, options = {}) {
    const config = {
      headers: { "Content-Type": "application/json" },
      credentials: "same-origin",
      ...options,
    };
    const response = await fetch(url, config);
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      throw new Error(data.error || `Error HTTP ${response.status}`);
    }
    return data;
  },

  login(nombre_usuario, password) {
    return this.request("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ nombre_usuario, password }),
    });
  },

  logout() {
    return this.request("/api/auth/logout", { method: "POST" });
  },

  getPerfil() {
    return this.request("/api/auth/perfil");
  },

  getDashboard() {
    return this.request("/api/reportes/dashboard");
  },

  getMasVendidos(limite = 5) {
    return this.request(`/api/reportes/mas-vendidos?limite=${limite}`);
  },

  getBajoStock() {
    return this.request("/api/productos/bajo-stock");
  },

  buscarPorCodigo(codigo) {
    return this.request(`/api/productos/codigo/${encodeURIComponent(codigo)}`);
  },

  buscarProductos(busqueda = "") {
    const q = busqueda ? `?busqueda=${encodeURIComponent(busqueda)}` : "";
    return this.request(`/api/productos${q}`);
  },

  registrarVenta(payload) {
    return this.request("/api/ventas", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  getVentasRecientes(limite = 20) {
    return this.request(`/api/ventas?limite=${limite}`);
  },

  buscarVentas({ limite = 100, offset = 0, busqueda = "", fechaInicio = "", fechaFin = "", metodoPago = "" } = {}) {
    const params = new URLSearchParams({
      limite: String(limite),
      offset: String(offset),
    });
    if (busqueda) params.set("busqueda", busqueda);
    if (fechaInicio) params.set("fecha_inicio", fechaInicio);
    if (fechaFin) params.set("fecha_fin", fechaFin);
    if (metodoPago) params.set("metodo_pago", metodoPago);
    return this.request(`/api/ventas?${params.toString()}`);
  },

  getDetalleVenta(ventaId) {
    return this.request(`/api/ventas/${ventaId}`);
  },

  eliminarVenta(ventaId, devolverStock = true) {
    return this.request(`/api/ventas/${ventaId}`, {
      method: "DELETE",
      body: JSON.stringify({ devolver_stock: Boolean(devolverStock) }),
    });
  },

  getTicketVenta(ventaId) {
    return this.request(`/api/ventas/${ventaId}/ticket`);
  },

  getConfigTicket() {
    return this.request("/api/config/ticket");
  },

  guardarConfigTicket(payload) {
    return this.request("/api/config/ticket", {
      method: "PUT",
      body: JSON.stringify(payload),
    });
  },

  getCajaActiva() {
    return this.request("/api/caja/activa");
  },

  abrirCaja(monto_inicial) {
    return this.request("/api/caja/abrir", {
      method: "POST",
      body: JSON.stringify({ monto_inicial }),
    });
  },

  cerrarCaja(payload) {
    return this.request("/api/caja/cerrar", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  getHistorialCaja(limite = 20) {
    return this.request(`/api/caja/historial?limite=${limite}`);
  },

  getReporteDiario() {
    return this.request("/api/reportes/diario");
  },

  getCategorias() {
    return this.request("/api/productos/categorias");
  },

  crearProducto(payload) {
    return this.request("/api/productos", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  actualizarProducto(id, payload) {
    return this.request(`/api/productos/${id}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    });
  },

  desactivarProducto(id) {
    return this.request(`/api/productos/${id}`, {
      method: "DELETE",
    });
  },

  registrarAjusteInventario(payload) {
    return this.request("/api/inventario/ajuste", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  getMovimientosInventario(limite = 15) {
    return this.request(`/api/inventario/movimientos?limite=${limite}`);
  },

  getRespaldos() {
    return this.request("/api/respaldos");
  },

  crearRespaldo(motivo = "manual") {
    return this.request("/api/respaldos", {
      method: "POST",
      body: JSON.stringify({ motivo }),
    });
  },

  restaurarRespaldo(archivo) {
    return this.request("/api/respaldos/restaurar", {
      method: "POST",
      body: JSON.stringify({ archivo }),
    });
  },

  getConfigRespaldos() {
    return this.request("/api/respaldos/config");
  },

  guardarConfigRespaldos(payload) {
    return this.request("/api/respaldos/config", {
      method: "PUT",
      body: JSON.stringify(payload),
    });
  },

  conectarDrive() {
    return this.request("/api/respaldos/drive/conectar", { method: "POST" });
  },

  desconectarDrive() {
    return this.request("/api/respaldos/drive/desconectar", { method: "POST" });
  },

  getReporteProductos(periodo = "mensual", fechaInicio = "", fechaFin = "") {
    const params = new URLSearchParams({ periodo });
    if (periodo === "personalizado" && fechaInicio && fechaFin) {
      params.set("fecha_inicio", fechaInicio);
      params.set("fecha_fin", fechaFin);
    }
    return this.request(`/api/reportes/productos?${params.toString()}`);
  },

  getReporteFinanciero(periodo = "mensual", fechaInicio = "", fechaFin = "") {
    const params = new URLSearchParams({ periodo });
    if (periodo === "personalizado" && fechaInicio && fechaFin) {
      params.set("fecha_inicio", fechaInicio);
      params.set("fecha_fin", fechaFin);
    }
    return this.request(`/api/reportes/financiero?${params.toString()}`);
  },

  getUsuarios(incluirInactivos = true) {
    return this.request(`/api/usuarios?incluir_inactivos=${incluirInactivos ? "true" : "false"}`);
  },

  crearUsuario(payload) {
    return this.request("/api/usuarios", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  actualizarUsuario(id, payload) {
    return this.request(`/api/usuarios/${id}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    });
  },

  cambiarPasswordUsuario(id, password) {
    return this.request(`/api/usuarios/${id}/password`, {
      method: "PUT",
      body: JSON.stringify({ password }),
    });
  },

  desactivarUsuario(id) {
    return this.request(`/api/usuarios/${id}`, { method: "DELETE" });
  },

  reactivarUsuario(id) {
    return this.request(`/api/usuarios/${id}/reactivar`, { method: "POST" });
  },

  resetearVentas(password, confirmacion) {
    return this.request("/api/ventas/reset", {
      method: "POST",
      body: JSON.stringify({ password, confirmacion }),
    });
  },
};

function formatCLP(valor) {
  return new Intl.NumberFormat("es-CL", {
    style: "currency",
    currency: "CLP",
    maximumFractionDigits: 0,
  }).format(Number(valor) || 0);
}

function debounce(fn, delay = 250) {
  let timer = null;
  return (...args) => {
    clearTimeout(timer);
    timer = setTimeout(() => fn(...args), delay);
  };
}
