# Changelog / 更新日志

[English](#english-changelog) | [简体中文](#简体中文更新日志) · [README (EN)](README.md) | [README (中文)](README_zh.md)

---

<a id="english-changelog"></a>
## English Changelog

### v1.2.0 — Multilingual, Paragraph Polish, Native OCR, SM-2 & Bilingual UI

#### New Features
- **9-Language Translation & Live Switchers**: Added Auto-Detect + 9 languages (EN, ZH-CN, ZH-TW, JA, KO, FR, DE, ES, RU) with smart auto-flip, native Youdao multilingual dictionary parsing (`ce` / `newjc` / `kc` / `fc`), pair-isolated local caching, and inline `Source ⇄ Target` switchers on both the floating popup card and the main window.
- **Adaptive Paragraph Mode & AI Academic Polish**: Selecting a full sentence or paragraph automatically switches the popup into a 520px Paragraph Translation layout with one-click **Grammar Breakdown**, **Academic Polish**, and **Copy Translation**.
- **Zero-Dependency Native Screenshot OCR (`Alt + S`)**: Added a fullscreen translucent rubber-band snip overlay powered by **Windows WinRT `Windows.Media.Ocr`** and **macOS `Vision` (`VNRecognizeTextRequest`)** with automatic 2× upscaling for small PDF figure labels.
- **SM-2 Spaced Repetition Flashcards**: Non-destructively migrated SQLite `words` table (`sr_interval`, `sr_ease`, `sr_reps`, `next_review_at`), added 3-tier SM-2 ratings (**Again · 10m**, **Hard**, **Good**) with keyboard shortcuts (`Space`, `1/2/3`), and added a live due counter on the main window **Cards** button.
- **Live Bilingual UI (English / 简体中文)**: Added `lumenword/i18n.py` and instant UI language switching in Preferences without restart.
- **macOS Native `AXUIElement` Sentence Capture**: Implemented pure-`ctypes` macOS Accessibility sentence extraction (`AXSelectedTextRange` / `AXValue` / `AXStringForRange`) and real cursor positioning via `CGEventGetLocation`.
- **Custom AI Prompt Templates & GitHub Update Checker**: Added discipline prompt presets (*General*, *Biomedical*, *CS & AI*, *Humanities*, *Custom*) + custom instructions for word lookup and polishing, plus a built-in GitHub Releases semver update checker (`lumenword/updater.py`).

#### Bug Fixes & Polish
- **Deterministic Popup Sizing**: Fixed AI / Detailed mode box-height mismatches by migrating `academic_label` into a scrollable `AcademicScroll` container, setting `Minimum` vertical policies on definition rows, and replacing `adjustSize()` with deterministic `_relayout_popup()` for both growing and shrinking.
- **Popup Dropdown Dismiss Fix**: Clicking an item inside the popup's language dropdown no longer triggers global outside-click dismissal.
- **OCR Capture Hygiene**: Added selection-monitor suppression during OCR drag + a 120ms pre-capture hide delay so tray menus/popups never freeze into screenshots and drag releases never fire duplicate `Ctrl+C` lookups.
- **Flashcards & Styles Polish**: Restored standalone `QLabel#AcademicBox` pill styling in the main window and flashcards; clicking **Cards** now always loads due words from the full vocabulary book even when the sidebar filter is empty.

---

### v1.1.0 — Sub-Millisecond Local Dictionary & Apple HIG Redesign
- Added pure-RAM in-memory dictionary & vocab key index (`< 0.02 ms` hit) and strict 3-stage non-blocking lookup pipeline.
- Redesigned main window into a frameless two-zone macOS-inspired layout with native `WM_NCHITTEST` 8-way resize, sliding segmented control, clickable paper pinning popover, and multi-format wordbook importer (`.txt`, `.json`, `.csv`, `.tsv`).
- Added GitHub Actions workflow for automated Windows `.zip` and macOS `.dmg` releases.

---

<a id="简体中文更新日志"></a>
## 简体中文更新日志

### v1.2.0 — 多语种互译、段落润色、原生截图 OCR、SM-2 复习与双语界面

#### 新增功能
- **9 语种互译与面板实时切换**：支持自动识别及英/简中/繁中/日/韩/法/德/西/俄互译与智能自动反转；适配有道多语种词典（中英 `ce` / 日中 `newjc` / 韩中 `kc` / 法中 `fc`）与语种对隔离缓存；在悬浮卡片、主界面顶栏与设置页均可一键切换或互换语种。
- **自适应段落翻译与 AI 学术润色**：划选整句或整段摘要时自动切换为 520px 段落翻译布局，提供一键 **长难句拆解**、**学术润色** 与 **复制译文**。
- **零依赖原生截图 OCR 查词（`Alt + S`）**：新增全屏毛玻璃框选浮层，Windows 调用原生 WinRT `Windows.Media.Ocr`，macOS 调用原生 `Vision` 框架，小区域自动 2 倍平滑放大，轻松识别扫描版 PDF 与论文图表文字。
- **SM-2 间隔重复抽卡复习**：无损升级数据库新增 SM-2 字段，抽卡优先推送到期词条，支持 **忘记 · 10分钟 (1)** / **模糊 (2)** / **掌握 (3)** 三档评分与空格/数字快捷键，主界面 `抽卡 (N)` 实时展示待复习数量。
- **免重启中英文双语界面**：新增 `lumenword/i18n.py`，在偏好设置中一键切换「简体中文 / English」并即时刷新全应用界面。
- **macOS 原生 `AXUIElement` 自动抓句**：通过纯 `ctypes` 调用 macOS 辅助功能接口实现原生抓句，并接入 `CGEventGetLocation` 获取真实光标坐标。
- **自定义 AI 提示词模板 & GitHub 新版本检查**：内置通用学术、生物医学、计算机与 AI、人文社科与自定义模板，并可在设置页一键检查 GitHub Releases 最新版本。

#### 问题修复与优化
- **彻底修复 AI / 详细模式弹窗尺寸不匹配**：为学术语境区增加自适应滚动容器 `AcademicScroll`，修复多行释义被压扁的问题，并改用确定性 `_relayout_popup()` 确保卡片放大与收缩均严丝合缝。
- **修复浮窗语种下拉菜单误关卡片**：点击伸出卡片边界的语种下拉选项不再触发点击外部关闭弹窗。
- **优化 OCR 截图稳定性**：框选期间屏蔽全局划词拖拽并增加 120ms 隐藏缓冲，避免托盘菜单残影入图或松手触发重复划词。
- **样式与抽卡细节修复**：恢复主界面与抽卡中独立 `AcademicBox` 的淡蓝圆角底框；侧边栏搜索为空时点击「抽卡」依然可正常复习单词本中的到期词条。

---

### v1.1.0 — 毫秒级本地词库与 Apple HIG 视觉重构
- 实现常驻内存本地词库索引（`< 0.02 ms` 命中）与严格三阶段非阻塞查词流水线。
- 重构为 macOS 风格双栏无边框主界面，支持原生 8 方向缩放、滑动分段筛选、固定当前阅读文献与 `.txt`/`.json`/`.csv`/`.tsv` 词库导入。
- 新增 GitHub Actions 双端自动打包工作流，支持云端一键构建 Windows `.zip` 与 macOS `.dmg`。
