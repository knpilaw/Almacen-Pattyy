"""
Punto de entrada para desarrollo / modo navegador de Minimarket Patty.
Para la aplicación de escritorio usar: py desktop.py
Ejecutar con: py run.py  (usar FLASK_DEBUG=1 para recarga automática)
"""

import os
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from backend.config import get_db_path
from database.init_db import inicializar_bd
from backend.app import create_app

if __name__ == "__main__":
    db_path = get_db_path()
    inicializar_bd(db_path=db_path, cargar_seed=not os.path.exists(db_path))

    app = create_app()
    debug_mode = os.environ.get("FLASK_DEBUG", "0") == "1"
    port = int(os.environ.get("PORT", "5000"))

    print("=====================================================================")
    print("  SISTEMA DE CONTROL DE INVENTARIO Y POS - MINIMARKET PATTY         ")
    print("  Taller de Sistemas de Información - UTEM 2026                      ")
    print(f"  Base de datos: {db_path}")
    print(f"  Servidor iniciado en: http://127.0.0.1:{port}")
    print("=====================================================================")

    if debug_mode:
        app.run(host="127.0.0.1", port=port, debug=True)
    else:
        from waitress import serve

        serve(app, host="127.0.0.1", port=port, threads=4)
