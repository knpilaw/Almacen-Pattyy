/**
 * Autenticación, control de roles y navegación entre vistas
 */
document.addEventListener("DOMContentLoaded", () => {
  const loginScreen = document.getElementById("login-screen");
  const appShell = document.getElementById("app-shell");
  const loginForm = document.getElementById("login-form");
  const loginError = document.getElementById("login-error");
  const usuarioInput = document.getElementById("login-usuario");
  const passwordInput = document.getElementById("login-password");

  // Botones de acceso rápido para pruebas
  document.getElementById("btn-demo-admin").addEventListener("click", () => {
    usuarioInput.value = "patricia";
    passwordInput.value = "admin123";
  });

  document.getElementById("btn-demo-cajero").addEventListener("click", () => {
    usuarioInput.value = "cajero";
    passwordInput.value = "cajero123";
  });

  // Envío de login
  loginForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    loginError.classList.add("hidden");
    try {
      const resp = await API.login(usuarioInput.value, passwordInput.value);
      iniciarSesionUI(resp.usuario);
    } catch (err) {
      loginError.textContent = err.message;
      loginError.classList.remove("hidden");
    }
  });

  // Cerrar sesión
  document.getElementById("btn-logout").addEventListener("click", async () => {
    await API.logout().catch(() => {});
    appShell.classList.add("hidden");
    loginScreen.classList.remove("hidden");
    loginForm.reset();
  });

  // Navegación del Sidebar
  document.querySelectorAll(".nav-item").forEach((btn) => {
    btn.addEventListener("click", () => {
      cambiarVista(btn.dataset.view);
    });
  });

  // Buscador global en Topbar (salta al POS y busca/escanea)
  const globalSearch = document.getElementById("global-search");
  if (globalSearch) {
    globalSearch.addEventListener("keydown", (e) => {
      if (e.key === "Enter" && globalSearch.value.trim()) {
        e.preventDefault();
        const termino = globalSearch.value.trim();
        globalSearch.value = "";
        cambiarVista("pos");
        const posInput = document.getElementById("pos-barcode-input");
        if (posInput) {
          posInput.value = termino;
          procesarEntradaScanner(termino);
        }
      }
    });
  }

  // Verificar si ya existe sesión activa al recargar
  API.getPerfil()
    .then((data) => {
      if (data && data.usuario) {
        iniciarSesionUI(data.usuario);
      }
    })
    .catch(() => {
      // Sin sesión activa, mostrar login
    });
});

function iniciarSesionUI(usuario) {
  window.usuarioActual = usuario;
  document.getElementById("login-screen").classList.add("hidden");
  document.getElementById("app-shell").classList.remove("hidden");

  // Actualizar perfil en topbar
  document.getElementById("user-display-name").textContent = usuario.nombre_completo;
  document.getElementById("user-display-role").textContent = usuario.rol;
  document.getElementById("user-avatar").textContent =
    (usuario.nombre_completo || "U").charAt(0).toUpperCase();

  // Filtrar menú según rol
  const navItems = document.querySelectorAll(".nav-item");
  navItems.forEach((btn) => {
    const reqRole = btn.dataset.role;
    if (reqRole && reqRole !== usuario.rol) {
      btn.classList.add("hidden");
    } else {
      btn.classList.remove("hidden");
    }
  });

  // Vista inicial según rol
  if (usuario.rol === "ADMINISTRADOR") {
    cambiarVista("dashboard");
  } else {
    cambiarVista("pos");
  }
}

function cambiarVista(vista) {
  document.querySelectorAll(".nav-item").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.view === vista);
  });

  const vistas = ["dashboard", "pos", "inventario", "caja", "boletas", "reportes", "usuarios", "respaldos"];
  vistas.forEach((v) => {
    const el = document.getElementById(`view-${v}`);
    if (el) {
      el.classList.toggle("hidden", v !== vista);
    }
  });

  if (vista === "dashboard") {
    cargarDashboard();
  } else if (vista === "pos") {
    cargarPOS();
  } else if (vista === "inventario") {
    cargarInventario();
  } else if (vista === "caja") {
    cargarCaja();
  } else if (vista === "boletas") {
    cargarBoletas();
  } else if (vista === "reportes") {
    cargarReportes();
  } else if (vista === "usuarios") {
    cargarUsuarios();
  } else if (vista === "respaldos") {
    cargarRespaldos();
  }
}
