# Minimarket Patty

Sistema de control de inventario y punto de venta (POS) para un almacén de barrio, desarrollado para el almacén **LA YEMA** (La Florida, Santiago) en el ramo *Taller de Sistemas de Información* de la UTEM, 2026.

## Problema que resuelve

El almacén emitía boletas con un sistema gratuito lento y no tenía forma de registrar el flujo de bodega ni de vincularlo con las ventas. Esto impedía conocer el stock real y las utilidades. Este sistema centraliza el inventario, las ventas, el cierre de caja y los reportes en una sola herramienta.

## Funcionalidades

- **Autenticación** con usuarios y roles (Administrador y Vendedor/Cajero).
- **Productos e inventario / bodega**: registro de productos (huevos, lácteos, fiambrería), control de entradas y salidas, y costo de adquisición.
- **Punto de venta (POS)**: registro rápido de ventas presenciales.
- **Cierre de caja**.
- **Reportes** de ventas y utilidades.

## Tecnologías

| Capa | Tecnología |
|------|------------|
| Backend | Python 3.12+ con Flask (programación orientada a objetos y capa de servicios) |
| Base de datos | SQLite, esquema normalizado en 3FN |
| Frontend | HTML, CSS y JavaScript |

## Estructura del proyecto

```
├── backend/      # API Flask: rutas, servicios y lógica de negocio
├── database/     # init_db.py, schema.sql y seed_data.sql
├── docs/         # Documentación y diseño de la base de datos
├── frontend/     # Interfaz web (inventario/bodega, cierre de caja)
├── tests/        # Pruebas
├── run.py        # Punto de entrada de la aplicación
└── README.md
```

## Instalación y ejecución

1. Instala [Python 3.12 o superior](https://www.python.org/downloads/).
2. Descarga o clona el repositorio:
   ```
   git clone https://github.com/pvejar-ops/NOMBRE-DEL-REPO.git
   cd NOMBRE-DEL-REPO
   ```
3. Instala las dependencias:
   ```
   pip install -r requirements.txt
   ```
4. Ejecuta el sistema:
   ```
   py run.py
   ```
   (en Mac o Linux: `python3 run.py`)
5. Abre en el navegador: **http://127.0.0.1:5000**

La primera vez, el sistema crea automáticamente la base de datos (`database/minimarket.db`) y la carga con datos de prueba (categorías, usuarios y catálogo de productos). No requiere configuración adicional.

### Reiniciar la base de datos

Detén el servidor, borra el archivo `database/minimarket.db` y vuelve a ejecutar `py run.py`.

## Roles de usuario

- **Administrador**: acceso total (productos, costos, bodega, reportes y utilidades).
- **Vendedor / Cajero**: solo el módulo de ventas, sin visibilidad de costos ni utilidades.

Los usuarios de prueba están definidos en `database/seed_data.sql`.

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
