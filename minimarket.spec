# -*- mode: python ; coding: utf-8 -*-
r"""
Especificación PyInstaller (--onedir) para Minimarket Patty.
El modo --onedir arranca mucho más rápido en discos HDD que --onefile.
Compilar con: .\.venv\Scripts\pyinstaller minimarket.spec --noconfirm
"""

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

block_cipher = None

datas = [
    ("frontend", "frontend"),
    ("database/schema.sql", "database"),
    ("database/seed_data.sql", "database"),
]

# Incluir DLLs/archivos de pywebview y pythonnet/clr_loader si corresponden
datas += collect_data_files("webview")
datas += collect_data_files("clr_loader")
datas += collect_data_files("pythonnet")
datas += collect_data_files("reportlab")

hiddenimports = [
    "waitress",
    "webview.platforms.edgechromium",
    "webview.platforms.winforms",
    "googleapiclient.discovery",
    "googleapiclient.http",
    "google_auth_oauthlib.flow",
    "google.auth.transport.requests",
    "google.oauth2.credentials",
]
hiddenimports += collect_submodules("clr_loader")
hiddenimports += collect_submodules("pythonnet")
hiddenimports += collect_submodules("reportlab")

a = Analysis(
    ["desktop.py"],
    pathex=[],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "tkinter",
        "_tkinter",
        "matplotlib",
        "numpy",
        "pandas",
        "scipy",
        "pytest",
        "IPython",
        "jupyter",
        "PyQt5",
        "PyQt6",
        "PySide6",
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="MinimarketPatty",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon="assets/icon.ico",
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="MinimarketPatty",
)
