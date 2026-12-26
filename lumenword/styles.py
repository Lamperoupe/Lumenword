"""Apple macOS HIG unified palette, crisp ClearType typography, and two-zone frosted QSS."""

from __future__ import annotations

import sys

from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import QApplication

_RESOLVED_FONT_STACK: str | None = None


def resolve_font_stack() -> tuple[list[str], str]:
    """Return (ordered_families, css_font_stack) avoiding Qt's Noto Sans SC DemiLight mismatch."""
    global _RESOLVED_FONT_STACK
    available = set(QFontDatabase.families())
    if sys.platform == "darwin":
        candidates = ["SF Pro Text", "PingFang SC", "Helvetica Neue"]
    else:
        # On Windows 10, Segoe UI (Latin) + Microsoft YaHei UI (CJK) guarantees crisp,
        # consistent Regular(400)/Bold(700) weights without Noto Sans SC DemiLight thinness.
        candidates = [
            "Segoe UI Variable",
            "Segoe UI",
            "Microsoft YaHei UI",
        ]
    chosen = [f for f in candidates if f in available]
    if not chosen:
        chosen = ["Segoe UI", "Microsoft YaHei UI"]
    stack = ", ".join(f'"{f}"' for f in chosen) + ", sans-serif"
    _RESOLVED_FONT_STACK = stack
    return chosen, stack


def configure_app_font(app: QApplication) -> None:
    """Configure crisp, high-clarity Apple-like font stack with native ClearType hinting."""
    families, _ = resolve_font_stack()
    font = QFont()
    font.setFamilies(families)
    font.setPixelSize(13)
    font.setWeight(QFont.Weight.Normal)
    font.setStyleStrategy(QFont.StyleStrategy.PreferAntialias | QFont.StyleStrategy.PreferQuality)
    font.setHintingPreference(QFont.HintingPreference.PreferDefaultHinting)
    app.setFont(font)


LIGHT_PALETTE = {
    # Apple macOS Light Mode HIG palette (high contrast, luminous frosted sidebar + pure white canvas)
    "sidebar_glass": "rgba(244, 245, 248, 228)",
    "sidebar_solid": "#F2F2F7",
    "canvas": "#FFFFFF",
    "canvas_alt": "#F9F9FB",
    "popup_glass": "rgba(252, 252, 254, 238)",
    "popup_solid": "#FFFFFF",
    "subtle": "#F5F5F7",
    "subtle_solid": "#F2F2F7",
    "recessed": "rgba(118, 118, 128, 30)",
    "hover": "rgba(0, 0, 0, 14)",
    "pressed": "rgba(0, 0, 0, 24)",
    "selected": "rgba(0, 122, 255, 24)",
    "selected_border": "rgba(0, 122, 255, 60)",
    "border": "rgba(60, 60, 67, 30)",
    "border_strong": "rgba(60, 60, 67, 56)",
    "divider": "rgba(60, 60, 67, 26)",
    # Crisp high-contrast Apple label ink hierarchy (never washed out!)
    "text": "#1D1D1F",
    "text_secondary": "#3C3C43",
    "text_muted": "#636366",
    "icon": "#2C2C2E",
    "icon_muted": "#5A5A60",
    # Unified Apple System Blue CTA & semantic accent
    "cta_bg": "#007AFF",
    "cta_hover": "#0066D6",
    "cta_pressed": "#0055B3",
    "cta_fg": "#FFFFFF",
    "accent": "#007AFF",
    "accent_soft": "rgba(0, 122, 255, 22)",
    "accent_soft_border": "rgba(0, 122, 255, 62)",
    "accent_text": "#005EC4",
    "amber_bg": "rgba(255, 149, 0, 26)",
    "amber_text": "#A84E00",
    "amber_border": "rgba(255, 149, 0, 68)",
    "green_bg": "rgba(52, 199, 89, 24)",
    "green_text": "#1B7A34",
    "green_border": "rgba(52, 199, 89, 68)",
    "danger": "#D70015",
    "danger_soft": "rgba(255, 59, 48, 22)",
    "toast_bg": "rgba(29, 29, 31, 245)",
    "toast_fg": "#FFFFFF",
    "toast_border": "rgba(255, 255, 255, 28)",
}

DARK_PALETTE = {
    # Apple macOS Dark Mode HIG palette
    "sidebar_glass": "rgba(30, 30, 34, 228)",
    "sidebar_solid": "#1E1E22",
    "canvas": "#1C1C1E",
    "canvas_alt": "#242426",
    "popup_glass": "rgba(32, 32, 36, 238)",
    "popup_solid": "#242426",
    "subtle": "#2C2C2E",
    "subtle_solid": "#2C2C2E",
    "recessed": "rgba(118, 118, 128, 56)",
    "hover": "rgba(255, 255, 255, 20)",
    "pressed": "rgba(255, 255, 255, 32)",
    "selected": "rgba(10, 132, 255, 42)",
    "selected_border": "rgba(10, 132, 255, 96)",
    "border": "rgba(255, 255, 255, 26)",
    "border_strong": "rgba(255, 255, 255, 52)",
    "divider": "rgba(255, 255, 255, 22)",
    "text": "#F5F5F7",
    "text_secondary": "#D1D1D6",
    "text_muted": "#98989D",
    "icon": "#E5E5EA",
    "icon_muted": "#AEAEB2",
    "cta_bg": "#0A84FF",
    "cta_hover": "#409CFF",
    "cta_pressed": "#006EE6",
    "cta_fg": "#FFFFFF",
    "accent": "#0A84FF",
    "accent_soft": "rgba(10, 132, 255, 34)",
    "accent_soft_border": "rgba(10, 132, 255, 84)",
    "accent_text": "#64B5FF",
    "amber_bg": "rgba(255, 159, 10, 34)",
    "amber_text": "#FFD06B",
    "amber_border": "rgba(255, 159, 10, 80)",
    "green_bg": "rgba(48, 209, 88, 32)",
    "green_text": "#63E686",
    "green_border": "rgba(48, 209, 88, 80)",
    "danger": "#FF6961",
    "danger_soft": "rgba(255, 69, 58, 34)",
    "toast_bg": "rgba(245, 245, 247, 246)",
    "toast_fg": "#1D1D1F",
    "toast_border": "rgba(0, 0, 0, 20)",
}


def get_palette(theme: str) -> dict[str, str]:
    return DARK_PALETTE if theme == "dark" else LIGHT_PALETTE


def build_menu_stylesheet(theme: str = "light") -> str:
    """Dedicated refined macOS-style stylesheet for popup & system tray QMenus."""
    p = get_palette(theme)
    font_stack = _RESOLVED_FONT_STACK or '"Segoe UI", "Noto Sans SC", "Microsoft YaHei UI", sans-serif'
    return f"""
    QMenu {{
        font-family: {font_stack};
        font-size: 13px;
        background-color: {p['canvas']};
        color: {p['text']};
        border: 1px solid {p['border_strong']};
        border-radius: 10px;
        padding: 5px;
    }}
    QMenu::item {{
        padding: 7px 22px 7px 12px;
        margin: 1px 2px;
        border-radius: 6px;
        color: {p['text']};
        font-weight: 500;
    }}
    QMenu::item:selected {{
        background-color: {p['cta_bg']};
        color: #FFFFFF;
    }}
    QMenu::item:disabled {{
        color: {p['text_muted']};
    }}
    QMenu::icon {{
        padding-left: 6px;
    }}
    QMenu::separator {{
        height: 1px;
        background: {p['divider']};
        margin: 4px 10px;
    }}
    QMenu::indicator {{
        width: 14px;
        height: 14px;
        margin-left: 6px;
    }}
    """


def build_app_stylesheet(theme: str = "light", glass: bool = True) -> str:
    p = get_palette(theme)
    font_stack = _RESOLVED_FONT_STACK or '"Segoe UI", "Noto Sans SC", "Microsoft YaHei UI", sans-serif'
    sidebar_bg = p["sidebar_glass"] if glass else p["sidebar_solid"]
    popup_bg = p["popup_glass"] if glass else p["popup_solid"]

    return f"""
    * {{
        font-family: {font_stack};
    }}

    QMainWindow, QDialog {{
        background: transparent;
        color: {p['text']};
    }}

    QWidget#AppFrame {{
        background: transparent;
        border: 1px solid {p['border']};
        border-radius: 12px;
    }}

    QWidget#DialogSurface {{
        background-color: {p['canvas']};
        border: 1px solid {p['border_strong']};
        border-radius: 14px;
    }}

    QWidget#MacSidebar {{
        background-color: {sidebar_bg};
        border-top-left-radius: 12px;
        border-bottom-left-radius: 12px;
        border-right: 1px solid {p['divider']};
    }}

    QWidget#EditorialPane {{
        background-color: {p['canvas']};
        border-top-right-radius: 12px;
        border-bottom-right-radius: 12px;
    }}

    QWidget#UnifiedHeader {{
        background: transparent;
        border-bottom: 1px solid {p['divider']};
    }}

    QWidget#PaperSubBar {{
        background-color: {p['canvas_alt']};
        border-bottom: 1px solid {p['divider']};
    }}

    QWidget#PopupSurface {{
        background-color: {popup_bg};
        border: 1px solid {p['border_strong']};
        border-radius: 14px;
    }}

    QWidget#CardPanel {{
        background-color: {p['canvas']};
        border: 1px solid {p['border']};
        border-radius: 12px;
    }}

    QWidget#SubtleBox {{
        background-color: {p['subtle']};
        border: 1px solid {p['border']};
        border-radius: 10px;
    }}

    QWidget#ExampleCard {{
        background-color: {p['subtle']};
        border: 1px solid {p['border']};
        border-left: 3px solid {p['accent']};
        border-radius: 9px;
    }}

    QWidget#WordCardItem {{
        background-color: transparent;
        border-radius: 8px;
    }}

    QWidget#SonnerToast {{
        background-color: {p['toast_bg']};
        color: {p['toast_fg']};
        border: 1px solid {p['toast_border']};
        border-radius: 10px;
    }}
    QWidget#SonnerToast QLabel {{
        color: {p['toast_fg']};
    }}

    QLabel {{
        color: {p['text']};
        background: transparent;
    }}

    QLabel#BrandTitle {{
        font-size: 15px;
        font-weight: 700;
        color: {p['text']};
        letter-spacing: -0.3px;
    }}

    QLabel#WordTitle {{
        font-size: 32px;
        font-weight: 700;
        color: {p['text']};
        letter-spacing: -0.8px;
    }}

    QPushButton#RevealCardBtn {{
        background-color: {p['subtle']};
        color: {p['text']};
        border: 1px dashed {p['border_strong']};
        border-radius: 12px;
        padding: 18px 20px;
        font-size: 13.5px;
        font-weight: 600;
    }}
    QPushButton#RevealCardBtn:hover {{
        background-color: {p['accent_soft']};
        color: {p['accent_text']};
        border: 1px solid {p['accent_soft_border']};
    }}

    QPushButton#PaperPillBtn {{
        background-color: {p['subtle']};
        color: {p['text_secondary']};
        border: 1px solid {p['border']};
        border-radius: 14px;
        padding: 4px 11px;
        font-size: 12px;
        font-weight: 500;
    }}
    QPushButton#PaperPillBtn:hover {{
        background-color: {p['hover']};
        color: {p['text']};
        border-color: {p['border_strong']};
    }}
    QPushButton#PaperPillBtn[pinned="true"] {{
        background-color: {p['accent_soft']};
        color: {p['accent_text']};
        border-color: {p['accent_soft_border']};
        font-weight: 600;
    }}

    QLabel#TagPill {{
        background-color: {p['subtle']};
        color: {p['text_secondary']};
        border: 1px solid {p['border']};
        border-radius: 10px;
        padding: 2px 9px;
        font-size: 11.5px;
        font-weight: 500;
    }}

    QLabel#PopupWordTitle {{
        font-size: 20px;
        font-weight: 700;
        color: {p['text']};
        letter-spacing: -0.4px;
    }}

    QLabel#SectionLabel {{
        font-size: 11.5px;
        font-weight: 600;
        color: {p['text_secondary']};
    }}

    QLabel#MutedLabel {{
        font-size: 12px;
        color: {p['text_muted']};
    }}

    QLabel#SecondaryLabel {{
        font-size: 13px;
        color: {p['text_secondary']};
    }}

    QLabel#LemmaPill {{
        background-color: {p['subtle']};
        color: {p['text_secondary']};
        border: 1px solid {p['border']};
        border-radius: 6px;
        padding: 2px 7px;
        font-size: 11px;
        font-weight: 600;
    }}

    QLabel#EncounterBadge {{
        background-color: {p['amber_bg']};
        color: {p['amber_text']};
        border: 1px solid {p['amber_border']};
        border-radius: 8px;
        padding: 2px 8px;
        font-size: 11.5px;
        font-weight: 600;
    }}

    QLabel#SavedBadge {{
        background-color: {p['green_bg']};
        color: {p['green_text']};
        border: 1px solid {p['green_border']};
        border-radius: 8px;
        padding: 2px 8px;
        font-size: 11.5px;
        font-weight: 600;
    }}

    QLabel#SpeedBadge {{
        background-color: {p['accent_soft']};
        color: {p['accent_text']};
        border: 1px solid {p['accent_soft_border']};
        border-radius: 7px;
        padding: 1px 6px;
        font-size: 11px;
        font-weight: 600;
    }}

    QLabel#ModelBadge {{
        background-color: {p['accent_soft']};
        color: {p['accent_text']};
        border: 1px solid {p['accent_soft_border']};
        border-radius: 7px;
        padding: 3px 8px;
        font-size: 11.5px;
        font-weight: 600;
    }}

    QScrollArea#AcademicScroll {{
        background-color: {p['accent_soft']};
        border: 1px solid {p['accent_soft_border']};
        border-radius: 8px;
    }}
    QScrollArea#AcademicScroll QWidget {{
        background: transparent;
    }}
    QLabel#AcademicBox {{
        background-color: {p['accent_soft']};
        color: {p['accent_text']};
        border: 1px solid {p['accent_soft_border']};
        border-radius: 8px;
        padding: 7px 11px;
        font-size: 12.5px;
    }}
    QScrollArea#AcademicScroll QLabel#AcademicBox {{
        background: transparent;
        border: none;
        padding: 0px;
    }}

    QPushButton {{
        background-color: {p['canvas']};
        color: {p['text']};
        border: 1px solid {p['border']};
        border-radius: 8px;
        padding: 5px 11px;
        font-size: 12.5px;
        font-weight: 500;
        outline: none;
    }}
    QPushButton:hover {{
        background-color: {p['hover']};
        border-color: {p['border_strong']};
    }}
    QPushButton:pressed {{
        background-color: {p['pressed']};
    }}
    QPushButton:disabled {{
        color: {p['text_muted']};
        border-color: {p['border']};
    }}

    QPushButton#PrimaryButton {{
        background-color: {p['cta_bg']};
        color: {p['cta_fg']};
        border: 1px solid transparent;
        border-radius: 8px;
        padding: 6px 14px;
        font-weight: 600;
    }}
    QPushButton#PrimaryButton:hover {{
        background-color: {p['cta_hover']};
    }}
    QPushButton#PrimaryButton:pressed {{
        background-color: {p['cta_pressed']};
    }}
    QPushButton#PrimaryButton:disabled {{
        background-color: {p['subtle']};
        color: {p['text_muted']};
    }}

    QPushButton#SuccessButton {{
        background-color: {p['green_bg']};
        color: {p['green_text']};
        border: 1px solid {p['green_border']};
        border-radius: 8px;
        padding: 5px 12px;
        font-weight: 600;
    }}
    QPushButton#SuccessButton:hover {{
        border-color: {p['green_text']};
    }}

    QPushButton#DangerButton {{
        background-color: transparent;
        color: {p['danger']};
        border: 1px solid transparent;
        border-radius: 8px;
        padding: 5px 10px;
        font-weight: 500;
    }}
    QPushButton#DangerButton:hover {{
        background-color: {p['danger_soft']};
    }}

    QPushButton#GhostButton {{
        background-color: transparent;
        color: {p['text_secondary']};
        border: 1px solid transparent;
        border-radius: 7px;
        padding: 4px 8px;
        font-size: 12.2px;
        font-weight: 500;
    }}
    QPushButton#GhostButton:hover {{
        background-color: {p['hover']};
        color: {p['text']};
    }}
    QPushButton#GhostButton:checked {{
        background-color: {p['accent_soft']};
        color: {p['accent_text']};
        border-color: {p['accent_soft_border']};
    }}
    QPushButton#GhostButton:pressed {{
        background-color: {p['pressed']};
    }}

    QPushButton#WinCtrlBtn {{
        background-color: transparent;
        color: {p['icon']};
        border: none;
        border-radius: 6px;
        padding: 0px;
    }}
    QPushButton#WinCtrlBtn:hover {{
        background-color: {p['hover']};
    }}

    QPushButton#WinCloseBtn {{
        background-color: transparent;
        color: {p['icon']};
        border: none;
        border-radius: 6px;
        padding: 0px;
    }}
    QPushButton#WinCloseBtn:hover {{
        background-color: #E81123;
        color: #FFFFFF;
    }}

    QPushButton#IconButton {{
        background-color: transparent;
        color: {p['text_secondary']};
        border: 1px solid transparent;
        border-radius: 7px;
        padding: 4px 6px;
        font-size: 12px;
        font-weight: 500;
    }}
    QPushButton#IconButton:hover {{
        background-color: {p['hover']};
        color: {p['text']};
    }}
    QPushButton#IconButton[active="true"] {{
        background-color: {p['accent_soft']};
        color: {p['accent_text']};
        border-color: {p['accent_soft_border']};
    }}

    QPushButton#PhoneticPill {{
        background-color: {p['subtle']};
        color: {p['text_secondary']};
        border: 1px solid {p['border']};
        border-radius: 12px;
        padding: 3px 10px;
        font-size: 12px;
        font-weight: 500;
    }}
    QPushButton#PhoneticPill:hover {{
        background-color: {p['accent_soft']};
        color: {p['accent_text']};
        border-color: {p['accent_soft_border']};
    }}

    QPushButton#SmallChip {{
        background-color: {p['canvas']};
        color: {p['text_secondary']};
        border: 1px solid {p['border']};
        border-radius: 7px;
        padding: 3px 9px;
        font-size: 11.5px;
        font-weight: 500;
    }}
    QPushButton#SmallChip:hover {{
        background-color: {p['hover']};
        color: {p['text']};
        border-color: {p['border_strong']};
    }}
    QPushButton#SmallChip:checked {{
        background-color: {p['accent_soft']};
        color: {p['accent_text']};
        border-color: {p['accent_soft_border']};
    }}

    QLineEdit#MacSearch {{
        background-color: {p['recessed']};
        color: {p['text']};
        border: 1px solid transparent;
        border-radius: 8px;
        padding: 5px 10px;
        font-size: 12.5px;
    }}
    QLineEdit#MacSearch:focus {{
        background-color: {p['canvas']};
        border: 1.5px solid {p['accent']};
    }}

    QLineEdit, QPlainTextEdit, QTextEdit, QComboBox, QSpinBox {{
        background-color: {p['input_bg'] if 'input_bg' in p else p['canvas']};
        color: {p['text']};
        border: 1px solid {p['border']};
        border-radius: 8px;
        padding: 5px 9px;
        font-size: 12.5px;
        selection-background-color: {p['accent']};
        selection-color: #FFFFFF;
    }}
    QPlainTextEdit {{
        padding: 5px 4px 5px 8px;
    }}
    QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus, QComboBox:focus {{
        border: 1.5px solid {p['accent']};
    }}

    QComboBox#LangMiniCombo {{
        background-color: {p['subtle']};
        color: {p['text_secondary']};
        border: 1px solid {p['border']};
        border-radius: 7px;
        padding: 1px 6px 1px 8px;
        font-size: 11.5px;
        font-weight: 500;
        min-height: 22px;
        max-height: 24px;
    }}
    QComboBox#LangMiniCombo:hover {{
        background-color: {p['hover']};
        color: {p['text']};
        border-color: {p['border_strong']};
    }}
    QComboBox#LangMiniCombo::drop-down {{
        border: none;
        width: 16px;
    }}

    QComboBox::drop-down {{
        border: none;
        width: 20px;
    }}
    QComboBox QAbstractItemView {{
        background-color: {p['canvas']};
        color: {p['text']};
        border: 1px solid {p['border_strong']};
        border-radius: 8px;
        padding: 4px;
        selection-background-color: {p['accent']};
        selection-color: #FFFFFF;
    }}

    QListWidget#SidebarList {{
        background: transparent;
        border: none;
        outline: none;
        padding: 2px 0px;
    }}
    QListWidget#SidebarList::item {{
        border-radius: 8px;
        padding: 0px;
        margin: 1px 0px;
        border: 1px solid transparent;
    }}
    QListWidget#SidebarList::item:selected {{
        background-color: {p['selected']};
        border: 1px solid {p['selected_border']};
        color: {p['text']};
    }}
    QListWidget#SidebarList::item:hover:!selected {{
        background-color: {p['hover']};
    }}

    QListWidget {{
        background-color: {p['canvas']};
        border: 1px solid {p['border']};
        border-radius: 10px;
        outline: none;
        padding: 4px;
    }}
    QListWidget::item {{
        border-radius: 7px;
        padding: 5px 8px;
    }}
    QListWidget::item:selected {{
        background-color: {p['selected']};
        color: {p['text']};
    }}

    QTabWidget::pane {{
        border: 1px solid {p['border']};
        border-radius: 11px;
        background-color: {p['canvas']};
        padding: 12px;
    }}
    QTabBar::tab {{
        background: transparent;
        color: {p['text_secondary']};
        padding: 6px 13px;
        margin-right: 4px;
        border-radius: 7px;
        font-weight: 500;
        font-size: 12.5px;
    }}
    QTabBar::tab:hover:!selected {{
        background: {p['hover']};
        color: {p['text']};
    }}
    QTabBar::tab:selected {{
        background: {p['cta_bg']};
        color: {p['cta_fg']};
        font-weight: 600;
    }}

    QCheckBox {{
        color: {p['text']};
        spacing: 7px;
        font-size: 12.5px;
    }}

    {build_menu_stylesheet(theme)}

    QSplitter::handle {{
        background: transparent;
    }}

    QScrollArea {{
        border: none;
        background: transparent;
    }}
    QScrollArea > QWidget > QWidget {{
        background: transparent;
    }}

    QScrollBar:vertical {{
        background: transparent;
        width: 7px;
        margin: 3px 1px;
    }}
    QScrollBar::handle:vertical {{
        background: {p['border_strong']};
        border-radius: 3px;
        min-height: 20px;
    }}
    QScrollBar::handle:vertical:hover {{
        background: {p['text_muted']};
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0px;
    }}
    """
