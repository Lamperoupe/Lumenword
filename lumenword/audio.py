"""Audio pronunciation player with local MP3 cache and Windows SAPI fallback."""

from __future__ import annotations

import hashlib
import subprocess
import sys
import threading
from pathlib import Path
from urllib.parse import quote

import httpx
from PySide6.QtCore import QObject, QUrl, Signal
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer

from lumenword.config import get_data_dir


class AudioPlayer(QObject):
    """Plays US/UK pronunciation via Youdao MP3 (cached) with SAPI TTS fallback."""

    _file_ready = Signal(str)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._cache_dir = get_data_dir() / "audio_cache"
        self._cache_dir.mkdir(parents=True, exist_ok=True)
        self._audio_output = QAudioOutput(self)
        self._audio_output.setVolume(0.9)
        self._player = QMediaPlayer(self)
        self._player.setAudioOutput(self._audio_output)
        self._file_ready.connect(self._play_local_file)

    def play(self, word: str, accent: str = "us", url: str = "") -> None:
        word = (word or "").strip()
        if not word:
            return
        accent = "uk" if accent == "uk" else "us"
        target_url = url.strip() or (
            f"https://dict.youdao.com/dictvoice?audio={quote(word)}&type={'1' if accent == 'uk' else '2'}"
        )
        key = hashlib.md5(f"{accent}:{word.lower()}".encode("utf-8")).hexdigest()
        cache_file = self._cache_dir / f"{key}.mp3"

        if cache_file.exists() and cache_file.stat().st_size > 200:
            self._play_local_file(str(cache_file))
            return

        threading.Thread(
            target=self._download_and_play,
            args=(word, target_url, cache_file),
            daemon=True,
        ).start()

    def _download_and_play(self, word: str, url: str, cache_file: Path) -> None:
        try:
            with httpx.Client(timeout=6.0, follow_redirects=True) as client:
                r = client.get(url, headers={"User-Agent": "Mozilla/5.0"})
                if r.status_code == 200 and len(r.content) > 200:
                    cache_file.write_bytes(r.content)
                    self._file_ready.emit(str(cache_file))
                    return
        except Exception:
            pass
        # Offline fallback: Windows SAPI5 TTS (hidden PowerShell)
        self._speak_sapi_fallback(word)

    def _play_local_file(self, path: str) -> None:
        self._player.stop()
        self._player.setSource(QUrl.fromLocalFile(path))
        self._player.play()

    @staticmethod
    def _speak_sapi_fallback(text: str) -> None:
        if sys.platform == "darwin":
            try:
                subprocess.Popen(
                    ["say", text],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            except Exception:
                pass
            return
        if sys.platform != "win32":
            return
        safe = text.replace("'", "''")
        ps_cmd = (
            "Add-Type -AssemblyName System.Speech; "
            "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
            f"$s.Speak('{safe}')"
        )
        try:
            creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            subprocess.Popen(
                ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps_cmd],
                creationflags=creation_flags,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except Exception:
            pass
