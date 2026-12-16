<div align="center">

# LumenWord

**专为学术文献阅读打造的轻量级跨软件划词翻译与智能单词本（Windows & macOS）**

[![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20macOS-007AFF?style=flat-square)](https://github.com)
[![Python](https://img.shields.io/badge/Python-3.13%2B-3776AB?style=flat-square)](https://www.python.org/)
[![Qt](https://img.shields.io/badge/UI-PySide6%20(Apple%20HIG)-41CD52?style=flat-square)](https://doc.qt.io/qtforpython-6/)
[![License](https://img.shields.io/badge/License-MIT-6E6E73?style=flat-square)](LICENSE)

</div>

---

## 为什么做 LumenWord？

读英文论文时，常见翻译工具往往**只译词不记脉络**：查完就忘、同一篇论文反复查同一个词、缺乏当前句子的语境释义，或者弹窗卡顿打断阅读流。

**LumenWord** 围绕「科研读文献」场景设计，在 Zotero、Adobe Acrobat、Foxit、Edge、Chrome、Word、CAJViewer 等任意软件之上提供**零延迟悬浮查词**、**异步抓句 + AI 句中语境释义**与**按文献追踪的去重单词本**。

---

## 核心特性

### 1. 极速分阶段查词流水线（先秒出词义，再异步抓句与 AI）
- **常驻内存本地词库（< 0.02 ms 命中）**：支持导入 `.txt` / `.json` / `.csv` / `.tsv` 词库（如四六级、托福、雅思、专业词汇表），启动后常驻内存哈希表，未入库生词零磁盘 I/O 秒出释义。
- **后台异步抓句与 AI 解析**：弹窗出现后，才在后台线程自动抓取所在英文原句（Windows UI Automation）并调用 AI 生成整句翻译与**句中专属释义**，绝不阻塞查词速度。
- **防串词哨兵机制 + PDF 断词修复**：采用唯一剪贴板哨兵校验 + 序号防竞态，杜绝划词串词；自动合并 PDF 跨行连字符断词（`regu-\nlation` → `regulation`），查词后无损恢复原有剪贴板内容。

### 2. 文献阅读专属单词本
- **自动词形还原与去重**：自动归并英文屈折变化与常见学术复数（如 `analyses → analysis`、`criteria → criterion`）；重复遇到的单词不会重复入库，而是自动累计 **「第 N 次遇到」** 并支持继续补充新例句。
- **固定当前阅读文献 & 多文献追踪**：支持在主界面或悬浮卡一键固定当前在读论文名称；可记录并筛选每个单词曾出现过的多篇文献。
- **自由定制浮窗信息量**：提供「极简 / 标准 / 详细 / 自定义」四档模式，可单独开关音标、词根、学术语境、例句抽屉、文献栏与字体大小。

### 3. 在线词典 + 任意 OpenAI 兼容 AI 模型
- **免配置开箱即用**：内置有道词典 + MyMemory 免费接口，支持英/美音标、真人发音缓存与双语例句。
- **一键拉取可用模型**：填写 DeepSeek / OpenAI / Gemini / 硅基流动等任意 OpenAI 兼容接口的 Base URL 与 API Key，点击 **「连接并获取模型」** 即可拉取并搜索选择账号下全部模型，用于生成学术语境注释与句中精准释义。

### 4. 复习与导出
- **遮挡自测模式**：在单词本主界面一键隐藏所有中文释义与译文，点击上方揭晓栏或单条自测。
- **抽卡复习**：内置自适应滚动复习卡片，支持标记掌握状态。
- **多格式导出**：一键导出 **CSV (UTF-8 BOM, Excel 友好)**、**Anki (`.tsv`)**、**Markdown (`.md`)**。

---

## 安装与使用

### 方式一：直接下载安装包（推荐）

前往本仓库右侧 **[Releases](../../releases)** 页面下载对应系统版本：
- **Windows**：下载 `LumenWord-Windows-x64.zip`，解压后双击运行 `LumenWord.exe`。
- **macOS**：下载 `LumenWord-macOS.dmg`，拖入「应用程序」打开。
  > **macOS 首次运行提示**：由于需要跨软件监听划词与快捷键，请在「系统设置 → 隐私与安全性 → 辅助功能」中勾选允许 **LumenWord**。

### 方式二：从源码运行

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

- Windows 也可直接双击 `LumenWord.vbs`（无控制台黑框后台启动）或 `run.bat`。

---

## 日常使用指南

1. **划词查词**：
   - **图标模式（默认）**：在任意 PDF/网页/文档中选中单词，光标旁出现悬浮球，鼠标悬停或点击即可展开释义卡片。
   - **直出模式**：划词后直接弹出释义卡片（可在托盘菜单或设置中切换）。
   - **快捷键模式**：选中单词后按 `Alt + Q`（可在设置中自定义）立即弹出卡片。
2. **导入本地词库（提速关键）**：
   - 打开主界面右上角 **「词库 ▾ → 导入本地词库 / 单词本」**，支持 `.txt`、`.json`、`.csv`、`.tsv`（如开源的 `CET4`、`GRE`、`专业词库`）。
   - 导入后可在「设置 → 划词卡片与词库」确认勾选 **「优先使用本地词库与缓存」**。
3. **固定当前论文 & AI 句中释义**：
   - 点击主界面顶部的 **「固定当前文献」** 胶囊输入论文标题，后续所有划词将自动归属该文献。
   - 在划词卡片展开「例句」抽屉，点击 **「AI 译句」**（或在设置中配置 API Key），即可自动获得整句中文译文与该词在当前句中的精准语境释义。
4. **防误触黑名单**：
   - 默认已屏蔽终端与代码编辑器（如 `code.exe`、`powershell.exe`、`windowsterminal.exe` 等），可在「设置 → 防误触黑名单」按需增删应用进程名。

---

## 自行打包与 GitHub Actions 自动构建

### GitHub 云端双端自动打包（无需本地 Mac）
本仓库内置 [`.github/workflows/build-release.yml`](.github/workflows/build-release.yml)：
- 推送版本标签（例如 `git tag v1.1.0 && git push origin v1.1.0`），GitHub Actions 会自动在 `windows-latest` 与 `macos-latest` 上编译并将 `LumenWord-Windows-x64.zip` 与 `LumenWord-macOS.dmg` 发布到 **Releases**。
- 也可在仓库 **Actions → Build Windows & macOS Releases → Run workflow** 手动触发构建。

### 本地打包命令
- **Windows**：运行 `packaging\build_win.bat`，产物位于 `dist\LumenWord\LumenWord.exe` 与 `dist\LumenWord-Windows-x64.zip`。
- **macOS**：在 Mac 上运行 `chmod +x packaging/build_mac.sh && ./packaging/build_mac.sh`，产物位于 `dist/LumenWord.app` 与 `dist/LumenWord-macOS.dmg`。

---

## 项目结构

```text
LumenWord/
├── main.py                         # 应用入口与全局调度控制器
├── requirements.txt                # 跨平台依赖（PySide6, pynput, httpx 等）
├── lumenword/
│   ├── config.py                   # JSON 配置持久化（Win AppData / macOS Application Support）
│   ├── lemmatizer.py               # 学术词形还原与 PDF 连字符断词修复
│   ├── storage.py                  # SQLite 单词本 + 内存哈希索引 + 多格式导入导出
│   ├── translator.py               # 本地词库 / 有道 / MyMemory / OpenAI 兼容 LLM 引擎
│   ├── audio.py                    # 发音播放器与本地语音回退
│   ├── win_hooks.py                # Windows/macOS 跨平台划词哨兵捕获与异步抓句
│   ├── styles.py                   # Apple HIG 浅色/深色统一样式表
│   └── ui/
│       ├── popup_card.py           # 分阶段异步划词悬浮卡片
│       ├── floating_icon.py        # 悬浮触发球
│       ├── vocab_window.py         # 单词本主界面与抽卡复习
│       ├── import_dialog.py        # 词库导入与本地词典管理弹窗
│       ├── settings_dialog.py      # 设置弹窗（模型拉取、黑名单、浮窗定制）
│       ├── glass.py                # Windows 10/11 毛玻璃与圆角裁剪
│       ├── motion.py               # 动效曲线与滑动分段控件
│       ├── icons.py                # 矢量图标绘制
│       └── tray.py                 # 系统托盘菜单
└── packaging/
    ├── LumenWord.spec              # PyInstaller Win/macOS 通用配置
    ├── build_win.bat               # Windows 一键打包脚本
    ├── build_mac.sh                # macOS 一键打包脚本（生成 .app & .dmg）
    └── generate_icons.py           # 矢量图标生成脚本
```

---

## 开源协议

本项目基于 [MIT License](LICENSE) 开源，欢迎提 Issue 或 Pull Request。
