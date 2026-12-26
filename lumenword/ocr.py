"""Zero-dependency OS-native OCR engine (Windows WinRT Media.Ocr & macOS Vision)."""

from __future__ import annotations

import re
import subprocess
import sys
import tempfile
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap

from lumenword.i18n import tr

_WIN_LANG_MAP: dict[str, str] = {
    "en": "en-US",
    "zh-CN": "zh-Hans-CN",
    "zh-TW": "zh-Hant-TW",
    "ja": "ja",
    "ko": "ko",
    "fr": "fr",
    "de": "de",
    "es": "es",
    "ru": "ru",
}

_WIN_OCR_PS1 = r"""
param([string]$ImgPath, [string]$LangTag)
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$asTaskGeneric = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
})[0]
function Await($WinRtTask, $ResultType) {
    $asTask = $asTaskGeneric.MakeGenericMethod($ResultType)
    $netTask = $asTask.Invoke($null, @($WinRtTask))
    $netTask.Wait(-1) | Out-Null
    $netTask.Result
}
$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType=WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics.Imaging, ContentType=WindowsRuntime]
$null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType=WindowsRuntime]
$null = [Windows.Globalization.Language, Windows.Globalization, ContentType=WindowsRuntime]
$file = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($ImgPath)) ([Windows.Storage.StorageFile])
$stream = Await ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
$decoder = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
$bitmap = Await ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
$engine = $null
if ($LangTag) {
    try {
        $langObj = New-Object Windows.Globalization.Language($LangTag)
        if ([Windows.Media.Ocr.OcrEngine]::IsLanguageSupported($langObj)) {
            $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage($langObj)
        }
    } catch {}
}
if (-not $engine) { $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages() }
if (-not $engine) {
    $avail = [Windows.Media.Ocr.OcrEngine]::AvailableRecognizerLanguages
    if ($avail.Count -gt 0) {
        $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage($avail[0])
    }
}
if (-not $engine) { exit 2 }
$res = Await ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
Write-Output $res.Text
"""

_MAC_OCR_SWIFT = r"""
import Foundation
import Vision
import AppKit

guard CommandLine.arguments.count > 1 else { exit(1) }
let path = CommandLine.arguments[1]
guard let img = NSImage(contentsOfFile: path),
      let cgImg = img.cgImage(forProposedRect: nil, context: nil, hints: nil) else {
    exit(2)
}
let req = VNRecognizeTextRequest()
req.recognitionLevel = .accurate
req.usesLanguageCorrection = true
if #available(macOS 13.0, *) {
    req.automaticallyDetectsLanguage = true
}
let handler = VNImageRequestHandler(cgImage: cgImg, options: [:])
try handler.perform([req])
let lines = (req.results ?? []).compactMap { $0.topCandidates(1).first?.string }
print(lines.joined(separator: " "))
"""


def _clean_ocr_text(raw: str) -> str:
    if not raw:
        return ""
    text = re.sub(r"([A-Za-z])-\s*[\r\n]+\s*([A-Za-z])", r"\1\2", raw)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def recognize_image_file(
    img_path: Path,
    source_lang: str = "auto",
    target_lang: str = "zh-CN",
    ui_lang: str = "zh",
) -> tuple[str, str]:
    """Run native OS OCR on an image file and return (recognized_text, error_message)."""
    if not img_path.exists():
        return "", tr("ocr_empty", ui_lang)

    if sys.platform == "win32":
        if source_lang == "auto":
            lang_tag = "en-US" if target_lang in ("zh-CN", "zh-TW") else ""
        else:
            lang_tag = _WIN_LANG_MAP.get(source_lang, "")
        try:
            with tempfile.TemporaryDirectory() as td:
                ps_file = Path(td) / "lw_ocr.ps1"
                ps_file.write_text(_WIN_OCR_PS1, encoding="utf-8")
                r = subprocess.run(
                    [
                        "powershell",
                        "-NoProfile",
                        "-ExecutionPolicy",
                        "Bypass",
                        "-File",
                        str(ps_file),
                        str(img_path),
                        lang_tag,
                    ],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    timeout=15,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
            text = _clean_ocr_text(r.stdout or "")
            if text:
                return text, ""
            return "", tr("ocr_empty", ui_lang)
        except Exception as exc:
            return "", f"OCR error: {exc}" if ui_lang == "en" else f"OCR 识别失败：{exc}"

    if sys.platform == "darwin":
        try:
            with tempfile.TemporaryDirectory() as td:
                swift_file = Path(td) / "lw_ocr.swift"
                swift_file.write_text(_MAC_OCR_SWIFT, encoding="utf-8")
                r = subprocess.run(
                    ["swift", str(swift_file), str(img_path)],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    timeout=20,
                )
            text = _clean_ocr_text(r.stdout or "")
            if text:
                return text, ""
            return "", tr("ocr_empty", ui_lang)
        except Exception as exc:
            return "", f"OCR error: {exc}" if ui_lang == "en" else f"OCR 识别失败：{exc}"

    return "", "Native OCR is supported on Windows and macOS." if ui_lang == "en" else "原生 OCR 仅支持 Windows 与 macOS"


def recognize_qpixmap(
    pixmap: QPixmap,
    source_lang: str = "auto",
    target_lang: str = "zh-CN",
    ui_lang: str = "zh",
) -> tuple[str, str]:
    """Upscale small crops for crisp PDF figure recognition and run native OCR."""
    if pixmap.isNull() or pixmap.width() < 4 or pixmap.height() < 4:
        return "", tr("ocr_empty", ui_lang)

    work_pm = pixmap
    if work_pm.width() < 320 or work_pm.height() < 100:
        work_pm = work_pm.scaled(
            work_pm.width() * 2,
            work_pm.height() * 2,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )

    with tempfile.TemporaryDirectory() as td:
        png = Path(td) / "snip.png"
        if not work_pm.save(str(png), "PNG"):
            return "", tr("ocr_empty", ui_lang)
        return recognize_image_file(png, source_lang=source_lang, target_lang=target_lang, ui_lang=ui_lang)
