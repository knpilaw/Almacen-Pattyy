/**
 * Módulo de Administración de Usuarios (Solo Administrador / Dueña).
 */

const usrState = {
  inicializado: false,
  usuarios: [],
};

async function cargarUsuarios() {
  if (!usrState.inicializado) {
    usrInicializarEventos();
    usrState.inicializado = true;
  }
  try {
    const lista = await API.getUsuarios(true);
    usrState.usuarios = lista || [];
    usrRenderTabla(usrState.usuarios);
  } catch (err) {
    mostrarToast(`Error cargando usuarios: ${err.message}`, "error");
  }
}

function usrInicializarEventos() {
  document.getElementById("btn-nuevo-usuario").addEventListener("click", () => {
    usrAbrirModalUsuario(null);
  });

  document.getElementById("btn-cancelar-usuario").addEventListener("click", () => {
    document.getElementById("modal-usuario").classList.add("hidden");
  });

  document.getElementById("form-usuario").addEventListener("submit", usrGuardarSubmit);

  document.getElementById("btn-cancelar-password").addEventListener("click", () => {
    document.getElementById("modal-password").classList.add("hidden");
  });

  document.getElementById("form-password").addEventListener("submit", usrCambiarPasswordSubmit);
}

function usrAbrirModalUsuario(usuario) {
  const form = document.getElementById("form-usuario");
  form.reset();
  const idInput = document.getElementById("usr-id");
  const usernameInput = document.getElementById("usr-username");
  const nombreInput = document.getElementById("usr-nombre");
  const rolSelect = document.getElementById("usr-rol");
  const pwdGroup = document.getElementById("usr-password-fields");
  const pwdInput = document.getElementById("usr-password");
  const pwdConfirm = document.getElementById("usr-password-confirm");

  if (usuario) {
    document.getElementById("modal-usuario-title").textContent = `Editar Usuario: ${usuario.nombre_usuario}`;
    idInput.value = usuario.id;
    usernameInput.value = usuario.nombre_usuario;
    usernameInput.disabled = true;
    nombreInput.value = usuario.nombre_completo;
    rolSelect.value = usuario.rol;
    pwdGroup.classList.add("hidden");
    pwdInput.required = false;
    pwdConfirm.required = false;
  } else {
    document.getElementById("modal-usuario-title").textContent = "Nuevo Usuario";
    idInput.value = "";
    usernameInput.disabled = false;
    rolSelect.value = "CAJERO";
    pwdGroup.classList.remove("hidden");
    pwdInput.required = true;
    pwdConfirm.required = true;
  }

  document.getElementById("modal-usuario").classList.remove("hidden");
}

async function usrGuardarSubmit(e) {
  e.preventDefault();
  const id = document.getElementById("usr-id").value;
  const nombre_usuario = document.getElementById("usr-username").value.trim().toLowerCase();
  const nombre_completo = document.getElementById("usr-nombre").value.trim();
  const rol = document.getElementById("usr-rol").value;

  try {
    if (id) {
      await API.actualizarUsuario(id, { nombre_completo, rol });
      mostrarToast("Usuario actualizado correctamente.", "success");
    } else {
      const password = document.getElementById("usr-password").value;
      const confirm = document.getElementById("usr-password-confirm").value;
      if (password !== confirm) {
        mostrarToast("Las contraseñas no coinciden.", "error");
        return;
      }
      await API.crearUsuario({ nombre_usuario, nombre_completo, rol, password });
      mostrarToast(`Usuario "${nombre_usuario}" creado correctamente.`, "success");
    }
    document.getElementById("modal-usuario").classList.add("hidden");
    cargarUsuarios();
  } catch (err) {
    mostrarToast(err.message, "error");
  }
}

function usrAbrirModalPassword(usuario) {
  document.getElementById("form-password").reset();
  document.getElementById("pwd-usr-id").value = usuario.id;
  document.getElementById("pwd-usr-label").textContent =
    `${usuario.nombre_completo} (${usuario.nombre_usuario})`;
  document.getElementById("modal-password").classList.remove("hidden");
}

async function usrCambiarPasswordSubmit(e) {
  e.preventDefault();
  const id = document.getElementById("pwd-usr-id").value;
  const p1 = document.getElementById("pwd-nueva").value;
  const p2 = document.getElementById("pwd-confirm").value;

  if (p1 !== p2) {
    mostrarToast("Las contraseñas no coinciden.", "error");
    return;
  }

  try {
    await API.cambiarPasswordUsuario(id, p1);
    mostrarToast("Contraseña actualizada correctamente.", "success");
    document.getElementById("modal-password").classList.add("hidden");
  } catch (err) {
    mostrarToast(err.message, "error");
  }
}

function usrRenderTabla(usuarios) {
  const tbody = document.getElementById("usr-table-body");
  const badge = document.getElementById("usr-count-badge");
  tbody.textContent = "";
  badge.textContent = `${usuarios.length} usuario(s)`;

  const actualId = window.usuarioActual ? window.usuarioActual.id : null;

  usuarios.forEach((u) => {
    const tr = document.createElement("tr");

    const tdUser = document.createElement("td");
    tdUser.className = "mono-code";
    tdUser.textContent = u.nombre_usuario;

    const tdName = document.createElement("td");
    tdName.style.fontWeight = "600";
    tdName.textContent = u.nombre_completo;

    const tdRol = document.createElement("td");
    tdRol.textContent = u.rol === "ADMINISTRADOR" ? "Administrador (Dueña)" : "Cajero";

    const tdEstado = document.createElement("td");
    const estBadge = document.createElement("span");
    estBadge.className = `stock-badge ${u.activo ? "ok" : "low"}`;
    estBadge.textContent = u.activo ? "ACTIVO" : "INACTIVO";
    tdEstado.appendChild(estBadge);

    const tdAcc = document.createElement("td");
    const box = document.createElement("div");
    box.className = "table-actions";

    const btnEdit = document.createElement("button");
    btnEdit.type = "button";
    btnEdit.className = "btn-sm";
    btnEdit.textContent = "Editar";
    btnEdit.addEventListener("click", () => usrAbrirModalUsuario(u));

    const btnPwd = document.createElement("button");
    btnPwd.type = "button";
    btnPwd.className = "btn-sm btn-sm-blue";
    btnPwd.textContent = "Clave";
    btnPwd.addEventListener("click", () => usrAbrirModalPassword(u));

    box.appendChild(btnEdit);
    box.appendChild(btnPwd);

    if (u.activo) {
      const btnDes = document.createElement("button");
      btnDes.type = "button";
      btnDes.className = "btn-sm btn-sm-danger";
      btnDes.textContent = "Desactivar";
      if (actualId && Number(u.id) === Number(actualId)) {
        btnDes.disabled = true;
        btnDes.title = "No puedes desactivar tu propia sesión";
      } else {
        btnDes.addEventListener("click", async () => {
          if (!window.confirm(`¿Desactivar al usuario "${u.nombre_usuario}"? No podrá volver a iniciar sesión.`)) {
            return;
          }
          try {
            await API.desactivarUsuario(u.id);
            mostrarToast(`Usuario "${u.nombre_usuario}" desactivado.`, "info");
            cargarUsuarios();
          } catch (err) {
            mostrarToast(err.message, "error");
          }
        });
      }
      box.appendChild(btnDes);
    } else {
      const btnRe = document.createElement("button");
      btnRe.type = "button";
      btnRe.className = "btn-sm btn-sm-blue";
      btnRe.textContent = "Reactivar";
      btnRe.addEventListener("click", async () => {
        try {
          await API.reactivarUsuario(u.id);
          mostrarToast(`Usuario "${u.nombre_usuario}" reactivado.`, "success");
          cargarUsuarios();
        } catch (err) {
          mostrarToast(err.message, "error");
        }
      });
      box.appendChild(btnRe);
    }

    tdAcc.appendChild(box);
    tr.appendChild(tdUser);
    tr.appendChild(tdName);
    tr.appendChild(tdRol);
    tr.appendChild(tdEstado);
    tr.appendChild(tdAcc);
    tbody.appendChild(tr);
  });
}
