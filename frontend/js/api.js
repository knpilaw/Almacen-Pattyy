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

  getCajaActiva() {
    return this.request("/api/caja/activa");
  },
};

function formatCLP(valor) {
  return new Intl.NumberFormat("es-CL", {
    style: "currency",
    currency: "CLP",
    maximumFractionDigits: 0,
  }).format(Number(valor) || 0);
}
