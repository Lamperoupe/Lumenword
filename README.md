<div align="center">

# LumenWord

**A lightweight, zero-latency floating translator & academic vocabulary book for Windows & macOS**

**English** | [简体中文](README_zh.md) · [Changelog / 更新日志](CHANGELOG.md)

[![Version](https://img.shields.io/badge/Version-v1.2.0-007AFF?style=flat-square)](CHANGELOG.md)
[![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20macOS-0A84FF?style=flat-square)](https://github.com)
[![Python](https://img.shields.io/badge/Python-3.13%2B-3776AB?style=flat-square)](https://www.python.org/)
[![Qt](https://img.shields.io/badge/UI-PySide6%20(Apple%20HIG)-41CD52?style=flat-square)](https://doc.qt.io/qtforpython-6/)
[![License](https://img.shields.io/badge/License-MIT-6E6E73?style=flat-square)](LICENSE)

</div>

---

## Why LumenWord?

Traditional translation tools break your reading flow when studying research papers: you look up the same term repeatedly across PDFs, lose the original sentence context, or wait seconds for cloud APIs to respond.

**LumenWord** floats cleanly above **Zotero, Adobe Acrobat, Foxit, Preview, Chrome, Edge, Word, CAJViewer**, and any desktop application — combining **sub-millisecond local dictionary lookups**, **multi-language & paragraph translation**, **native screenshot OCR**, **AI contextual explanations**, and an **SM-2 spaced-repetition vocabulary book**.

---

## Key Features (`v1.2.0`)

### 1. Sub-Millisecond Lookup & 3-Stage Non-Blocking Pipeline
- **Pure-RAM Local Dictionary (< 0.02 ms)**: Import `.txt`, `.json`, `.csv`, or `.tsv` dictionaries/wordlists (e.g., CET-4/6, GRE, domain glossaries). Unsaved words hit an in-memory hash index with **zero SQLite disk I/O** and **zero AI blocking**.
- **Strict 3-Stage Async Architecture**: Stage 1 displays the definition instantly; Stage 2 captures the surrounding sentence asynchronously (**Windows UI Automation** & **macOS native `AXUIElement`**); Stage 3 runs optional AI academic enrichment & sentence analysis in the background.
- **Anti-Race Sentinel Clipboard + PDF Hyphen Healing**: Uses a unique clipboard sentinel probe to eliminate stale/wrong word popups, automatically rejoins PDF line-break hyphens (`regu-\nlation` → `regulation`), and restores your clipboard non-destructively.

### 2. Multi-Language Translation & Live Bilingual UI
- **9-Language Translation**: Supports **Auto-Detect, English, Chinese (Simplified & Traditional), Japanese, Korean, French, German, Spanish, and Russian** with smart auto-flip (e.g., selecting Chinese while target is Chinese automatically translates to English).
- **Inline Language Switchers**: Switch or swap `Source ⇄ Target` directly inside the floating popup card (re-translates immediately in place), the main window header pill, or Preferences.
- **Pair-Isolated Local Caching**: Non-`en→zh` lookups are cached separately per language pair so switching target languages never returns stale definitions.
- **Live Bilingual Interface (English / 简体中文)**: Switch the entire application UI (main window, floating popup, settings, flashcards, import dialog, tray menu) instantly without restarting.

### 3. Adaptive Paragraph Mode & Academic Polish
- **Auto-Switch Layout**: Selecting a full sentence or multi-sentence abstract automatically switches the card to a spacious **520px Paragraph Translation** layout (hiding word-only phonetics/badges).
- **AI Grammar Breakdown & Academic Polish**: One-click **Grammar Breakdown** (main clause, clause hierarchy, key academic phrases) and **Academic Polish** (concise Nature/Science journal style rewrite + improvement notes), plus one-click **Copy Translation**.

### 4. Zero-Dependency Native Screenshot OCR (`Alt + S`)
- **Conquer Scanned PDFs & Figure Legends**: Press `Alt + S` (or click **OCR** in the main window / tray menu) to drag-select any region on screen with a translucent rubber-band overlay.
- **OS-Native OCR Engines**: Uses built-in **Windows WinRT `Windows.Media.Ocr`** and **macOS `Vision` (`VNRecognizeTextRequest`)** with automatic 2× upscaling for tiny labels — zero model downloads and zero bloat. Recognized text flows straight into Word or Paragraph mode.

### 5. SM-2 Spaced Repetition & Paper-Centric Vocabulary Book
- **SM-2 Review Algorithm**: Flashcards prioritize due words and offer 3-tier ratings — **Again (10m)**, **Hard**, and **Good** — with live next-interval previews and keyboard shortcuts (`Space`, `1` / `2` / `3`). The header **Cards** button displays your live due count.
- **Paper Pinning & Deduplication**: Pin your active paper title so every lookup links to that paper automatically; view all papers where a word appeared; automatic academic lemmatization (`analyses → analysis`, `criteria → criterion`) increments encounter counts instead of creating duplicates.
- **Self-Test & Export**: One-click meaning mask mode in the main window, and 1-click export to **CSV (Excel UTF-8 BOM)**, **Anki (`.tsv`)**, and **Markdown (`.md`)**.

### 6. Custom AI Prompt Templates & GitHub Update Checker
- **OpenAI-Compatible Model Discovery**: Works with DeepSeek, OpenAI, Google Gemini, SiliconFlow, or any OpenAI-compatible endpoint — click **Fetch Models** to browse and pick any model on your account.
- **Discipline Prompt Presets & Custom Instructions**: Built-in presets for *General Academic*, *Biomedical & Life Sciences*, *Computer Science & AI*, *Humanities/Social/Legal*, or *Custom* instructions for word lookups and academic polishing.
- **Built-in Release Checker**: Check your GitHub repository's latest release directly from **Preferences → General & Appearance → Updates**.

---

## Installation

### Option 1: Download Prebuilt Releases (Recommended)

Download from the **[Releases](../../releases)** page:
- **Windows**: Download `LumenWord-Windows-x64.zip`, extract, and launch `LumenWord.exe`.
- **macOS**: Download `LumenWord-macOS.dmg` and drag **LumenWord.app** into Applications.
  > **macOS First-Launch Permissions**:
  > 1. **Accessibility** (*System Settings → Privacy & Security → Accessibility*): Required for global selection capture, hotkeys, and native `AXUIElement` sentence extraction.
  > 2. **Screen Recording** (*System Settings → Privacy & Security → Screen Recording*): Required only if you use Screenshot OCR (`Alt + S`).

### Option 2: Run from Source

```bash
git clone https://github.com/<your-username>/LumenWord.git
cd LumenWord

python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS:
# source .venv/bin/activate

pip install -r requirements.txt
python main.py
```
- On Windows, you can also double-click `LumenWord.vbs` (silent background launch) or `run.bat`.

---

## Shortcuts & Quick Guide

| Shortcut / Action | Description |
| --- | --- |
| Select text (drag / double-click) | Show floating icon (hover/click to expand) or direct popup |
| `Alt + Q` *(customizable)* | Instant lookup of current selection (bypasses blacklist) |
| `Alt + S` *(customizable)* | Launch fullscreen Screenshot OCR snip overlay |
| `Esc` | Close floating card or cancel OCR overlay |
| `Space` / `1` / `2` / `3` *(Flashcards)* | Reveal answer / Rate **Again**, **Hard**, **Good** (SM-2) |

---

## Building & GitHub Actions Dual-Platform Releases

This repository includes [`.github/workflows/build-release.yml`](.github/workflows/build-release.yml) for automated cloud builds on both `windows-latest` and `macos-latest`:

- **Automatic Release on Tag**:
  ```bash
  git tag v1.2.0
  git push origin v1.2.0
  ```
  GitHub Actions builds and publishes both `LumenWord-Windows-x64.zip` and `LumenWord-macOS.dmg` to **Releases**.
- **Manual Local Build**:
  - Windows: `packaging\build_win.bat`
  - macOS: `chmod +x packaging/build_mac.sh && ./packaging/build_mac.sh`

---

## Project Structure

```text
LumenWord/
├── main.py                         # App entry point & global controller
├── requirements.txt                # Cross-platform dependencies
├── CHANGELOG.md                    # Bilingual upgrade & release notes
├── lumenword/
│   ├── config.py                   # JSON settings, version & prompt presets
│   ├── i18n.py                     # Live English / Chinese UI dictionary
│   ├── lemmatizer.py               # Academic lemmatizer, script detector & paragraph classifier
│   ├── storage.py                  # SQLite vocab, RAM dict index, SM-2 scheduling & exporters
│   ├── translator.py               # Local / Youdao multilingual / MyMemory / LLM engine
│   ├── ocr.py                      # Native Windows WinRT & macOS Vision OCR
│   ├── updater.py                  # GitHub Releases semver update checker
│   ├── audio.py                    # Cached pronunciation playback + OS TTS fallback
│   ├── win_hooks.py                # Windows UIA & macOS AXUIElement hooks + hotkeys
│   ├── styles.py                   # Apple HIG light/dark QSS stylesheet
│   └── ui/
│       ├── popup_card.py           # Adaptive Word / Paragraph floating translation card
│       ├── ocr_overlay.py          # Fullscreen translucent OCR snip overlay
│       ├── floating_icon.py        # Hover/click floating trigger icon
│       ├── vocab_window.py         # Two-zone vocabulary book & SM-2 flashcard dialog
│       ├── settings_dialog.py      # Preferences (i18n, detail presets, AI prompts, updater)
│       ├── import_dialog.py        # Multi-format dictionary & wordbook importer
│       ├── glass.py                # Windows 10/11 frosted glass & rounded clipping
│       ├── motion.py               # Bezier easing, sliding segmented control & toasts
│       ├── icons.py                # High-DPI vector icon library
│       └── tray.py                 # System tray icon & context menu
└── packaging/
    ├── LumenWord.spec              # Cross-platform PyInstaller spec
    ├── build_win.bat               # Windows build script
    ├── build_mac.sh                # macOS .app & .dmg build script
    └── generate_icons.py           # Vector app icon generator
```

---

## License

Released under the [MIT License](LICENSE). Issues and Pull Requests are welcome!
