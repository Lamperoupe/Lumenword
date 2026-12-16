# LumenWord — 学术文献划词翻译与智能单词本（Windows & macOS）

一款专为阅读英文文献打造的轻量级跨软件划词翻译与智能单词本桌面应用（基于 PySide6），支持自定义本地词库导入、AI 句中语境释义、文献来源追踪与抽卡复习。

## 核心功能

- **零延迟本地词库 + 分阶段异步流水线**：导入 `.txt` / `.json` / `.csv` / `.tsv` 词库后常驻内存索引，划词即刻弹出释义；原句抓取与 AI 语境分析在后台静默完成，绝不阻塞查词。
- **防串词哨兵划词 + PDF 断词修复**：采用唯一剪贴板哨兵校验 + 序号防竞态，杜绝划词串词；自动修复 PDF 跨行连字符断词（`regu-\nlation` → `regulation`），无损恢复原有剪贴板。
- **自动抓取原句 + AI 句中语境释义**：划词后自动捕获所在原句，支持一键翻译原句并调用 AI 生成该词在当前句子中的专属语境释义。
- **固定当前阅读文献 & 多文献追踪**：支持一键固定当前阅读文献，或按文献筛选生词、查看每个单词在多篇文献中的出现记录。
- **自动去重 + 词形还原 + 遇词频次统计**：自动归并词形变化与学术复数；已收藏词条不重复入库，而是累计遇词次数并支持继续补充新例句。
- **在线词典 + 动态拉取 AI 模型**：内置免费词典（英/美音标、真人发音缓存、词性释义）；连接 API Key 后一键拉取并选择账号下可用模型（支持 DeepSeek / OpenAI / Gemini 及任意 OpenAI 兼容接口）。
- **Apple HIG 极简视觉 & 复习导出**：支持浅色与深色模式、遮挡自测、滚动抽卡复习，一键导出 **CSV (Excel)**、**Anki (`.tsv`)**、**Markdown (`.md`)**。

## 获取 macOS 版与 Windows 版

由于 macOS `.app` / `.dmg` 必须在 macOS 环境下编译，本项目已配置好 **GitHub Actions 自动双端打包**（[.github/workflows/build-release.yml](.github/workflows/build-release.yml)）：

1. 将代码推送到你的 GitHub 仓库。
2. **方式一（推荐，自动发布 Release）**：推送一个版本标签即可自动同时编译 Windows 与 macOS 安装包并发布到仓库 **Releases** 页面：
   ```bash
   git tag v1.1.0
   git push origin v1.1.0
   ```
3. **方式二（手动触发构建）**：在 GitHub 仓库 **Actions → Build Windows & macOS Releases → Run workflow** 点击运行，完成后在构建详情底部下载 `LumenWord-macOS`（`.dmg`）与 `LumenWord-Windows-x64`（`.zip`）。

## 本地源码运行与手动打包

### Windows
```bat
:: 源码启动（无黑框）
LumenWord.vbs
:: 或使用控制台脚本
run.bat
:: 打包 dist\LumenWord\LumenWord.exe 与 ZIP
packaging\build_win.bat
```

### macOS（在 Mac 本地执行）
```bash
chmod +x packaging/build_mac.sh
./packaging/build_mac.sh
# 生成 dist/LumenWord.app 与 dist/LumenWord-macOS.dmg
```
> **macOS 首次运行提示**：请在「系统设置 → 隐私与安全性 → 辅助功能」中允许 LumenWord 控制电脑，以启用全局划词与快捷键。

## 开源协议

本项目基于 [MIT License](LICENSE) 开源。
