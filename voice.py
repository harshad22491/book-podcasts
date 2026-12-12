"""One offline voice interaction at a time. Run listen and speak off the UI thread."""
import json
import os
from pathlib import Path
import subprocess
from threading import Lock


_lock = Lock()
_active = None
_errors = {
    10: "Check that Windows English (United States) speech recognition is installed.",
    11: "Check the default microphone and Windows microphone permissions, or type your question.",
    12: "I couldn't hear a question. Speak again or type your question.",
    13: "Check that the Microsoft David Desktop voice is installed.",
    14: "Check the default audio output. You can still read the reply.",
    15: "Windows could not open the WAV file.",
}


def stop():
    """Interrupt dictation or playback, leaving other audio processes alone."""
    global _active
    with _lock:
        if _active is not None:
            _active.kill()
            _active = None


def _run(mode, text, wav, timeout):
    global _active
    shell = Path(os.environ.get("SystemRoot", "C:/Windows")) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    script = Path(__file__).with_suffix(".ps1")
    args = [str(shell), "-NoProfile", "-NonInteractive", "-ExecutionPolicy",
            "RemoteSigned", "-File", str(script), mode]
    # Keep text and paths off the command line and out of temporary files.
    data = json.dumps({"text": text, "wav": str(Path(wav).absolute()) if wav is not None else ""})
    with _lock:
        if _active is not None:
            raise RuntimeError("Voice is busy. Stop it before trying again.")
        try:
            proc = subprocess.Popen(args, creationflags=subprocess.CREATE_NO_WINDOW,
                                    stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                    stderr=subprocess.DEVNULL)
        except OSError:
            raise RuntimeError("Could not start Windows PowerShell for speech.") from None
        _active = proc
    try:
        result, _ = proc.communicate(data.encode("ascii"), timeout=timeout)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.communicate()
        raise RuntimeError("Speech timed out. Please try again.") from None
    finally:
        with _lock:
            stopped = _active is not proc
            if not stopped:
                _active = None
    if stopped:
        raise RuntimeError("Voice stopped.")
    if proc.returncode:
        raise RuntimeError(_errors.get(proc.returncode, "Check Windows speech and PowerShell permissions."))
    return result.decode("utf-8").strip()


def listen(wav=None):
    """Recognize one English question from the default microphone or a test WAV."""
    question = _run("listen", "", wav, 40)
    if not question:
        raise RuntimeError(_errors[12])
    return question


def speak(text, wav=None):
    """Read a reply with David through the default device or into a test WAV."""
    if not text or not text.strip():
        raise RuntimeError("There is no reply to read.")
    _run("speak", text, wav, 30 + len(text.split()))
