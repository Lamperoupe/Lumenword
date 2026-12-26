"""LumenWord entry point and application controller."""

from __future__ import annotations

import sys
import threading

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtGui import QCursor
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication

from lumenword.audio import AudioPlayer
from lumenword.config import AppConfig
from lumenword.i18n import tr
from lumenword.ocr import recognize_qpixmap
from lumenword.storage import VocabStorage
from lumenword.styles import build_app_stylesheet, configure_app_font
from lumenword.translator import TranslationService
from lumenword.ui.floating_icon import FloatingTriggerIcon
from lumenword.ui.ocr_overlay import OcrSnipOverlay
from lumenword.ui.popup_card import TranslationPopup
from lumenword.ui.settings_dialog import SettingsDialog
from lumenword.ui.tray import TrayManager, create_app_icon
from lumenword.ui.vocab_window import VocabWindow
from lumenword.win_hooks import SelectionMonitor

SINGLE_INSTANCE_KEY = "LumenWord_SingleInstance_Socket_v1"


class AppController(QObject):
    """Wires global selection monitor, floating icon, OCR snip overlay, popup card, vocab book, and tray."""

    _ocr_done = Signal(str, str, int, int)

    def __init__(self, app: QApplication) -> None:
        super().__init__()
        self.app = app
        self.config = AppConfig.load()
        self.storage = VocabStorage()
        self.translator = TranslationService(self.config)
        self.audio = AudioPlayer(self)

        # Pending selection: (text, context_sentence, lx, ly, source)
        self._pending_selection: tuple[str, str, int, int, str] | None = None
        self._ocr_overlay: OcrSnipOverlay | None = None

        self.app.setApplicationName("LumenWord")
        self.app.setQuitOnLastWindowClosed(False)
        self.app.setWindowIcon(create_app_icon(True))
        configure_app_font(self.app)

        # Core UI widgets
        self.floating_icon = FloatingTriggerIcon(
            hover_to_expand=self.config.hover_to_expand,
            theme=self.config.theme,
            ui_lang=self.config.ui_lang,
        )
        self.popup = TranslationPopup(
            config=self.config,
            storage=self.storage,
            translator=self.translator,
            audio=self.audio,
        )
        self.vocab_window = VocabWindow(
            config=self.config,
            storage=self.storage,
            translator=self.translator,
            audio=self.audio,
        )
        self.tray = TrayManager(self.config, self)
        self.monitor = SelectionMonitor(self.config, self)

        self._apply_theme()
        self._connect_signals()

        self.tray.show()
        self.monitor.start()

    def _connect_signals(self) -> None:
        self.monitor.selection_captured.connect(self._on_selection_captured)
        self.monitor.context_sentence_ready.connect(self._on_context_sentence_ready)
        self.monitor.ocr_hotkey_triggered.connect(self.start_ocr_capture)
        self.monitor.global_click.connect(self._on_global_click)
        self._ocr_done.connect(self._on_ocr_finished)

        self.floating_icon.triggered.connect(self._expand_pending_selection)

        self.popup.vocab_changed.connect(self.vocab_window.refresh_all)
        self.popup.open_vocab_requested.connect(self.show_vocab_window)
        self.popup.pinned_paper_changed.connect(lambda _p: self.vocab_window.sync_pinned_paper_bar())
        self.popup.language_changed.connect(lambda _s, _t: self.vocab_window.sync_language_pill())

        self.vocab_window.open_settings_requested.connect(self.open_settings)
        self.vocab_window.toggle_enabled_requested.connect(self.toggle_enabled)
        self.vocab_window.quick_lookup_requested.connect(self._on_quick_lookup)
        self.vocab_window.pinned_paper_changed.connect(lambda _p: self.popup.sync_pinned_paper_ui())
        self.vocab_window.language_changed.connect(lambda _s, _t: self.popup.sync_language_ui())
        self.vocab_window.ocr_requested.connect(self.start_ocr_capture)

        self.tray.open_vocab.connect(self.show_vocab_window)
        self.tray.ocr_requested.connect(self.start_ocr_capture)
        self.tray.open_import.connect(self._open_import_from_tray)
        self.tray.toggle_enabled.connect(self.toggle_enabled)
        self.tray.mode_changed.connect(self._on_mode_changed)
        self.tray.open_settings.connect(self.open_settings)
        self.tray.quit_app.connect(self.quit_application)

    def _apply_theme(self) -> None:
        self.app.setStyleSheet(build_app_stylesheet(self.config.theme, glass=self.config.enable_glass))
        self.floating_icon.set_preferences(
            self.config.hover_to_expand, self.config.theme, ui_lang=self.config.ui_lang
        )
        self.popup.apply_theme(self.config.theme, self.config.enable_glass)
        self.vocab_window.apply_glass_effect()
        self.vocab_window.update_enabled_indicator()
        self.vocab_window.refresh_list()
        self.tray.sync_state()

    def _open_import_from_tray(self) -> None:
        self.show_vocab_window()
        self.vocab_window.open_import_dialog()

    def show_vocab_window(self) -> None:
        self.vocab_window.refresh_all()
        self.vocab_window.showNormal()
        self.vocab_window.raise_()
        self.vocab_window.activateWindow()

    def toggle_enabled(self) -> None:
        self.config.enabled = not self.config.enabled
        self.config.save()
        self.tray.sync_state()
        self.vocab_window.update_enabled_indicator()
        if not self.config.enabled:
            self.floating_icon.hide()

    def _on_mode_changed(self, mode: str) -> None:
        self.config.trigger_mode = mode
        self.config.save()
        self.tray.sync_state()

    def open_settings(self) -> None:
        dlg = SettingsDialog(self.config, self.translator, self.vocab_window)
        dlg.settings_saved.connect(self._on_settings_saved)
        dlg.open_import_requested.connect(self.vocab_window.open_import_dialog)
        dlg.exec()

    def _on_settings_saved(self) -> None:
        self._apply_theme()
        self.popup.apply_ui_language()
        self.popup.sync_language_ui()
        self.popup.refresh_detail_preferences()
        self.vocab_window.apply_ui_language()
        self.vocab_window.sync_language_pill()
        self.tray.sync_state()
        self.monitor.reload_hotkey()

    def _on_selection_captured(
        self,
        text: str,
        context_sentence: str,
        _phys_x: int,
        _phys_y: int,
        source: str,
        _process_name: str,
        force_direct: bool,
    ) -> None:
        # Use Qt logical cursor coordinates for accurate placement across any DPI scaling
        pos = QCursor.pos()
        lx, ly = pos.x(), pos.y()

        if force_direct or self.config.trigger_mode == "direct":
            self.floating_icon.hide()
            self._pending_selection = None
            # Keyboard shortcut (force_direct) opens instantaneously (0ms) per Emil's frequency rule
            self.popup.lookup_and_show(
                text,
                lx,
                ly,
                source=source,
                context_sentence=context_sentence,
                animate=not force_direct,
            )
        else:
            self._pending_selection = (text, context_sentence, lx, ly, source)
            self.floating_icon.show_near(lx, ly)

    def _on_context_sentence_ready(self, word: str, sentence: str) -> None:
        # Attach asynchronously extracted sentence to pending selection OR live popup
        if self._pending_selection and self._pending_selection[0].strip().lower() == word.strip().lower():
            t, _old_s, lx, ly, src = self._pending_selection
            self._pending_selection = (t, sentence, lx, ly, src)
        self.popup.attach_context_sentence(word, sentence)

    def _expand_pending_selection(self) -> None:
        if not self._pending_selection:
            return
        text, context_sentence, lx, ly, source = self._pending_selection
        self._pending_selection = None
        self.popup.lookup_and_show(
            text, lx, ly, source=source, context_sentence=context_sentence, animate=True
        )

    def _on_quick_lookup(self, text: str) -> None:
        pos = QCursor.pos()
        src = (self.config.pinned_paper or "").strip() or "手动查词"
        # Keyboard Enter trigger: 0ms instant open
        self.popup.lookup_and_show(text, pos.x(), pos.y(), source=src, animate=False)

    def start_ocr_capture(self) -> None:
        self.floating_icon.hide()
        self.popup.hide_popup()
        self._pending_selection = None
        self.monitor.set_suppressed(True)
        if self._ocr_overlay is not None:
            self._ocr_overlay.hide()
            self._ocr_overlay.deleteLater()
        self._ocr_overlay = OcrSnipOverlay(ui_lang=self.config.ui_lang)
        self._ocr_overlay.region_captured.connect(self._on_ocr_region_captured)
        self._ocr_overlay.cancelled.connect(self._on_ocr_cancelled)
        # Brief 120ms yield so tray context menu / popup fully vanish before screen grab
        QTimer.singleShot(
            120,
            lambda ov=self._ocr_overlay: ov.start_capture() if ov is self._ocr_overlay else None,
        )

    def _on_ocr_cancelled(self) -> None:
        self.monitor.set_suppressed(False)
        self.monitor.suppress_for(0.4)

    def _on_ocr_region_captured(self, pixmap, gx: int, gy: int) -> None:
        self.monitor.set_suppressed(False)
        self.monitor.suppress_for(0.4)
        src_lang = self.config.source_lang
        tgt_lang = self.config.target_lang
        ui_lang = self.config.ui_lang

        def _worker() -> None:
            text, err = recognize_qpixmap(
                pixmap, source_lang=src_lang, target_lang=tgt_lang, ui_lang=ui_lang
            )
            self._ocr_done.emit(text, err, gx, gy)

        threading.Thread(target=_worker, daemon=True).start()

    def _on_ocr_finished(self, text: str, err: str, gx: int, gy: int) -> None:
        if text:
            src = (self.config.pinned_paper or "").strip() or "OCR"
            self.popup.lookup_and_show(text, gx, gy, source=src, animate=True)
        else:
            msg = err or tr("ocr_empty", self.config.ui_lang)
            if self.vocab_window.isVisible():
                self.vocab_window.toast.show_message(msg, kind="neutral")
            else:
                self.tray.notify("LumenWord OCR", msg)

    def _on_global_click(self, _phys_x: int, _phys_y: int) -> None:
        pos = QCursor.pos()
        lx, ly = pos.x(), pos.y()

        if self.floating_icon.isVisible() and not self.floating_icon.contains_global_point(lx, ly):
            self.floating_icon.hide()
            self._pending_selection = None

        if (
            self.popup.isVisible()
            and not self.popup.is_pinned()
            and not self.popup.contains_global_point(lx, ly)
        ):
            self.popup.hide_popup()

    def quit_application(self) -> None:
        self.monitor.stop()
        self.floating_icon.hide()
        self.popup.hide()
        self.tray.hide()
        self.vocab_window.set_really_quit()
        self.vocab_window.close()
        self.app.quit()


def _notify_existing_instance() -> bool:
    sock = QLocalSocket()
    sock.connectToServer(SINGLE_INSTANCE_KEY)
    if sock.waitForConnected(200):
        sock.write(b"SHOW")
        sock.flush()
        sock.waitForBytesWritten(200)
        sock.disconnectFromServer()
        return True
    return False


def main() -> int:
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)

    # Single-instance guard
    if _notify_existing_instance():
        return 0

    QLocalServer.removeServer(SINGLE_INSTANCE_KEY)
    server = QLocalServer()
    server.listen(SINGLE_INSTANCE_KEY)

    controller = AppController(app)

    def _on_new_connection() -> None:
        conn = server.nextPendingConnection()
        if conn:
            conn.close()
        controller.show_vocab_window()

    server.newConnection.connect(_on_new_connection)

    # Show vocabulary book on first launch unless launched with --tray
    if "--tray" not in sys.argv:
        controller.show_vocab_window()
    else:
        controller.tray.notify("LumenWord 已在后台运行", "在任意文献软件中划词即可实时翻译")

    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
