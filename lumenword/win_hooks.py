"""Cross-platform (Windows & macOS) global text-selection monitor, hotkey listener,
non-destructive sentinel clipboard capture, and automatic surrounding-sentence extraction.
"""

from __future__ import annotations

import math
import os
import re
import subprocess
import sys
import threading
import time
import uuid

from pynput import keyboard, mouse
from PySide6.QtCore import QObject, Signal

from lumenword.config import AppConfig
from lumenword.lemmatizer import (
    clean_text,
    detect_text_language,
    extract_sentence_from_window,
    is_likely_english,
    is_meaningful_selection,
    is_paragraph_or_sentence,
)

IS_WIN = sys.platform == "win32"
IS_MAC = sys.platform == "darwin"

_TITLE_SUFFIXES = re.compile(
    r"\s*[-—–|]\s*(?:Google Chrome|Microsoft\u200b? Edge|Mozilla Firefox|Safari|Zotero|"
    r"Adobe Acrobat.*|Foxit (?:PDF )?(?:Reader|Editor).*|WPS Office.*|"
    r"CAJViewer.*|SumatraPDF.*|Preview|Skim|Microsoft Word|Word|Notion|Obsidian.*)\s*$",
    re.IGNORECASE,
)

# Abbreviations that should not prematurely split an academic sentence
_ABBREV_RE = re.compile(
    r"\b(?:et al|Fig|Figs|Eq|Eqs|Ref|Refs|Tab|Table|Vol|No|Dr|Prof|Mr|Mrs|Ms|St|vs|e\.g|i\.e|cf|etc|approx)\.$",
    re.IGNORECASE,
)


def clean_window_title(raw_title: str) -> str:
    """Strip common reader/browser suffixes to leave a clean paper/document name."""
    title = (raw_title or "").replace("\u200b", "").strip()
    if not title:
        return ""
    for _ in range(2):
        new_title = _TITLE_SUFFIXES.sub("", title).strip()
        if new_title == title:
            break
        title = new_title
    if len(title) > 90:
        title = title[:87].rstrip() + "..."
    return title


def extract_sentence_containing(paragraph: str, target_word: str) -> str:
    """Extract the single clean sentence from a paragraph that contains target_word."""
    para = re.sub(r"([A-Za-z])-\s*[\r\n]+\s*([A-Za-z])", r"\1\2", paragraph or "")
    para = re.sub(r"\s+", " ", para).strip()
    if not para:
        return ""

    # Split sentences carefully without breaking on common academic abbreviations or decimals
    sentences: list[str] = []
    start = 0
    for m in re.finditer(r"([.!?。！？])(?:\s+|$)", para):
        end = m.end()
        chunk = para[start:end].strip()
        # Avoid splitting on abbreviations like "Fig." or "et al." or single-letter initials
        before_punct = para[max(0, m.start() - 12): m.start() + 1]
        if m.group(1) == "." and (_ABBREV_RE.search(before_punct) or re.search(r"\b[A-Z]\.$", before_punct)):
            continue
        if chunk:
            sentences.append(chunk)
        start = end
    tail = para[start:].strip()
    if tail:
        sentences.append(tail)

    target_lower = target_word.strip().lower()
    if not target_lower:
        return ""

    # Exact word boundary match first
    word_pat = re.compile(r"\b" + re.escape(target_lower) + r"\b", re.IGNORECASE)
    for s in sentences:
        if word_pat.search(s):
            return _trim_sentence(s)

    # Substring fallback (e.g. hyphenated or inflected variants)
    prefix = target_lower[: max(3, min(len(target_lower), 5))]
    for s in sentences:
        if target_lower in s.lower() or prefix in s.lower():
            return _trim_sentence(s)

    return ""


def _trim_sentence(s: str) -> str:
    s = re.sub(r"\s+", " ", s).strip()
    if len(s) > 480:
        s = s[:477].rstrip() + "..."
    return s


# ============================================================================
# Windows Implementation
# ============================================================================
if IS_WIN:
    import ctypes
    import ctypes.wintypes as wt

    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32

    CF_UNICODETEXT = 13
    GMEM_MOVEABLE = 0x0002
    VK_CONTROL = 0x11
    VK_MENU = 0x12
    VK_C = 0x43
    KEYEVENTF_KEYUP = 0x0002
    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000

    kernel32.GlobalAlloc.argtypes = [wt.UINT, ctypes.c_size_t]
    kernel32.GlobalAlloc.restype = wt.HGLOBAL
    kernel32.GlobalLock.argtypes = [wt.HGLOBAL]
    kernel32.GlobalLock.restype = ctypes.c_void_p
    kernel32.GlobalUnlock.argtypes = [wt.HGLOBAL]
    kernel32.GlobalUnlock.restype = wt.BOOL
    kernel32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
    kernel32.OpenProcess.restype = wt.HANDLE
    kernel32.CloseHandle.argtypes = [wt.HANDLE]
    kernel32.CloseHandle.restype = wt.BOOL
    kernel32.QueryFullProcessImageNameW.argtypes = [
        wt.HANDLE,
        wt.DWORD,
        wt.LPWSTR,
        ctypes.POINTER(wt.DWORD),
    ]
    kernel32.QueryFullProcessImageNameW.restype = wt.BOOL

    user32.OpenClipboard.argtypes = [wt.HWND]
    user32.OpenClipboard.restype = wt.BOOL
    user32.CloseClipboard.argtypes = []
    user32.CloseClipboard.restype = wt.BOOL
    user32.EmptyClipboard.argtypes = []
    user32.EmptyClipboard.restype = wt.BOOL
    user32.GetClipboardData.argtypes = [wt.UINT]
    user32.GetClipboardData.restype = wt.HANDLE
    user32.SetClipboardData.argtypes = [wt.UINT, wt.HANDLE]
    user32.SetClipboardData.restype = wt.HANDLE
    user32.IsClipboardFormatAvailable.argtypes = [wt.UINT]
    user32.IsClipboardFormatAvailable.restype = wt.BOOL
    user32.GetClipboardSequenceNumber.argtypes = []
    user32.GetClipboardSequenceNumber.restype = wt.DWORD
    user32.GetForegroundWindow.argtypes = []
    user32.GetForegroundWindow.restype = wt.HWND
    user32.GetWindowTextLengthW.argtypes = [wt.HWND]
    user32.GetWindowTextLengthW.restype = ctypes.c_int
    user32.GetWindowTextW.argtypes = [wt.HWND, wt.LPWSTR, ctypes.c_int]
    user32.GetWindowTextW.restype = ctypes.c_int
    user32.GetWindowThreadProcessId.argtypes = [wt.HWND, ctypes.POINTER(wt.DWORD)]
    user32.GetWindowThreadProcessId.restype = wt.DWORD
    user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
    user32.GetAsyncKeyState.restype = ctypes.c_short
    user32.GetCursorPos.argtypes = [ctypes.POINTER(wt.POINT)]
    user32.GetCursorPos.restype = wt.BOOL

    def get_process_name(pid: int) -> str:
        if not pid:
            return ""
        handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not handle:
            return ""
        try:
            buf_size = wt.DWORD(512)
            buf = ctypes.create_unicode_buffer(512)
            if kernel32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(buf_size)):
                return os.path.basename(buf.value).lower()
        finally:
            kernel32.CloseHandle(handle)
        return ""

    def get_foreground_window_info() -> tuple[int, str, str]:
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return 0, "", ""
        pid = wt.DWORD(0)
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        length = user32.GetWindowTextLengthW(hwnd)
        title = ""
        if length > 0:
            buf = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buf, length + 1)
            title = clean_window_title(buf.value)
        proc = get_process_name(pid.value)
        return pid.value, proc, title

    def list_visible_app_processes() -> list[str]:
        procs: set[str] = set()
        WNDENUMPROC = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)

        def _callback(hwnd: int, _lparam: int) -> bool:
            if user32.IsWindowVisible(hwnd) and user32.GetWindowTextLengthW(hwnd) > 0:
                pid = wt.DWORD(0)
                user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                if pid.value and pid.value != os.getpid():
                    name = get_process_name(pid.value)
                    if name:
                        procs.add(name)
            return True

        user32.EnumWindows(WNDENUMPROC(_callback), 0)
        return sorted(procs)

    def get_cursor_pos() -> tuple[int, int]:
        pt = wt.POINT()
        if user32.GetCursorPos(ctypes.byref(pt)):
            return int(pt.x), int(pt.y)
        return 400, 300

    def _read_clipboard_text(retries: int = 5) -> str | None:
        for _ in range(retries):
            if user32.OpenClipboard(None):
                try:
                    if not user32.IsClipboardFormatAvailable(CF_UNICODETEXT):
                        return None
                    handle = user32.GetClipboardData(CF_UNICODETEXT)
                    if not handle:
                        return None
                    ptr = kernel32.GlobalLock(handle)
                    if not ptr:
                        return None
                    try:
                        return ctypes.wstring_at(ptr)
                    finally:
                        kernel32.GlobalUnlock(handle)
                finally:
                    user32.CloseClipboard()
            time.sleep(0.014)
        return None

    def _write_clipboard_text(text: str, retries: int = 5) -> bool:
        data = text + "\0"
        size_bytes = len(data) * ctypes.sizeof(ctypes.c_wchar)
        for _ in range(retries):
            if user32.OpenClipboard(None):
                try:
                    user32.EmptyClipboard()
                    h_mem = kernel32.GlobalAlloc(GMEM_MOVEABLE, size_bytes)
                    if not h_mem:
                        return False
                    ptr = kernel32.GlobalLock(h_mem)
                    if not ptr:
                        return False
                    try:
                        ctypes.memmove(ptr, ctypes.create_unicode_buffer(text), size_bytes)
                    finally:
                        kernel32.GlobalUnlock(h_mem)
                    user32.SetClipboardData(CF_UNICODETEXT, h_mem)
                    return True
                finally:
                    user32.CloseClipboard()
            time.sleep(0.014)
        return False

    def _clear_clipboard_if_sentinel(sentinel: str) -> None:
        cur = _read_clipboard_text(retries=2)
        if cur == sentinel:
            for _ in range(3):
                if user32.OpenClipboard(None):
                    try:
                        user32.EmptyClipboard()
                        return
                    finally:
                        user32.CloseClipboard()
                time.sleep(0.012)

    def _send_copy_shortcut(release_alt_first: bool = False) -> None:
        if release_alt_first:
            user32.keybd_event(VK_MENU, 0, KEYEVENTF_KEYUP, 0)
            time.sleep(0.012)
        user32.keybd_event(VK_CONTROL, 0, 0, 0)
        time.sleep(0.003)
        user32.keybd_event(VK_C, 0, 0, 0)
        time.sleep(0.003)
        user32.keybd_event(VK_C, 0, KEYEVENTF_KEYUP, 0)
        time.sleep(0.003)
        user32.keybd_event(VK_CONTROL, 0, KEYEVENTF_KEYUP, 0)

    def _is_modifier_down() -> bool:
        return bool(
            (user32.GetAsyncKeyState(VK_CONTROL) & 0x8000)
            or (user32.GetAsyncKeyState(VK_MENU) & 0x8000)
        )

    def _capture_selection_atomic(from_hotkey: bool) -> str:
        """Use a unique sentinel probe so stale clipboard contents can NEVER be returned."""
        prev_text = _read_clipboard_text(retries=3)
        sentinel = f"__LW_PROBE_{uuid.uuid4().hex}__"
        wrote_sentinel = _write_clipboard_text(sentinel, retries=4)
        seq_after_sentinel = user32.GetClipboardSequenceNumber()

        captured = ""
        try:
            _send_copy_shortcut(release_alt_first=from_hotkey)

            # Fast 6ms polling up to 210ms so local dictionary popup appears near-instantly
            for _ in range(35):
                time.sleep(0.006)
                seq_now = user32.GetClipboardSequenceNumber()
                if seq_now == seq_after_sentinel:
                    continue
                cur = _read_clipboard_text(retries=2)
                if cur is None or not cur.strip():
                    time.sleep(0.01)
                    cur = _read_clipboard_text(retries=3)
                if cur is None:
                    continue
                if wrote_sentinel and cur == sentinel:
                    continue
                if cur.strip():
                    captured = cur
                    break
        finally:
            if prev_text is not None:
                _write_clipboard_text(prev_text, retries=4)
            elif wrote_sentinel:
                _clear_clipboard_if_sentinel(sentinel)
        return captured

    def _extract_context_sentence_uia(selected_word: str) -> str:
        """Attempt to read the surrounding sentence via Windows UI Automation TextPattern."""
        if not selected_word or len(selected_word.split()) >= 8:
            return ""
        try:
            import uiautomation as auto  # type: ignore
        except Exception:
            return ""

        try:
            with auto.UIAutomationInitializerInThread(debug=False):
                ctrl = auto.GetFocusedControl()
                if not ctrl:
                    return ""
                tp = ctrl.GetTextPattern()
                if not tp:
                    return ""
                ranges = tp.GetSelection()
                if not ranges:
                    return ""
                base_range = ranges[0]

                # 1. Try expanding to Paragraph first (most reliable across browsers/PDF.js/Word)
                try:
                    para_range = base_range.Clone()
                    para_range.ExpandToEnclosingUnit(auto.TextUnit.Paragraph)
                    para_text = para_range.GetText(1800) or ""
                    if para_text and len(para_text.strip()) > len(selected_word) + 4:
                        sent = extract_sentence_containing(para_text, selected_word)
                        if sent and len(sent) > len(selected_word) + 4:
                            return sent
                except Exception:
                    pass

                # 2. Fallback: expand directly to Sentence unit
                try:
                    sent_range = base_range.Clone()
                    sent_range.ExpandToEnclosingUnit(auto.TextUnit.Sentence)
                    sent_text = sent_range.GetText(600) or ""
                    sent_clean = _trim_sentence(
                        re.sub(r"([A-Za-z])-\s*[\r\n]+\s*([A-Za-z])", r"\1\2", sent_text)
                    )
                    if (
                        sent_clean
                        and len(sent_clean) > len(selected_word) + 4
                        and selected_word.lower()[:4] in sent_clean.lower()
                    ):
                        return sent_clean
                except Exception:
                    pass
        except Exception:
            return ""
        return ""

# ============================================================================
# macOS Implementation
# ============================================================================
elif IS_MAC:
    def _run_osascript(script: str) -> str:
        try:
            r = subprocess.run(
                ["osascript", "-e", script],
                capture_output=True,
                text=True,
                timeout=1.5,
            )
            return (r.stdout or "").strip()
        except Exception:
            return ""

    def get_foreground_window_info() -> tuple[int, str, str]:
        script = (
            'tell application "System Events"\n'
            '  set frontApp to first application process whose frontmost is true\n'
            '  set appName to name of frontApp\n'
            '  set winTitle to ""\n'
            '  try\n'
            '    set winTitle to name of front window of frontApp\n'
            '  end try\n'
            '  return (unix id of frontApp as text) & "||" & appName & "||" & winTitle\n'
            'end tell'
        )
        out = _run_osascript(script)
        parts = out.split("||")
        if len(parts) == 3:
            try:
                pid = int(parts[0])
            except ValueError:
                pid = 0
            return pid, parts[1].strip().lower(), clean_window_title(parts[2])
        return 0, "", ""

    def list_visible_app_processes() -> list[str]:
        script = (
            'tell application "System Events"\n'
            '  set appNames to name of every application process whose background only is false\n'
            '  set AppleScript\'s text item delimiters to "\n"\n'
            '  return appNames as text\n'
            'end tell'
        )
        out = _run_osascript(script)
        return sorted({line.strip().lower() for line in out.splitlines() if line.strip()})

    def get_cursor_pos() -> tuple[int, int]:
        try:
            import ctypes

            class _CGPoint(ctypes.Structure):
                _fields_ = [("x", ctypes.c_double), ("y", ctypes.c_double)]

            cg = ctypes.CDLL("/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics")
            cf = ctypes.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
            cg.CGEventCreate.argtypes = [ctypes.c_void_p]
            cg.CGEventCreate.restype = ctypes.c_void_p
            cg.CGEventGetLocation.argtypes = [ctypes.c_void_p]
            cg.CGEventGetLocation.restype = _CGPoint
            cf.CFRelease.argtypes = [ctypes.c_void_p]
            ev = cg.CGEventCreate(None)
            if ev:
                try:
                    pt = cg.CGEventGetLocation(ev)
                    return int(pt.x), int(pt.y)
                finally:
                    cf.CFRelease(ev)
        except Exception:
            pass
        return 500, 360

    def _read_clipboard_text(retries: int = 2) -> str | None:
        try:
            r = subprocess.run(["pbpaste"], capture_output=True, text=True, timeout=1.0)
            return r.stdout if r.returncode == 0 else None
        except Exception:
            return None

    def _write_clipboard_text(text: str, retries: int = 2) -> bool:
        try:
            r = subprocess.run(["pbcopy"], input=text, text=True, timeout=1.0)
            return r.returncode == 0
        except Exception:
            return False

    def _is_modifier_down() -> bool:
        return False

    def _capture_selection_atomic(from_hotkey: bool) -> str:
        prev_text = _read_clipboard_text()
        sentinel = f"__LW_PROBE_{uuid.uuid4().hex}__"
        wrote_sentinel = _write_clipboard_text(sentinel)
        captured = ""
        try:
            _run_osascript('tell application "System Events" to keystroke "c" using command down')
            for _ in range(12):
                time.sleep(0.025)
                cur = _read_clipboard_text()
                if cur and (not wrote_sentinel or cur != sentinel):
                    captured = cur
                    break
        finally:
            if prev_text is not None:
                _write_clipboard_text(prev_text)
            elif wrote_sentinel:
                _write_clipboard_text("")
        return captured

    def _extract_context_sentence_macos(selected_word: str) -> str:
        """Read surrounding sentence via macOS native Accessibility (AXUIElement / AXSelectedTextRange)."""
        if not selected_word or len(selected_word.split()) >= 8:
            return ""
        try:
            import ctypes

            class _CFRange(ctypes.Structure):
                _fields_ = [("location", ctypes.c_long), ("length", ctypes.c_long)]

            app_svc = ctypes.CDLL(
                "/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices"
            )
            cf = ctypes.CDLL(
                "/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation"
            )

            cf.CFRelease.argtypes = [ctypes.c_void_p]
            cf.CFStringCreateWithCString.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_uint32]
            cf.CFStringCreateWithCString.restype = ctypes.c_void_p
            cf.CFStringGetLength.argtypes = [ctypes.c_void_p]
            cf.CFStringGetLength.restype = ctypes.c_long
            cf.CFStringGetCString.argtypes = [
                ctypes.c_void_p,
                ctypes.c_char_p,
                ctypes.c_long,
                ctypes.c_uint32,
            ]
            cf.CFStringGetCString.restype = ctypes.c_bool

            app_svc.AXIsProcessTrusted.argtypes = []
            app_svc.AXIsProcessTrusted.restype = ctypes.c_bool
            app_svc.AXUIElementCreateSystemWide.argtypes = []
            app_svc.AXUIElementCreateSystemWide.restype = ctypes.c_void_p
            app_svc.AXUIElementCopyAttributeValue.argtypes = [
                ctypes.c_void_p,
                ctypes.c_void_p,
                ctypes.POINTER(ctypes.c_void_p),
            ]
            app_svc.AXUIElementCopyAttributeValue.restype = ctypes.c_int32
            app_svc.AXUIElementCopyParameterizedAttributeValue.argtypes = [
                ctypes.c_void_p,
                ctypes.c_void_p,
                ctypes.c_void_p,
                ctypes.POINTER(ctypes.c_void_p),
            ]
            app_svc.AXUIElementCopyParameterizedAttributeValue.restype = ctypes.c_int32
            app_svc.AXValueGetValue.argtypes = [ctypes.c_void_p, ctypes.c_int32, ctypes.c_void_p]
            app_svc.AXValueGetValue.restype = ctypes.c_bool
            app_svc.AXValueCreate.argtypes = [ctypes.c_int32, ctypes.c_void_p]
            app_svc.AXValueCreate.restype = ctypes.c_void_p

            kCFStringEncodingUTF8 = 0x08000100
            kAXValueCFRangeType = 4

            if not app_svc.AXIsProcessTrusted():
                return ""

            def _mk_cfstr(s: str) -> ctypes.c_void_p:
                return cf.CFStringCreateWithCString(None, s.encode("utf-8"), kCFStringEncodingUTF8)

            def _cfstr_to_py(ref: ctypes.c_void_p) -> str:
                if not ref:
                    return ""
                n = cf.CFStringGetLength(ref)
                if n <= 0:
                    return ""
                buf_sz = max(64, n * 4 + 2)
                buf = ctypes.create_string_buffer(buf_sz)
                if cf.CFStringGetCString(ref, buf, buf_sz, kCFStringEncodingUTF8):
                    return buf.value.decode("utf-8", errors="ignore")
                return ""

            sys_elem = app_svc.AXUIElementCreateSystemWide()
            if not sys_elem:
                return ""
            focused_ref = ctypes.c_void_p()
            attr_focused = _mk_cfstr("AXFocusedUIElement")
            try:
                err = app_svc.AXUIElementCopyAttributeValue(
                    sys_elem, attr_focused, ctypes.byref(focused_ref)
                )
                if err != 0 or not focused_ref.value:
                    return ""
            finally:
                if attr_focused:
                    cf.CFRelease(attr_focused)
                cf.CFRelease(sys_elem)

            focused = focused_ref.value
            try:
                # 1. Read AXSelectedTextRange (CFRange)
                rng = _CFRange(0, 0)
                has_range = False
                attr_range = _mk_cfstr("AXSelectedTextRange")
                range_ref = ctypes.c_void_p()
                try:
                    if (
                        app_svc.AXUIElementCopyAttributeValue(
                            focused, attr_range, ctypes.byref(range_ref)
                        )
                        == 0
                        and range_ref.value
                    ):
                        has_range = bool(
                            app_svc.AXValueGetValue(
                                range_ref.value, kAXValueCFRangeType, ctypes.byref(rng)
                            )
                        )
                finally:
                    if range_ref.value:
                        cf.CFRelease(range_ref.value)
                    if attr_range:
                        cf.CFRelease(attr_range)

                # 2. Primary: read AXValue (full text of focused text area) and slice around selection
                attr_val = _mk_cfstr("AXValue")
                val_ref = ctypes.c_void_p()
                try:
                    if (
                        app_svc.AXUIElementCopyAttributeValue(
                            focused, attr_val, ctypes.byref(val_ref)
                        )
                        == 0
                        and val_ref.value
                    ):
                        full_text = _cfstr_to_py(val_ref.value)
                        if full_text and len(full_text) > len(selected_word) + 4:
                            if has_range:
                                sent = extract_sentence_from_window(
                                    full_text, rng.location, rng.length, selected_word
                                )
                            else:
                                sent = extract_sentence_containing(full_text, selected_word)
                            if sent and len(sent) > len(selected_word) + 4:
                                return sent
                finally:
                    if val_ref.value:
                        cf.CFRelease(val_ref.value)
                    if attr_val:
                        cf.CFRelease(attr_val)

                # 3. Fallback: parameterized AXStringForRange (Safari / Chrome / Preview PDFKit)
                if has_range:
                    win_start = max(0, rng.location - 320)
                    win_len = (rng.location - win_start) + rng.length + 320
                    exp_rng = _CFRange(win_start, win_len)
                    ax_rng = app_svc.AXValueCreate(kAXValueCFRangeType, ctypes.byref(exp_rng))
                    attr_sfr = _mk_cfstr("AXStringForRange")
                    str_ref = ctypes.c_void_p()
                    try:
                        if (
                            ax_rng
                            and app_svc.AXUIElementCopyParameterizedAttributeValue(
                                focused, attr_sfr, ax_rng, ctypes.byref(str_ref)
                            )
                            == 0
                            and str_ref.value
                        ):
                            chunk = _cfstr_to_py(str_ref.value)
                            if chunk and len(chunk) > len(selected_word) + 4:
                                sent = extract_sentence_containing(chunk, selected_word)
                                if sent and len(sent) > len(selected_word) + 4:
                                    return sent
                    finally:
                        if str_ref.value:
                            cf.CFRelease(str_ref.value)
                        if attr_sfr:
                            cf.CFRelease(attr_sfr)
                        if ax_rng:
                            cf.CFRelease(ax_rng)
            finally:
                cf.CFRelease(focused)
        except Exception:
            return ""
        return ""

    def _extract_context_sentence_uia(selected_word: str) -> str:
        return _extract_context_sentence_macos(selected_word)

# ============================================================================
# Fallback (Linux / other)
# ============================================================================
else:
    def get_foreground_window_info() -> tuple[int, str, str]:
        return 0, "", ""

    def list_visible_app_processes() -> list[str]:
        return []

    def get_cursor_pos() -> tuple[int, int]:
        return 500, 360

    def _read_clipboard_text(retries: int = 2) -> str | None:
        return None

    def _is_modifier_down() -> bool:
        return False

    def _capture_selection_atomic(from_hotkey: bool) -> str:
        return ""

    def _extract_context_sentence_uia(selected_word: str) -> str:
        return ""


def get_clipboard_text_safe() -> str:
    """Public helper for reading clipboard text safely."""
    return _read_clipboard_text() or ""


class SelectionMonitor(QObject):
    """Global mouse-selection and hotkey monitor with sentinel clipboard & sentence capture."""

    # (text, context_sentence, cursor_x, cursor_y, source_title, process_name, force_direct)
    selection_captured = Signal(str, str, int, int, str, str, bool)
    # Emitted asynchronously AFTER selection_captured so UIA never slows down word lookup!
    context_sentence_ready = Signal(str, str)  # (selected_word, extracted_sentence)
    ocr_hotkey_triggered = Signal()
    global_click = Signal(int, int)

    def __init__(self, config: AppConfig, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.config = config
        self._own_pid = os.getpid()
        self._mouse_listener: mouse.Listener | None = None
        self._hotkey_listener: keyboard.GlobalHotKeys | None = None
        self._capture_lock = threading.Lock()
        self._capture_seq = 0
        self._suppressed: bool = False
        self._suppress_until: float = 0.0

        self._press_pos: tuple[int, int] | None = None
        self._press_time: float = 0.0
        self._last_up_pos: tuple[int, int] = (0, 0)
        self._last_up_time: float = 0.0

    def start(self) -> None:
        self.stop()
        try:
            self._mouse_listener = mouse.Listener(on_click=self._on_click)
            self._mouse_listener.daemon = True
            self._mouse_listener.start()
        except Exception:
            self._mouse_listener = None
        self._start_hotkey()

    def _start_hotkey(self) -> None:
        if self._hotkey_listener is not None:
            try:
                self._hotkey_listener.stop()
            except Exception:
                pass
            self._hotkey_listener = None

        hk = (self.config.hotkey or "<alt>+q").strip()
        ocr_hk = (self.config.ocr_hotkey or "<alt>+s").strip()
        hotkeys: dict[str, object] = {}
        if hk:
            hotkeys[hk] = self._on_hotkey_triggered
        if ocr_hk and ocr_hk.lower() != hk.lower():
            hotkeys[ocr_hk] = self._on_ocr_hotkey_triggered
        if not hotkeys:
            return
        try:
            self._hotkey_listener = keyboard.GlobalHotKeys(hotkeys)  # type: ignore[arg-type]
            self._hotkey_listener.daemon = True
            self._hotkey_listener.start()
        except Exception:
            try:
                self._hotkey_listener = keyboard.GlobalHotKeys(
                    {"<alt>+q": self._on_hotkey_triggered, "<alt>+s": self._on_ocr_hotkey_triggered}
                )
                self._hotkey_listener.daemon = True
                self._hotkey_listener.start()
            except Exception:
                pass

    def reload_hotkey(self) -> None:
        self._start_hotkey()

    def set_suppressed(self, suppressed: bool) -> None:
        """Temporarily suppress global mouse-selection triggers (e.g. during OCR snip overlay)."""
        self._suppressed = bool(suppressed)
        if suppressed:
            self._press_pos = None

    def suppress_for(self, seconds: float) -> None:
        """Ignore mouse-selection triggers for a short cooldown window."""
        self._suppress_until = max(self._suppress_until, time.monotonic() + max(0.0, seconds))
        self._press_pos = None

    def stop(self) -> None:
        if self._mouse_listener is not None:
            try:
                self._mouse_listener.stop()
            except Exception:
                pass
            self._mouse_listener = None
        if self._hotkey_listener is not None:
            try:
                self._hotkey_listener.stop()
            except Exception:
                pass
            self._hotkey_listener = None

    def _on_click(self, x: int, y: int, button: mouse.Button, pressed: bool) -> None:
        if button != mouse.Button.left:
            return
        now = time.monotonic()
        if self._suppressed or now < self._suppress_until:
            self._press_pos = None
            return
        if pressed:
            self._press_pos = (x, y)
            self._press_time = now
            self.global_click.emit(x, y)
            return

        if self._press_pos is None:
            return
        px, py = self._press_pos
        press_dt = now - self._press_time
        drag_dist = math.hypot(x - px, y - py)

        is_drag = drag_dist >= 10 and 0.03 <= press_dt <= 5.0
        is_double_click = (
            drag_dist <= 8
            and press_dt <= 0.28
            and (now - self._last_up_time) <= 0.45
            and math.hypot(x - self._last_up_pos[0], y - self._last_up_pos[1]) <= 10
        )

        self._last_up_pos = (x, y)
        self._last_up_time = now
        self._press_pos = None

        if not (is_drag or is_double_click):
            return
        if not self.config.enabled or self.config.trigger_mode == "hotkey":
            return
        if _is_modifier_down():
            return

        self._capture_seq += 1
        seq = self._capture_seq
        threading.Thread(
            target=self._capture_worker,
            args=(seq, x, y, False, False),
            daemon=True,
        ).start()

    def _on_hotkey_triggered(self) -> None:
        if not self.config.enabled:
            return
        x, y = get_cursor_pos()
        self._capture_seq += 1
        seq = self._capture_seq
        threading.Thread(
            target=self._capture_worker,
            args=(seq, x, y, True, True),
            daemon=True,
        ).start()

    def _on_ocr_hotkey_triggered(self) -> None:
        self.ocr_hotkey_triggered.emit()

    def _capture_worker(
        self,
        seq: int,
        x: int,
        y: int,
        force_direct: bool,
        from_hotkey: bool,
    ) -> None:
        if not self._capture_lock.acquire(timeout=0.35):
            return
        try:
            # Drop stale selection if user already initiated a newer selection
            if seq != self._capture_seq:
                return

            pid, proc_name, win_title = get_foreground_window_info()
            if pid == self._own_pid:
                return
            if not from_hotkey:
                bl = {p.lower() for p in self.config.blacklist}
                if proc_name and proc_name in bl:
                    return

            # Minimal settle delay so target app finalizes selection without sluggishness
            time.sleep(0.045 if from_hotkey else 0.015)
            if seq != self._capture_seq:
                return

            copied = _capture_selection_atomic(from_hotkey=from_hotkey)
            if seq != self._capture_seq:
                return

            cleaned = clean_text(copied)
            if not cleaned:
                return
            detected_lang = detect_text_language(cleaned)
            min_len = 1 if detected_lang in ("zh-CN", "zh-TW", "ja", "ko") else self.config.min_word_length
            if len(cleaned) < min_len:
                return
            eff_max_len = max(int(self.config.max_text_length or 2000), 1500)
            if not from_hotkey and len(cleaned) > eff_max_len:
                return
            if not from_hotkey:
                if self.config.ignore_non_english and self.config.source_lang == "en":
                    if not is_likely_english(cleaned):
                        return
                elif not is_meaningful_selection(cleaned):
                    return

            pinned = (self.config.pinned_paper or "").strip()
            if pinned:
                source = pinned
            elif self.config.auto_record_source:
                source = win_title
            else:
                source = ""

            if seq != self._capture_seq:
                return

            # Emit word IMMEDIATELY (< 50ms!) so local dictionary popup opens instantaneously!
            self.selection_captured.emit(cleaned, "", x, y, source, proc_name, force_direct)

            # Skip surrounding-sentence capture when user already selected a full sentence/paragraph
            if not is_paragraph_or_sentence(cleaned):
                threading.Thread(
                    target=self._extract_sentence_async,
                    args=(seq, cleaned),
                    daemon=True,
                ).start()
        finally:
            self._capture_lock.release()

    def _extract_sentence_async(self, seq: int, cleaned_word: str) -> None:
        # Yield briefly so instant word popup paints cleanly before UIA COM/IPC starts
        time.sleep(0.06)
        if seq != self._capture_seq:
            return
        sentence = _extract_context_sentence_uia(cleaned_word)
        if sentence and seq == self._capture_seq:
            self.context_sentence_ready.emit(cleaned_word, sentence)
