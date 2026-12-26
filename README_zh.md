<div align="center">

# LumenWord

**专为学术文献阅读打造的零延迟跨软件划词翻译与智能单词本（Windows & macOS）**

[English](README.md) | **简体中文** · [更新日志 / Changelog](CHANGELOG.md)

[![Version](https://img.shields.io/badge/Version-v1.2.0-007AFF?style=flat-square)](CHANGELOG.md)
[![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20macOS-0A84FF?style=flat-square)](https://github.com)
[![Python](https://img.shields.io/badge/Python-3.13%2B-3776AB?style=flat-square)](https://www.python.org/)
[![Qt](https://img.shields.io/badge/UI-PySide6%20(Apple%20HIG)-41CD52?style=flat-square)](https://doc.qt.io/qtforpython-6/)
[![License](https://img.shields.io/badge/License-MIT-6E6E73?style=flat-square)](LICENSE)

</div>

---

## 为什么做 LumenWord？

阅读英文科研文献时，普通翻译工具往往会打断阅读流：查完就忘、同一篇论文反复查同一个词、缺乏当前原句语境释义、扫描版 PDF/论文图表无法划词，或者每次查词都要死等 AI 返回。

**LumenWord** 可悬浮在 **Zotero、Adobe Acrobat、Foxit、Preview、Chrome、Edge、Word、CAJViewer** 等任意桌面软件之上，整合了 **纯内存毫秒级本地词库**、**多语种与整段学术润色**、**零依赖原生截图 OCR**、**AI 句中语境释义** 与 **SM-2 间隔重复单词本**。

---

## 核心特性（`v1.2.0`）

### 1. 零延迟本地查词 + 三阶段非阻塞流水线
- **纯内存本地词库（< 0.02 ms 命中）**：支持导入 `.txt` / `.json` / `.csv` / `.tsv` 词库（如四六级、托福、GRE、专业词汇表），启动后常驻内存哈希表，未入库生词零 SQLite 磁盘 I/O 秒出释义，**绝不阻塞等待 AI**。
- **严格三阶段异步流水线**：阶段一毫秒级弹出词义；阶段二后台异步抓取所在英文原句（**Windows UI Automation** 与 **macOS 原生 `AXUIElement`**）；阶段三后台静默执行 AI 学术语境补充与整句解析。
- **防串词哨兵机制 + PDF 断词修复**：采用唯一剪贴板哨兵校验 + 序号防竞态，杜绝划词串词；自动修复 PDF 跨行连字符断词（`regu-\nlation` → `regulation`），无损恢复原有剪贴板。

### 2. 多语种互译与全界面中英双语切换
- **9 种语种互译**：支持 **自动识别、英语、简体中文、繁體中文、日语、韩语、法语、德语、西班牙语、俄语**；源语种为「自动识别」时，划选中文会自动反转为 **中 → 英**。
- **多处联动语种切换**：在悬浮翻译卡片内直接切换或一键互换 `源语种 ⇄ 目标语种`（原地立刻重译），并在主界面顶栏胶囊与设置页实时同步。
- **语种对独立缓存**：非 `en→zh-CN` 语种对独立缓存，切换目标语种不会串出旧中文释义。
- **免重启中英文双语界面**：在「偏好设置 → 常规与外观 → 界面语言」中一键切换 **简体中文 / English**，主窗口、悬浮卡片、设置弹窗、抽卡、导入弹窗与托盘菜单即时生效。

### 3. 自适应段落翻译 + AI 长难句拆解与学术润色
- **单字 / 段落自动切换布局**：划选整句或整段论文摘要时，自动切换为 **520px 宽段落翻译布局**（隐藏单词音标与入库栏），划选单词时自动恢复极速查词布局。
- **一键 AI 拆解与润色**：提供 **「长难句拆解」**（提炼核心主干、从句逻辑与关键学术表达）、**「学术润色」**（期刊级简洁改写 + 修改要点）以及 **「复制译文」** 一键复制。

### 4. 零依赖系统原生截图 OCR 查词（`Alt + S`）
- **攻克扫描版 PDF 与论文图表文字**：按 `Alt + S`（或点击主界面顶栏 `OCR` / 托盘右键 `截图 OCR 查词`），全屏毛玻璃框选即可识字查译。
- **系统原生引擎，零额外模型体积**：Windows 原生调用 WinRT `Windows.Media.Ocr`，macOS 原生调用 `Vision` 框架（`VNRecognizeTextRequest`），对小区域图注自动 2 倍平滑放大，识别结果自动进入单词或段落模式。

### 5. SM-2 间隔重复抽卡 & 文献专属单词本
- **SM-2 科学记忆曲线**：抽卡优先推送到期词条，揭晓后提供 **「忘记 · 10分钟 (1)」**、**「模糊 (2)」**、**「掌握 (3)」** 三档反馈并实时预览下次复习间隔；主界面顶栏 `抽卡 (N)` 实时显示今日待复习数量。
- **固定当前阅读文献 & 智能去重**：一键固定当前论文名，自动记录每个词出现过的多篇文献；学术词形还原（`analyses → analysis`、`criteria → criterion`）自动归并并累计遇词频次。
- **遮挡自测与多格式导出**：主界面一键遮挡自测，支持导出 **CSV (Excel UTF-8 BOM)**、**Anki (`.tsv`)** 与 **Markdown (`.md`)**。

### 6. 自定义 AI 提示词模板 & GitHub 新版本检查
- **一键拉取可用模型**：支持 DeepSeek、OpenAI、Google Gemini、硅基流动及任意 OpenAI 兼容接口，点击 **「连接并获取模型」** 即可浏览并选择账号下全部模型。
- **学科 Prompt 模板 + 自定义指令**：内置「通用学术 / 生物医学与生命科学 / 计算机科学与人工智能 / 人文社科 / 自定义」模板，并支持分别自定义查词与学术润色补充指令。
- **GitHub Releases 更新检查**：在「偏好设置 → 常规与外观 → 版本与更新」填入仓库名即可一键检查新版本并直达下载页。

---

## 安装与运行

### 方式一：直接下载预编译安装包（推荐）

前往本仓库右侧 **[Releases](../../releases)** 页面下载对应版本：
- **Windows**：下载 `LumenWord-Windows-x64.zip`，解压后双击运行 `LumenWord.exe`。
- **macOS**：下载 `LumenWord-macOS.dmg`，将 **LumenWord.app** 拖入「应用程序」打开。
  > **macOS 首次运行权限说明**：
  > 1. **辅助功能**（系统设置 → 隐私与安全性 → 辅助功能）：用于全局划词、快捷键与原生 `AXUIElement` 自动抓句。
  > 2. **屏幕录制**（系统设置 → 隐私与安全性 → 屏幕录制）：仅在使用截图 OCR（`Alt + S`）时需要授权。

### 方式二：从源码运行

```bash
git clone https://github.com/<你的用户名>/LumenWord.git
cd LumenWord

python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS:
# source .venv/bin/activate

pip install -r requirements.txt
python main.py
```
- Windows 也可直接双击 `LumenWord.vbs`（无黑框后台静默启动）或 `run.bat`。

---

## 快捷键与日常用法

| 快捷键 / 操作 | 功能说明 |
| --- | --- |
| 鼠标拖拽 / 双击划词 | 浮现迷你触发球（悬停/点击展开）或直接弹出翻译卡片 |
| `Alt + Q`（可自定义） | 立即查译当前选中内容（不受黑名单限制） |
| `Alt + S`（可自定义） | 启动全屏截图 OCR 框选查词 |
| `Esc` | 关闭翻译卡片或取消 OCR 框选 |
| `Space` / `1` / `2` / `3`（抽卡中） | 揭晓释义 / 评分 **忘记**、**模糊**、**掌握**（SM-2） |

---

## 自行打包与 GitHub Actions 双端自动构建

仓库已内置 [`.github/workflows/build-release.yml`](.github/workflows/build-release.yml)，支持在 `windows-latest` 与 `macos-latest` 上云端自动打包（无需本地 Mac）：

- **打标签自动发布 Release**：
  ```bash
  git tag v1.2.0
  git push origin v1.2.0
  ```
  约 3 分钟后即可在仓库 **Releases** 页面自动获得 `LumenWord-Windows-x64.zip` 与 `LumenWord-macOS.dmg`。
- **本地手动打包**：
  - Windows：运行 `packaging\build_win.bat`
  - macOS：在 Mac 上运行 `chmod +x packaging/build_mac.sh && ./packaging/build_mac.sh`

---

## 项目结构

```text
LumenWord/
├── main.py                         # 应用入口与全局调度控制器
├── requirements.txt                # 跨平台依赖（PySide6, pynput, httpx 等）
├── CHANGELOG.md                    # 中英双语版本升级日志
├── lumenword/
│   ├── config.py                   # JSON 配置持久化、版本号与 Prompt 预设
│   ├── i18n.py                     # 免重启中英文双语词表
│   ├── lemmatizer.py               # 学术词形还原、语种识别与段落分类器
│   ├── storage.py                  # SQLite 单词本、纯内存词库索引、SM-2 算法与导出
│   ├── translator.py               # 本地词库 / 有道多语种 / MyMemory / LLM 引擎
│   ├── ocr.py                      # Windows WinRT 与 macOS Vision 原生 OCR
│   ├── updater.py                  # GitHub Releases 语义化版本更新检查
│   ├── audio.py                    # 发音缓存播放与系统语音回退
│   ├── win_hooks.py                # Windows UIA 与 macOS AXUIElement 抓句及快捷键
│   ├── styles.py                   # Apple HIG 浅色/深色统一样式表
│   └── ui/
│       ├── popup_card.py           # 自适应单词/段落悬浮翻译卡片
│       ├── ocr_overlay.py          # 全屏毛玻璃 OCR 框选浮层
│       ├── floating_icon.py        # 悬浮触发球
│       ├── vocab_window.py         # 双栏单词本主界面与 SM-2 抽卡复习
│       ├── settings_dialog.py      # 偏好设置（双语界面、详细度、Prompt、更新检查）
│       ├── import_dialog.py        # 多格式词库导入与本地词典管理
│       ├── glass.py                # Windows 10/11 毛玻璃与圆角裁剪
│       ├── motion.py               # 贝塞尔动效曲线、滑动分段控件与 Toast
│       ├── icons.py                # 高清矢量图标库
│       └── tray.py                 # 系统托盘菜单
└── packaging/
    ├── LumenWord.spec              # PyInstaller Win/macOS 通用打包配置
    ├── build_win.bat               # Windows 一键打包脚本
    ├── build_mac.sh                # macOS .app & .dmg 一键打包脚本
    └── generate_icons.py           # 矢量应用图标生成脚本
```

---

## 开源协议

本项目基于 [MIT License](LICENSE) 开源，欢迎提交 Issue 与 Pull Request！
