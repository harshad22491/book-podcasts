import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from books import BookError


def render(turns, destination):
    exe = shutil.which("ffmpeg")
    if not exe:
        raise BookError("FFmpeg is missing. Your script and summaries are saved.")
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        temp = Path(tmp)
        lines, wav, mp3 = temp/"lines.json", temp/"episode.wav", temp/"episode.mp3"
        lines.write_text(json.dumps(turns), encoding="utf-8")
        shell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
        reader = Path(__file__).with_name("speak.ps1")
        common = dict(creationflags=subprocess.CREATE_NO_WINDOW, capture_output=True,
                      check=True, timeout=max(300, sum(len(t[1].split()) for t in turns)))
        try:
            subprocess.run([str(shell), "-NoProfile", "-NonInteractive", "-ExecutionPolicy",
                            "RemoteSigned", "-File", str(reader), str(lines), str(wav)], **common)
        except subprocess.SubprocessError as exc:
            raise BookError("Speech failed. Check Windows English voices David and Zira and script permissions.") from exc
        try:
            subprocess.run([exe, "-nostdin", "-v", "error", "-i", str(wav), "-map_metadata",
                            "-1", "-codec:a", "libmp3lame", "-b:a", "96k", str(mp3)], **common)
        except subprocess.SubprocessError as exc:
            raise BookError("Audio encoding failed. Check FFmpeg and available disk space.") from exc
        if mp3.stat().st_size < 2048:
            raise BookError("The audio was too short. Please retry.")
        mp3.replace(destination)
