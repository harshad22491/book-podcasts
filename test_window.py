from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, call, patch

from engine import Magnitude


MODEL = "local:qwen3.5-2b-q4_k_m:test"
READY = {"data": [{"id": MODEL}]}
AUTO = {"current": {"_tag": "Auto"}}
SET = {"context": {"tokens": 4096}}
ACTIVE = {"current": {"tokens": 4096}}
MANUAL = {"current": {"_tag": "Manual", "tokens": 8192}}


class WindowTests(TestCase):
    def setUp(self):
        self.enterContext(patch("engine.time.sleep"))
        self.local = self.enterContext(patch("engine.local", side_effect=[ConnectionError(), READY]))
        self.launch = self.enterContext(patch("engine.subprocess.Popen"))
        self.launch.return_value.poll.return_value = None
        self.ai = Magnitude(Mock())
        self.ai.recovery_dir = Path(self.enterContext(TemporaryDirectory()))
        self.command = self.ai.context_command = Mock()

    def test_own_server_uses_4096_then_restores_auto(self):
        self.command.side_effect = [AUTO, SET, ACTIVE, {}]
        with self.ai:
            self.assertEqual(self.ai.model, MODEL)
            self.assertEqual(self.command.call_args_list, [call(), call("4096")])
        self.assertEqual(self.command.call_args_list, [call(), call("4096"), call(), call("auto")])
        self.launch.return_value.terminate.assert_called_once()

    def test_user_change_during_session_survives_close(self):
        self.command.side_effect = [AUTO, SET, MANUAL]
        with self.ai:
            self.assertEqual(self.ai.model, MODEL)
        self.assertEqual(self.command.call_args_list, [call(), call("4096"), call()])

    def test_existing_manual_limit_is_untouched(self):
        self.command.return_value = MANUAL
        with self.ai:
            self.assertEqual(self.ai.model, MODEL)
        self.command.assert_called_once_with()

    def test_interrupted_owned_session_is_restored(self):
        self.command.side_effect = [AUTO, SET, ACTIVE, ACTIVE, {}]
        self.ai.model = MODEL
        self.ai.configure_small_window("magnitude.exe")
        self.assertTrue(self.ai.restore_file.is_file())
        self.ai.restore_context = None
        self.ai.configure_small_window("magnitude.exe")
        self.ai.close()
        self.assertFalse(self.ai.restore_file.exists())
        self.command.assert_called_with("auto")

    def test_external_server_is_untouched(self):
        self.local.side_effect = [READY]
        with self.ai:
            self.assertEqual(self.ai.model, MODEL)
        self.command.assert_not_called()
        self.launch.assert_not_called()

    def test_failed_restore_warns_and_still_stops_own_server(self):
        self.command.side_effect = [AUTO, SET, ACTIVE, OSError()]
        with self.ai:
            self.ai.report.reset_mock()
        self.assertIn("restore", self.ai.report.call_args.args[0])
        self.launch.return_value.terminate.assert_called_once()
