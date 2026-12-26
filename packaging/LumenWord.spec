# -*- mode: python ; coding: utf-8 -*-
"""Cross-platform PyInstaller spec for LumenWord (Windows .exe & macOS .app)."""

import os
import sys
from pathlib import Path

project_root = Path(SPECPATH).resolve().parent
is_win = sys.platform == "win32"
is_mac = sys.platform == "darwin"

icon_path = None
if is_win and (project_root / "packaging" / "icon.ico").exists():
    icon_path = str(project_root / "packaging" / "icon.ico")
elif is_mac and (project_root / "packaging" / "icon.icns").exists():
    icon_path = str(project_root / "packaging" / "icon.icns")

hidden_imports = [
    "pynput.keyboard._win32" if is_win else "pynput.keyboard._darwin",
    "pynput.mouse._win32" if is_win else "pynput.mouse._darwin",
]
if is_win:
    hidden_imports += ["uiautomation", "comtypes", "comtypes.client", "comtypes.stream"]

# Exclude heavyweight Qt modules we do NOT use (saves ~220 MB!)
excludes = [
    "PySide6.QtWebEngineCore",
    "PySide6.QtWebEngineWidgets",
    "PySide6.QtWebEngineQuick",
    "PySide6.QtWebChannel",
    "PySide6.QtPdf",
    "PySide6.QtPdfWidgets",
    "PySide6.QtQml",
    "PySide6.QtQuick",
    "PySide6.QtQuickWidgets",
    "PySide6.QtQuick3D",
    "PySide6.Qt3DCore",
    "PySide6.Qt3DRender",
    "PySide6.QtCharts",
    "PySide6.QtDataVisualization",
    "PySide6.QtGraphs",
    "PySide6.QtSql",
    "PySide6.QtOpenGL",
    "PySide6.QtOpenGLWidgets",
    "PySide6.QtSvg",
    "PySide6.QtBluetooth",
    "PySide6.QtNfc",
    "PySide6.QtPositioning",
    "PySide6.QtLocation",
    "PySide6.QtSensors",
    "PySide6.QtSerialPort",
    "PySide6.QtTest",
    "tkinter",
    "unittest",
]

a = Analysis(
    [str(project_root / "main.py")],
    pathex=[str(project_root)],
    binaries=[],
    datas=[],
    hiddenimports=hidden_imports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
)

# Strip unused huge Qt6 WebEngine/Pdf/Qml binaries if PyInstaller pulled any transitively
drop_prefixes = (
    "qt6webengine",
    "qt6pdf",
    "qt6quick",
    "qt6qml",
    "qt63d",
    "qt6charts",
    "qt6graphs",
    "qt6designer",
    "qt6virtualkeyboard",
    "d3dcompiler",
    "opengl32sw",
)
a.binaries = [
    b for b in a.binaries
    if not os.path.basename(b[0]).lower().startswith(drop_prefixes)
]

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="LumenWord",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    icon=icon_path,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="LumenWord",
)

if is_mac:
    app = BUNDLE(
        coll,
        name="LumenWord.app",
        icon=icon_path,
        bundle_identifier="com.lumenword.desktop",
        info_plist={
            "CFBundleDisplayName": "LumenWord",
            "CFBundleShortVersionString": "1.2.0",
            "CFBundleVersion": "1.2.0",
            "NSHighResolutionCapable": True,
            "LSUIElement": False,
            "NSAppleEventsUsageDescription": "LumenWord 需要辅助功能与系统事件权限以捕获划选单词和阅读文献标题。",
        },
    )
