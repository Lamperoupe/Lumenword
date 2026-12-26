"""Wordbook & Local Dictionary importer dialog supporting .txt, .json, .csv, and .tsv."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QRadioButton,
    QVBoxLayout,
    QWidget,
)

from lumenword.config import AppConfig
from lumenword.i18n import tr
from lumenword.storage import VocabStorage, parse_wordbook_file
from lumenword.styles import get_palette
from lumenword.ui.glass import apply_acrylic_glass, update_rounded_region
from lumenword.ui.icons import draw_icon


class ImportWordbookDialog(QDialog):
    """Import .txt/.json/.csv/.tsv into Local Fast Dictionary (<2ms lookup) or Personal Vocab Book."""

    imported = Signal(str)

    def __init__(
        self,
        config: AppConfig,
        storage: VocabStorage,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.config = config
        self.storage = storage
        self._records: list[dict[str, Any]] = []
        self._file_path: Path | None = None

        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.resize(580, 540)

        self._build_ui()
        self._refresh_local_dicts()

    def showEvent(self, event) -> None:  # type: ignore[override]
        super().showEvent(event)
        apply_acrylic_glass(self, theme=self.config.theme, enabled=self.config.enable_glass, frameless=True, corner_radius=14)

    def resizeEvent(self, event) -> None:  # type: ignore[override]
        super().resizeEvent(event)
        if self.config.enable_glass and self.isVisible():
            update_rounded_region(self, corner_radius=14)

    def _build_ui(self) -> None:
        p = get_palette(self.config.theme)
        ic = p["icon"]

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        surface = QWidget()
        surface.setObjectName("DialogSurface")
        outer.addWidget(surface)

        root = QVBoxLayout(surface)
        root.setContentsMargins(20, 16, 20, 18)
        root.setSpacing(12)

        ul = self.config.ui_lang
        # Frameless draggable header
        hdr = QHBoxLayout()
        title = QLabel(tr("imp_title", ul))
        title.setStyleSheet("font-size: 15.5px; font-weight: 700; letter-spacing: -0.3px;")
        hdr.addWidget(title)
        hdr.addStretch(1)

        close_btn = QPushButton("")
        close_btn.setObjectName("WinCloseBtn")
        close_btn.setIcon(draw_icon("close", p["icon_muted"], 14))
        close_btn.setFixedSize(28, 28)
        close_btn.clicked.connect(self.reject)
        hdr.addWidget(close_btn)
        root.addLayout(hdr)

        desc = QLabel(tr("imp_desc", ul))
        desc.setWordWrap(True)
        desc.setObjectName("MutedLabel")
        root.addWidget(desc)

        # File picker row
        pick_row = QHBoxLayout()
        pick_row.setSpacing(8)
        self.path_edit = QLineEdit()
        self.path_edit.setReadOnly(True)
        self.path_edit.setPlaceholderText(tr("imp_path_ph", ul))
        pick_row.addWidget(self.path_edit, 1)

        pick_btn = QPushButton(tr("imp_choose", ul))
        pick_btn.setIcon(draw_icon("upload", ic, 13))
        pick_btn.setIconSize(QSize(13, 13))
        pick_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        pick_btn.clicked.connect(self._choose_file)
        pick_row.addWidget(pick_btn)
        root.addLayout(pick_row)

        # Import target mode
        mode_box = QWidget()
        mode_box.setObjectName("SubtleBox")
        ml = QVBoxLayout(mode_box)
        ml.setContentsMargins(12, 10, 12, 10)
        ml.setSpacing(6)

        self.radio_local_dict = QRadioButton(tr("imp_radio_local", ul))
        self.radio_vocab_book = QRadioButton(tr("imp_radio_vocab", ul))
        self.radio_local_dict.setChecked(True)
        grp = QButtonGroup(self)
        grp.addButton(self.radio_local_dict)
        grp.addButton(self.radio_vocab_book)
        ml.addWidget(self.radio_local_dict)
        ml.addWidget(self.radio_vocab_book)

        name_row = QHBoxLayout()
        name_row.setSpacing(8)
        name_lbl = QLabel(tr("imp_name_lbl", ul))
        name_lbl.setObjectName("SectionLabel")
        name_row.addWidget(name_lbl)
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText(tr("imp_name_ph", ul))
        name_row.addWidget(self.name_edit, 1)
        ml.addLayout(name_row)
        root.addWidget(mode_box)

        # Preview section
        self.preview_lbl = QLabel(tr("imp_preview_empty", ul))
        self.preview_lbl.setObjectName("SectionLabel")
        root.addWidget(self.preview_lbl)

        self.preview_list = QListWidget()
        self.preview_list.setFixedHeight(110)
        root.addWidget(self.preview_list)

        # Existing local dictionaries manager
        dict_hdr = QHBoxLayout()
        self.dicts_lbl = QLabel(tr("imp_dicts_hdr", ul))
        self.dicts_lbl.setObjectName("SectionLabel")
        dict_hdr.addWidget(self.dicts_lbl)
        dict_hdr.addStretch(1)
        self.del_dict_btn = QPushButton(tr("imp_del_dict", ul))
        self.del_dict_btn.setObjectName("DangerButton")
        self.del_dict_btn.clicked.connect(self._delete_selected_dict)
        dict_hdr.addWidget(self.del_dict_btn)
        root.addLayout(dict_hdr)

        self.dicts_list = QListWidget()
        self.dicts_list.setFixedHeight(92)
        root.addWidget(self.dicts_list)

        # Footer
        footer = QHBoxLayout()
        self.status_lbl = QLabel("")
        self.status_lbl.setObjectName("MutedLabel")
        footer.addWidget(self.status_lbl, 1)

        cancel_btn = QPushButton(tr("close", ul))
        cancel_btn.clicked.connect(self.reject)
        footer.addWidget(cancel_btn)

        self.import_btn = QPushButton(tr("imp_start", ul))
        self.import_btn.setObjectName("PrimaryButton")
        self.import_btn.setEnabled(False)
        self.import_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.import_btn.clicked.connect(self._do_import)
        footer.addWidget(self.import_btn)
        root.addLayout(footer)

    def mousePressEvent(self, event) -> None:  # type: ignore[override]
        if event.button() == Qt.MouseButton.LeftButton and event.position().y() <= 46:
            wh = self.windowHandle()
            if wh:
                wh.startSystemMove()
                return
        super().mousePressEvent(event)

    def _choose_file(self) -> None:
        path_str, _ = QFileDialog.getOpenFileName(
            self,
            "选择词库或单词本文件",
            "",
            "词库文件 (*.txt *.json *.csv *.tsv);;所有文件 (*.*)",
        )
        if not path_str:
            return
        path = Path(path_str)
        self._file_path = path
        self.path_edit.setText(str(path))
        if not self.name_edit.text().strip():
            self.name_edit.setText(path.stem)

        try:
            self._records = parse_wordbook_file(path)
        except Exception as exc:
            self._records = []
            self.preview_lbl.setText(f"解析失败：{exc}")
            self.preview_list.clear()
            self.import_btn.setEnabled(False)
            return

        self.preview_list.clear()
        self.preview_lbl.setText(f"解析预览：共识别到 {len(self._records)} 个词条（展示前 8 条）")
        for rec in self._records[:8]:
            w = rec.get("word", "")
            ph = f"/{rec['phonetic_us']}/ " if rec.get("phonetic_us") else ""
            m = rec.get("summary") or "；".join(
                f"{d.get('pos', '')} {d.get('meaning', '')}".strip() for d in (rec.get("definitions") or [])
            )
            self.preview_list.addItem(f"{w}  {ph}{m[:70]}")

        self.import_btn.setEnabled(bool(self._records))

    def _refresh_local_dicts(self) -> None:
        self.dicts_list.clear()
        dicts = self.storage.list_local_dicts()
        total = sum(cnt for _, cnt in dicts)
        self.dicts_lbl.setText(f"已导入的本地极速词库（共 {total} 词条）")
        if not dicts:
            item = QListWidgetItem("尚未导入外部词库（在线查过的词也会自动缓存到本地加速）")
            item.setFlags(Qt.ItemFlag.NoItemFlags)
            self.dicts_list.addItem(item)
            self.del_dict_btn.setEnabled(False)
        else:
            for name, cnt in dicts:
                item = QListWidgetItem(f"{name}  ·  {cnt} 词")
                item.setData(Qt.ItemDataRole.UserRole, name)
                self.dicts_list.addItem(item)
            self.del_dict_btn.setEnabled(True)

    def _delete_selected_dict(self) -> None:
        item = self.dicts_list.currentItem()
        if not item:
            return
        name = item.data(Qt.ItemDataRole.UserRole)
        if not name:
            return
        self.storage.delete_local_dict(name)
        self._refresh_local_dicts()
        self.status_lbl.setText(f"已移除词库「{name}」")

    def _do_import(self) -> None:
        if not self._records:
            return
        name = self.name_edit.text().strip() or (self._file_path.stem if self._file_path else "自定义词库")
        if self.radio_local_dict.isChecked():
            imported_cnt, skipped = self.storage.import_to_local_dict(self._records, name)
            msg = f"已导入 {imported_cnt} 词至本地极速词库「{name}」" + (f"（跳过 {skipped} 条无释义）" if skipped else "")
            self._refresh_local_dicts()
        else:
            added, merged, skipped = self.storage.import_to_vocab_book(self._records, default_source=name)
            msg = f"已导入生词本：新增 {added} 词，去重合并 {merged} 词" + (f"，跳过 {skipped}" if skipped else "")

        self.status_lbl.setText(msg)
        self.imported.emit(msg)
