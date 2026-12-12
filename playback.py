"""Local MP3 playback with the Windows Media Control Interface."""

import ctypes
from pathlib import Path


class Player:
    """Control one track from the window thread. All times are milliseconds."""

    def __init__(self):
        self._alias = f"book{id(self):x}"
        self._send = None
        self._length = 0

    def _command(self, action, args=""):
        if self._send is None:
            raise RuntimeError("Open an MP3 first.")
        result = ctypes.create_unicode_buffer(64)
        command = f"{action} {self._alias} {args}".rstrip()
        code = self._send(command, result, len(result), None)
        if code:
            raise RuntimeError(f"Windows playback failed ({action}, MCI {code}).")
        return result.value

    def _time(self, item):
        try:
            return int(self._command("status", item))
        except ValueError:
            raise RuntimeError("Windows could not read the MP3 timing.") from None

    def open(self, path):
        self.close()
        try:
            track = Path(path).resolve(strict=True)
            if not track.is_file() or track.suffix.lower() != ".mp3":
                raise RuntimeError("Choose an MP3 file.")
        except (OSError, TypeError, ValueError):
            raise RuntimeError("The MP3 file is unavailable.") from None
        try:
            send = ctypes.WinDLL("winmm").mciSendStringW
        except (AttributeError, OSError):
            raise RuntimeError("Windows audio playback is unavailable.") from None
        send.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint, ctypes.c_void_p]
        send.restype = ctypes.c_uint
        code = send(f'open "{track}" type mpegvideo alias {self._alias}', None, 0, None)
        if code:
            raise RuntimeError(f"Windows could not open the MP3 (MCI {code}).")
        self._send = send
        try:
            self._command("set", "time format milliseconds")
            self._length = self._time("length")
            if self._length <= 0:
                raise RuntimeError("The MP3 contains no playable audio.")
        except RuntimeError:
            self.close()
            raise

    def play(self):
        if self.position() >= self._length:
            self._command("seek", "to start")
        self._command("play")

    def pause(self):
        if self.playing():
            self._command("pause")

    def seek(self, ms):
        try:
            target = max(0, min(int(ms), self._length))
        except (TypeError, ValueError, OverflowError):
            raise RuntimeError("Invalid playback position.") from None
        resume = self.playing()
        # MCI stops the device on seek, even if it was playing.
        self._command("seek", f"to {target}")
        if resume and target < self._length:
            self._command("play")

    def position(self):
        return self._time("position") if self._send else 0

    def duration(self):
        return self._length

    def playing(self):
        return self._send is not None and self._command("status", "mode") == "playing"

    def close(self):
        if self._send is not None:
            self._command("close")
            self._send = None
            self._length = 0
