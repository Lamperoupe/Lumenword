"""Refined Apple-style system tray icon & context menu with crisp vector icons."""

from __future__ import annotations

from PySide6.QtCore import QObject, QRectF, Qt, Signal
from PySide6.QtGui import QAction, QActionGroup, QColor, QFont, QIcon, QLinearGradient, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from lumenword.config import AppConfig
from lumenword.i18n import tr
from lumenword.styles import build_menu_stylesheet, get_palette
from lumenword.ui.icons import draw_icon


def create_app_icon(active: bool = True) -> QIcon:
    """Render a crisp Apple-style monochrome vector emblem for window & system tray."""
    size = 64
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pm)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    rect = QRectF(4, 4, size - 8, size - 8)
    path = QPainterPath()
    path.addRoundedRect(rect, 16, 16)

    grad = QLinearGradient(rect.topLeft(), rect.bottomRight())
    if active:
        grad.setColorAt(0.0, QColor("#2C2C2E"))
        grad.setColorAt(1.0, QColor("#111113"))
    else:
        grad.setColorAt(0.0, QColor("#8E8E93"))
        grad.setColorAt(1.0, QColor("#636366"))

    painter.fillPath(path, grad)

    painter.setPen(QColor("#FFFFFF"))
    font = QFont("Segoe UI", 28, QFont.Weight.Bold)
    painter.setFont(font)
    painter.drawText(rect.adjusted(-3, 0, 0, 1), Qt.AlignmentFlag.AlignCenter, "L")

    # Apple System Blue accent dot
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#0A84FF") if active else QColor("#D1D1D6"))
    painter.drawEllipse(QRectF(42, 13, 8, 8))
    painter.end()
    return QIcon(pm)


class TrayManager(QObject):
    """System tray controller with refined macOS-inspired menu and crisp vector icons."""

    open_vocab = Signal()
    open_import = Signal()
    ocr_requested = Signal()
    toggle_enabled = Signal()
    mode_changed = Signal(str)
    open_settings = Signal()
    quit_app = Signal()

    def __init__(self, config: AppConfig, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.config = config
        self.tray = QSystemTrayIcon(create_app_icon(config.enabled), self)
        self.tray.activated.connect(self._on_activated)

        self.menu = QMenu()
        self.menu.setWindowFlags(
            self.menu.windowFlags()
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.NoDropShadowWindowHint
        )
        self.menu.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

        self.act_status = QAction("LumenWord · 运行中", self)
        self.act_status.setEnabled(False)
        self.menu.addAction(self.act_status)
        self.menu.addSeparator()

        self.act_open = QAction("打开单词本", self)
        self.act_open.triggered.connect(self.open_vocab.emit)
        self.menu.addAction(self.act_open)

        self.act_ocr = QAction("截图 OCR 查词", self)
        self.act_ocr.triggered.connect(self.ocr_requested.emit)
        self.menu.addAction(self.act_ocr)

        self.act_toggle = QAction("暂停划词监听", self)
        self.act_toggle.triggered.connect(self.toggle_enabled.emit)
        self.menu.addAction(self.act_toggle)

        self.act_import = QAction("导入词库 / 单词本", self)
        self.act_import.triggered.connect(self.open_import.emit)
        self.menu.addAction(self.act_import)

        self.menu.addSeparator()

        self.mode_menu = QMenu("划词触发方式", self.menu)
        self.mode_menu.setWindowFlags(
            self.mode_menu.windowFlags()
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.NoDropShadowWindowHint
        )
        self.mode_menu.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self._mode_group = QActionGroup(self)
        self._mode_actions: dict[str, QAction] = {}
        for mode_key, label in [
            ("icon", "迷你图标（推荐，防误触）"),
            ("direct", "划词后直接弹出卡片"),
            ("hotkey", "仅快捷键触发"),
        ]:
            act = QAction(label, self, checkable=True)
            act.triggered.connect(lambda _=False, m=mode_key: self.mode_changed.emit(m))
            self._mode_group.addAction(act)
            self.mode_menu.addAction(act)
            self._mode_actions[mode_key] = act
        self.menu.addMenu(self.mode_menu)

        self.act_settings = QAction("偏好设置", self)
        self.act_settings.triggered.connect(self.open_settings.emit)
        self.menu.addAction(self.act_settings)

        self.menu.addSeparator()

        self.act_quit = QAction("退出 LumenWord", self)
        self.act_quit.triggered.connect(self.quit_app.emit)
        self.menu.addAction(self.act_quit)

        self.tray.setContextMenu(self.menu)
        self.sync_state()

    def show(self) -> None:
        self.tray.show()

    def hide(self) -> None:
        self.tray.hide()

    def notify(self, title: str, message: str) -> None:
        self.tray.showMessage(title, message, self.tray.icon(), 2600)

    def sync_state(self) -> None:
        p = get_palette(self.config.theme)
        ic = p["icon"]

        qss = build_menu_stylesheet(self.config.theme)
        self.menu.setStyleSheet(qss)
        self.mode_menu.setStyleSheet(qss)

        ul = self.config.ui_lang
        self.tray.setIcon(create_app_icon(self.config.enabled))
        self.act_open.setText(tr("tray_open_vocab", ul))
        self.act_ocr.setText(tr("ocr_tray", ul))
        self.act_import.setText(tr("tray_import", ul))
        self.mode_menu.setTitle(tr("tray_mode_menu", ul))
        self._mode_actions["icon"].setText(tr("tray_mode_icon", ul))
        self._mode_actions["direct"].setText(tr("tray_mode_direct", ul))
        self._mode_actions["hotkey"].setText(tr("tray_mode_hotkey", ul))
        self.act_settings.setText(tr("tray_settings", ul))
        self.act_quit.setText(tr("tray_quit", ul))

        self.act_open.setIcon(draw_icon("book", ic, 14))
        self.act_ocr.setIcon(draw_icon("scan", p["accent"], 14))
        self.act_import.setIcon(draw_icon("upload", ic, 14))
        self.mode_menu.setIcon(draw_icon("sparkles", p["accent"], 14))
        self.act_settings.setIcon(draw_icon("sliders", ic, 14))
        self.act_quit.setIcon(draw_icon("close", p["danger"], 14))

        if self.config.enabled:
            self.act_status.setText(tr("tray_running", ul))
            self.act_toggle.setText(tr("tray_pause", ul))
            self.act_toggle.setIcon(draw_icon("pause", p["amber_text"], 14))
            self.tray.setToolTip(tr("tray_tip_running", ul))
        else:
            self.act_status.setText(tr("tray_paused", ul))
            self.act_toggle.setText(tr("tray_resume", ul))
            self.act_toggle.setIcon(draw_icon("play", p["green_text"], 14))
            self.tray.setToolTip(tr("tray_tip_paused", ul))

        act = self._mode_actions.get(self.config.trigger_mode)
        if act:
            act.setChecked(True)

    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self.open_vocab.emit()
