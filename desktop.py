"""
Punto de entrada de la aplicación de escritorio Minimarket Patty.
Ejecuta el backend Flask con Waitress en 127.0.0.1 y abre una ventana nativa
liviana con pywebview (WebView2 / EdgeChromium).
"""

import ctypes
import os
import socket
import sys
import threading
import time
import urllib.request

# Asegurar que el directorio raíz esté en sys.path (modo desarrollo)
if not getattr(sys, "frozen", False):
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    if BASE_DIR not in sys.path:
        sys.path.insert(0, BASE_DIR)

from backend.config import get_db_path, load_config
from database.init_db import inicializar_bd
from backend.app import create_app


MUTEX_NAME = "Global\\MinimarketPattyDesktopSingleInstance"
ERROR_ALREADY_EXISTS = 183


def _adquirir_instancia_unica():
    """Garantiza que solo haya una instancia abierta en Windows."""
    if sys.platform != "win32":
        return None
    kernel32 = ctypes.windll.kernel32
    mutex = kernel32.CreateMutexW(None, False, MUTEX_NAME)
    if kernel32.GetLastError() == ERROR_ALREADY_EXISTS:
        ctypes.windll.user32.MessageBoxW(
            0,
            "Minimarket Patty ya se encuentra abierta.\n"
            "Revise la barra de tareas para volver a la ventana activa.",
            "Minimarket Patty",
            0x40,  # MB_ICONINFORMATION
        )
        return False
    return mutex


def _buscar_puerto_libre() -> int:
    """Busca un puerto libre en 127.0.0.1 entre 5000 y 5010, o asigna uno efímero."""
    for port in range(5000, 5011):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _esperar_servidor(url: str, timeout: float = 10.0) -> bool:
    """Espera a que /api/health responda 200 OK."""
    inicio = time.monotonic()
    while time.monotonic() - inicio < timeout:
        try:
            with urllib.request.urlopen(url, timeout=1.0) as resp:
                if resp.status == 200:
                    return True
        except Exception:
            time.sleep(0.1)
    return False


class DesktopAPI:
    """Puente JS -> Python expuesto mediante window.pywebview.api."""

    def __init__(self):
        self._window = None

    def set_window(self, window):
        self._window = window

    def elegir_carpeta(self):
        """Abre un selector nativo de carpetas y retorna la ruta elegida o None."""
        if not self._window:
            return None
        import webview

        dialog_type = getattr(getattr(webview, "FileDialog", None), "FOLDER", None)
        if dialog_type is None:
            dialog_type = getattr(webview, "FOLDER_DIALOG", 20)
        resultado = self._window.create_file_dialog(dialog_type)
        if resultado and len(resultado) > 0:
            return resultado[0]
        return None

    def guardar_informe_pdf(self, periodo="mensual", fecha_inicio=None, fecha_fin=None):
        """Genera el informe PDF y abre un diálogo nativo Guardar Como en Windows."""
        if not self._window:
            return None
        from datetime import date
        import webview
        from backend.services.pdf_service import generar_informe_pdf

        pdf_bytes = generar_informe_pdf(
            periodo=periodo,
            fecha_inicio=fecha_inicio,
            fecha_fin=fecha_fin,
        )
        dialog_type = getattr(getattr(webview, "FileDialog", None), "SAVE", None)
        if dialog_type is None:
            dialog_type = getattr(webview, "SAVE_DIALOG", 30)

        nombre_defecto = f"informe_{(periodo or 'mensual').strip().lower()}_{date.today().isoformat()}.pdf"
        resultado = self._window.create_file_dialog(
            dialog_type,
            save_filename=nombre_defecto,
            file_types=("Archivos PDF (*.pdf)",),
        )
        if not resultado:
            return None
        ruta = resultado[0] if isinstance(resultado, (list, tuple)) else str(resultado)
        if not ruta.lower().endswith(".pdf"):
            ruta += ".pdf"
        with open(ruta, "wb") as f:
            f.write(pdf_bytes)
        return ruta


def _iniciar_tareas_respaldo():
    """Inicia el planificador de respaldo diario y reintentos si está disponible."""
    try:
        from backend.services.backup_service import BackupService

        BackupService.iniciar_planificador_diario()
    except ImportError:
        pass
    except Exception as exc:
        print(f"[!] Aviso al iniciar planificador de respaldos: {exc}")


def _respaldo_al_cerrar():
    """Ejecuta respaldo al cerrar la app si no se realizó respaldo diario hoy."""
    try:
        from backend.services.backup_service import BackupService

        BackupService.respaldo_al_cerrar_app()
    except ImportError:
        pass
    except Exception as exc:
        print(f"[!] Aviso en respaldo al cerrar: {exc}")


def main():
    mutex = _adquirir_instancia_unica()
    if mutex is False:
        sys.exit(0)

    # Cargar configuración y asegurar BD inicializada + índices actualizados
    cfg = load_config()
    db_path = get_db_path()
    inicializar_bd(db_path=db_path, cargar_seed=not os.path.exists(db_path))

    app = create_app()
    port = _buscar_puerto_libre()
    base_url = f"http://127.0.0.1:{port}"

    from waitress import serve

    server_thread = threading.Thread(
        target=serve,
        kwargs={
            "app": app,
            "host": "127.0.0.1",
            "port": port,
            "threads": 4,
            "_quiet": True,
        },
        daemon=True,
    )
    server_thread.start()

    if not _esperar_servidor(f"{base_url}/api/health", timeout=10.0):
        print("[!] Error: el servidor local no respondió a tiempo.")
        sys.exit(1)

    _iniciar_tareas_respaldo()

    import webview

    api = DesktopAPI()
    titulo = cfg.get("nombre_local") or "Minimarket PATTY"
    window = webview.create_window(
        title=f"{titulo} — POS e Inventario",
        url=base_url,
        width=1280,
        height=800,
        maximized=True,
        js_api=api,
    )
    api.set_window(window)

    def on_closing():
        _respaldo_al_cerrar()

    window.events.closing += on_closing
    webview.start(gui="edgechromium")


if __name__ == "__main__":
    main()
