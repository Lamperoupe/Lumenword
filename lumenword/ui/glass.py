"""Cross-platform (Windows 10/11 & macOS) frosted glass helper with smooth 60fps dragging."""

from __future__ import annotations

import sys

from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QWidget

IS_WIN = sys.platform == "win32"

if IS_WIN:
    import ctypes
    import ctypes.wintypes as wt

    user32 = ctypes.windll.user32
    dwmapi = ctypes.windll.dwmapi
    gdi32 = ctypes.windll.gdi32

    class ACCENT_POLICY(ctypes.Structure):
        _fields_ = [
            ("AccentState", ctypes.c_int),
            ("AccentFlags", ctypes.c_int),
            ("GradientColor", ctypes.c_uint32),
            ("AnimationId", ctypes.c_int),
        ]

    class WINDOWCOMPOSITIONATTRIBDATA(ctypes.Structure):
        _fields_ = [
            ("Attribute", ctypes.c_int),
            ("Data", ctypes.POINTER(ACCENT_POLICY)),
            ("SizeOfData", ctypes.c_size_t),
        ]

    class MARGINS(ctypes.Structure):
        _fields_ = [
            ("cxLeftWidth", ctypes.c_int),
            ("cxRightWidth", ctypes.c_int),
            ("cyTopHeight", ctypes.c_int),
            ("cyBottomHeight", ctypes.c_int),
        ]

    WCA_ACCENT_POLICY = 19
    ACCENT_DISABLED = 0
    ACCENT_ENABLE_BLURBEHIND = 3

    DWMWA_USE_IMMERSIVE_DARK_MODE = 20
    DWMWA_WINDOW_CORNER_PREFERENCE = 33
    DWMWA_SYSTEMBACKDROP_TYPE = 38
    DWMWCP_ROUND = 2
    DWMSBT_NONE = 1
    DWMSBT_TRANSIENTWINDOW = 3


def _win_build() -> int:
    if not IS_WIN:
        return 0
    try:
        return int(sys.getwindowsversion().build)
    except Exception:
        return 0


def set_titlebar_dark_mode(widget: QWidget, dark: bool) -> None:
    if not IS_WIN:
        return
    try:
        hwnd = int(widget.winId())
        val = ctypes.c_int(1 if dark else 0)
        dwmapi.DwmSetWindowAttribute(
            wt.HWND(hwnd),
            ctypes.c_uint(DWMWA_USE_IMMERSIVE_DARK_MODE),
            ctypes.byref(val),
            ctypes.sizeof(val),
        )
    except Exception:
        pass


def _set_wca_accent(hwnd: int, accent_state: int) -> None:
    if not IS_WIN:
        return
    policy = ACCENT_POLICY()
    policy.AccentState = accent_state
    policy.AccentFlags = 0
    policy.GradientColor = 0
    policy.AnimationId = 0

    data = WINDOWCOMPOSITIONATTRIBDATA()
    data.Attribute = WCA_ACCENT_POLICY
    data.Data = ctypes.pointer(policy)
    data.SizeOfData = ctypes.sizeof(policy)
    try:
        user32.SetWindowCompositionAttribute(wt.HWND(hwnd), ctypes.byref(data))
    except Exception:
        pass


def apply_acrylic_glass(
    widget: QWidget,
    theme: str = "light",
    enabled: bool = True,
    frameless: bool = False,
    corner_radius: int = 16,
) -> None:
    """Apply smooth, lag-free native frosted glass on Windows and clean translucency on macOS."""
    if not IS_WIN:
        widget.setWindowOpacity(0.96 if enabled else 1.0)
        return

    dark = theme == "dark"
    set_titlebar_dark_mode(widget, dark)

    try:
        hwnd = int(widget.winId())
    except Exception:
        return

    build = _win_build()

    if not enabled:
        _set_wca_accent(hwnd, ACCENT_DISABLED)
        if build >= 22621:
            try:
                val = ctypes.c_int(DWMSBT_NONE)
                dwmapi.DwmSetWindowAttribute(
                    wt.HWND(hwnd),
                    ctypes.c_uint(DWMWA_SYSTEMBACKDROP_TYPE),
                    ctypes.byref(val),
                    ctypes.sizeof(val),
                )
            except Exception:
                pass
        if frameless:
            try:
                user32.SetWindowRgn(wt.HWND(hwnd), None, True)
            except Exception:
                pass
        return

    try:
        margins = MARGINS(-1, -1, -1, -1)
        dwmapi.DwmExtendFrameIntoClientArea(wt.HWND(hwnd), ctypes.byref(margins))
    except Exception:
        pass

    if build >= 22000:
        try:
            pref = ctypes.c_int(DWMWCP_ROUND)
            dwmapi.DwmSetWindowAttribute(
                wt.HWND(hwnd),
                ctypes.c_uint(DWMWA_WINDOW_CORNER_PREFERENCE),
                ctypes.byref(pref),
                ctypes.sizeof(pref),
            )
        except Exception:
            pass

    if build >= 22621:
        try:
            backdrop = ctypes.c_int(DWMSBT_TRANSIENTWINDOW)
            dwmapi.DwmSetWindowAttribute(
                wt.HWND(hwnd),
                ctypes.c_uint(DWMWA_SYSTEMBACKDROP_TYPE),
                ctypes.byref(backdrop),
                ctypes.sizeof(backdrop),
            )
        except Exception:
            _set_wca_accent(hwnd, ACCENT_ENABLE_BLURBEHIND)
    else:
        _set_wca_accent(hwnd, ACCENT_ENABLE_BLURBEHIND)

    if frameless and build < 22000 and corner_radius > 0:
        update_rounded_region(widget, corner_radius)


def paint_glass_background(widget: QWidget, theme: str = "light", enabled: bool = True) -> None:
    """Paint a smooth translucent porcelain/obsidian tint over the live blur backdrop."""
    painter = QPainter(widget)
    if IS_WIN:
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
    if enabled and IS_WIN:
        col = QColor(14, 15, 19, 194) if theme == "dark" else QColor(246, 246, 248, 196)
    else:
        col = QColor(16, 17, 21, 246 if enabled else 255) if theme == "dark" else QColor(245, 245, 247, 246 if enabled else 255)
    painter.fillRect(widget.rect(), col)
    painter.end()


def update_rounded_region(widget: QWidget, corner_radius: int = 16) -> None:
    """Clip a frameless Windows 10 HWND to rounded corners in physical pixels."""
    if not IS_WIN or _win_build() >= 22000:
        return
    try:
        hwnd = int(widget.winId())
        dpr = float(widget.devicePixelRatioF() or 1.0)
        w = max(1, int(round(widget.width() * dpr)))
        h = max(1, int(round(widget.height() * dpr)))
        r = max(2, int(round(corner_radius * 2 * dpr)))
        rgn = gdi32.CreateRoundRectRgn(0, 0, w + 1, h + 1, r, r)
        if rgn:
            user32.SetWindowRgn(wt.HWND(hwnd), rgn, True)
    except Exception:
        pass
