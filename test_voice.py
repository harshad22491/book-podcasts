import json
from pathlib import Path
import subprocess
from unittest import TestCase
from unittest.mock import patch

import voice


class Voice(TestCase):
    def setUp(self):
        self.enterContext(patch.object(subprocess, "CREATE_NO_WINDOW", 0, create=True))
        self.start = self.enterContext(patch("voice.subprocess.Popen"))
        self.proc = self.start.return_value
        self.proc.returncode = 0
        self.proc.communicate.return_value = (b"", None)
        self.addCleanup(voice.stop)

    def test_reply_and_wav_path_travel_only_through_stdin(self):
        reply = 'Private reply about Mira\u2019s "garden".'
        wav = Path("private recording.wav")
        voice.speak(reply, wav)
        args = self.start.call_args.args[0]
        self.assertEqual(args[-1], "speak")
        self.assertNotIn("Private reply", " ".join(args))
        self.assertNotIn(wav.name, " ".join(args))
        self.assertEqual(self.start.call_args.kwargs["stdin"], subprocess.PIPE)
        self.assertEqual(self.start.call_args.kwargs["stderr"], subprocess.DEVNULL)
        request = json.loads(self.proc.communicate.call_args.args[0])
        self.assertEqual(request, {"text": reply, "wav": str(wav.absolute())})

    def test_listen_returns_trimmed_utf8_question_and_rejects_silence(self):
        question = "What happened to Mira\u2019s garden?"
        self.proc.communicate.return_value = (f" {question}\r\n".encode(), None)
        self.assertEqual(voice.listen(), question)
        self.assertEqual(self.start.call_args.args[0][-1], "listen")
        self.proc.communicate.return_value = (b" \r\n", None)
        with self.assertRaisesRegex(RuntimeError, "hear a question"):
            voice.listen()

    def test_failures_give_guidance_without_revealing_private_details(self):
        private = "private recording.wav"
        self.start.side_effect = OSError(private)
        with self.assertRaisesRegex(RuntimeError, "PowerShell") as error:
            voice.listen(private)
        self.assertNotIn(private, str(error.exception))
        self.start.side_effect = None
        self.proc.communicate.return_value = (private.encode(), None)
        for code, guidance in [(11, "microphone"), (15, "WAV"), (99, "permissions")]:
            with self.subTest(code=code):
                self.proc.returncode = code
                with self.assertRaisesRegex(RuntimeError, guidance) as error:
                    voice.listen(private if code == 15 else None)
                self.assertNotIn(private, str(error.exception))

    def test_timeout_kills_and_drains_process_then_allows_retry(self):
        self.proc.communicate.side_effect = [
            subprocess.TimeoutExpired("speech", 40), (b"", None), (b"Retry?", None)
        ]
        with self.assertRaisesRegex(RuntimeError, "timed out"):
            voice.listen()
        self.proc.kill.assert_called_once_with()
        self.proc.communicate.assert_called_with()
        self.assertEqual(voice.listen(), "Retry?")

    def test_busy_voice_rejects_overlap_and_stop_discards_late_result(self):
        def interrupt(*args, **kwargs):
            with self.assertRaisesRegex(RuntimeError, "busy"):
                voice.speak("A second request")
            voice.stop()
            voice.stop()
            return b"Late question", None

        self.proc.communicate.side_effect = interrupt
        with self.assertRaisesRegex(RuntimeError, "stopped"):
            voice.listen()
        self.start.assert_called_once()
        self.proc.kill.assert_called_once_with()
