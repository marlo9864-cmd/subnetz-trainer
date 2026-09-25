# -*- mode: python ; coding: utf-8 -*-
# PyInstaller-Spezifikation für den Subnetz-Trainer.
# Bauen:  pyinstaller SubnetzTrainer.spec
# Ergebnis: dist/SubnetzTrainer.exe (eine Datei, ohne Konsole, mit App-Icon)

import os

from PySide6.QtCore import QLibraryInfo

block_cipher = None

datas = [
    ("assets/fonts/*.ttf", "assets/fonts"),
    ("assets/icon.ico", "assets"),
    ("assets/icon.png", "assets"),
    ("styles/theme.qss", "styles"),
]
# Deutsche Qt-Basisübersetzung (Kontextmenüs, Dialog-Buttons) aus der PySide6-Installation mitnehmen
_qm = os.path.join(QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath), "qtbase_de.qm")
if os.path.exists(_qm):
    datas.append((_qm, "assets/translations"))

a = Analysis(
    ["main.py"],
    pathex=["."],
    binaries=[],
    datas=datas,
    hiddenimports=["PySide6.QtCharts", "PySide6.QtSvg"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    # nicht benötigte Qt-Module aussortieren -> kleinere .exe
    excludes=[
        "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtWebEngineQuick",
        "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtQuickWidgets", "PySide6.QtQuick3D",
        "PySide6.QtMultimedia", "PySide6.QtMultimediaWidgets", "PySide6.QtNetwork",
        "PySide6.QtSql", "PySide6.QtTest", "PySide6.QtXml", "PySide6.QtPdf", "PySide6.QtPdfWidgets",
        "PySide6.Qt3DCore", "PySide6.Qt3DRender", "PySide6.QtBluetooth", "PySide6.QtNfc",
        "PySide6.QtPositioning", "PySide6.QtLocation", "PySide6.QtSensors", "PySide6.QtSerialPort",
        "PySide6.QtRemoteObjects", "PySide6.QtScxml", "PySide6.QtStateMachine", "PySide6.QtTextToSpeech",
        "PySide6.QtWebChannel", "PySide6.QtWebSockets", "PySide6.QtWebView", "PySide6.QtDesigner",
        "PySide6.QtHelp", "PySide6.QtUiTools", "PySide6.QtOpenGL", "PySide6.QtOpenGLWidgets",
        "PySide6.QtSpatialAudio", "PySide6.QtHttpServer", "PySide6.QtGraphs", "PySide6.QtGraphsWidgets",
        "PySide6.QtDataVisualization", "PySide6.QtConcurrent", "PySide6.QtDBus", "PySide6.QtNetworkAuth",
        "PySide6.QtPrintSupport", "PySide6.QtAsyncio", "PySide6.QtExampleIcons",
        "tkinter", "unittest", "pydoc", "xmlrpc",
    ],
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="SubnetzTrainer",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,          # --windowed
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon="assets/icon.ico",
)
