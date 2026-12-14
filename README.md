# Minimarket Patty

Sistema de control de inventario y punto de venta (POS) de escritorio para un almacén de barrio, desarrollado para el almacén **LA YEMA** (La Florida, Santiago) en el ramo *Taller de Sistemas de Información* de la UTEM, 2026.

## Problema que resuelve

El almacén emitía boletas con un sistema gratuito lento y no tenía forma de registrar el flujo de bodega ni de vincularlo con las ventas. Esto impedía conocer el stock real y las utilidades. Este sistema centraliza el inventario, las ventas, la impresión de comprobantes, el cierre de caja, los reportes y los respaldos automáticos en una sola aplicación de escritorio 100% offline.

## Funcionalidades

- **Aplicación de escritorio liviana** (ventana nativa con WebView2 + servidor local Waitress, pensada para Windows 10 con 4 GB de RAM y HDD).
- **Autenticación segura** con usuarios y roles (Administrador y Vendedor/Cajero) y contraseñas protegidas con PBKDF2-HMAC-SHA256.
- **Productos e inventario / bodega**: registro de productos, lector de código de barras para entradas rápidas, control de stock mínimo y costo de adquisición.
- **Punto de venta (POS)**: lectura continua con pistola USB de código de barras (re-foco automático + confirmación sonora) e impresión térmica de comprobantes en **80 mm** o **58 mm** (y reimpresión desde el historial).
- **Cierre de caja** con cuadratura diaria y respaldo automático al cerrar turno.
- **Respaldo doble**: copias locales comprimidas con rotación automática (en el mismo disco o en una partición dedicada como `D:\Respaldos`) y respaldo en **Google Drive** con cola offline y restauración desde la app.
- **Reportes** de ventas, rotación y utilidades.

## Tecnologías

| Capa | Tecnología |
|------|------------|
| Escritorio | `pywebview` (Microsoft Edge WebView2) + `waitress` + PyInstaller (`--onedir`) |
| Backend | Python 3.12+ con Flask (POO y capa de servicios) |
| Base de datos | SQLite en modo WAL (`%APPDATA%\MinimarketPatty\minimarket.db`), esquema normalizado en 3FN |
| Respaldos | `sqlite3.backup()` + ZIP local con rotación + Google Drive API (OAuth Desktop) |
| Frontend | HTML, CSS y JavaScript puro (100% offline, sin CDN externos) |

## Estructura del proyecto

```
├── assets/       # Icono de la aplicación (icon.ico)
├── backend/      # API Flask: config, rutas, servicios y modelos
├── database/     # init_db.py, schema.sql y seed_data.sql
├── docs/         # MODELO_DATOS.md y RESPALDOS.md
├── frontend/     # Interfaz web offline (POS, inventario, caja, respaldos, impresión)
├── installer/    # Script Inno Setup (minimarket.iss)
├── tests/        # Pruebas automatizadas con pytest
├── desktop.py    # Punto de entrada de la aplicación de escritorio
├── run.py        # Punto de entrada en modo navegador / desarrollo
├── minimarket.spec
└── requirements.txt
```

## Instalación para usuario final (PC del minimarket)

1. Ejecuta el instalador `MinimarketPatty_Setup_1.0.0.exe` (o copia la carpeta `dist\MinimarketPatty\`) en el PC con Windows 10/11.
2. Si Windows 10 no tiene Microsoft Edge WebView2 instalado, instálalo desde el sitio oficial de Microsoft (o usa el instalador con el bootstrapper `MicrosoftEdgeWebview2Setup.exe`).
3. **Impresora térmica**: configura la impresora de boletas (80 mm o 58 mm) como **impresora predeterminada** en Windows. En **Respaldos y Config** puedes elegir el ancho (80 mm / 58 mm) y si deseas impresión automática al vender.
4. **Lector de código de barras USB**: conéctalo por USB; funciona en modo teclado (HID) con Enter automático.
5. **Respaldos en partición y Google Drive**: revisa [docs/RESPALDOS.md](docs/RESPALDOS.md).

Los datos persistentes (base de datos, configuración y credenciales de Drive) se guardan en `%APPDATA%\MinimarketPatty\`, por lo que **no se pierden al actualizar el programa**.

## Instalación para desarrolladores

1. Instala [Python 3.12 o superior](https://www.python.org/downloads/).
2. Clona el repositorio:
   ```powershell
   git clone https://github.com/knpilaw/Almacen-Pattyy.git
   cd Almacen-Pattyy
   ```
3. Crea un entorno virtual e instala las dependencias:
   ```powershell
   py -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
   ```
4. Ejecuta la aplicación de escritorio:
   ```powershell
   .\.venv\Scripts\python.exe desktop.py
   ```
   (O en modo navegador para desarrollo: `.\.venv\Scripts\python.exe run.py`).
5. Ejecuta las pruebas:
   ```powershell
   .\.venv\Scripts\python.exe -m pytest tests -v
   ```

### Compilar ejecutable (.exe) e instalador

```powershell
.\.venv\Scripts\pyinstaller minimarket.spec --noconfirm
```

Esto genera `dist\MinimarketPatty\MinimarketPatty.exe`. Para crear el instalador Windows, abre `installer\minimarket.iss` con **Inno Setup** y compila.

### Reiniciar la base de datos

Cierra la aplicación, borra `%APPDATA%\MinimarketPatty\minimarket.db` (y los archivos `-wal`/`-shm` si existen) y vuelve a abrir el programa.

## Roles de usuario

- **Administrador**: acceso total (productos, costos, bodega, reportes, utilidades, respaldos y configuración).
- **Vendedor / Cajero**: punto de venta (POS) y cierre de caja, sin visibilidad de costos ni utilidades.

Usuarios iniciales de prueba (`database/seed_data.sql`):
- Administrador: `patricia` / `admin123`
- Cajero: `cajero` / `cajero123`

## Fuera de alcance

Comercio electrónico y delivery, contabilidad avanzada y gestión de recursos humanos.

## Equipo (Grupo 7)

| Integrante | Rol |
|------------|-----|
| Nicolás Arroyo Pérez | Jefe de Proyecto |
| Constanza Córdova Torres | Analista de Sistemas |
| Matías Irribarra Lizana | Diseño UI/UX y QA |
| Mauricio Rubilar Moreira | Desarrollador Backend y BD |
| Patricio Vejar Muñoz | Desarrollador Frontend |

Profesor: Luis Gutiérrez Salazar. Universidad Tecnológica Metropolitana (UTEM).
