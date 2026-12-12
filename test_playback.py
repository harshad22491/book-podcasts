from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from playback import Player


class Playback(TestCase):
    def setUp(self):
        self.player = Player()
        self.status = {"length": "60000", "position": "15000", "mode": "playing"}
        self.commands = []
        dll = self.enterContext(patch("playback.ctypes.WinDLL", create=True))
        dll.return_value.mciSendStringW.side_effect = self.send
        self.enterContext(patch.object(Path, "resolve", return_value=Path("episode.mp3")))
        self.enterContext(patch.object(Path, "is_file", return_value=True))
        self.player.open("episode.mp3")
        self.addCleanup(self.player.close)
        self.commands.clear()

    def send(self, command, result, size, window):
        action, _, target = command.partition(" ")
        _, _, args = target.partition(" ")
        if action == "status":
            result.value = self.status[args]
        else:
            self.commands.append((action, args))
        return 0

    def test_seek_clamps_to_start_and_resumes_playing_track(self):
        self.player.seek(-1000)
        self.assertEqual(self.commands, [("seek", "to 0"), ("play", "")])

    def test_paused_seek_waits_for_explicit_resume(self):
        self.player.pause()
        self.status["mode"] = "paused"
        self.player.pause()
        self.player.seek(15000)
        self.assertEqual(self.commands, [("pause", ""), ("seek", "to 15000")])
        self.commands.clear()
        self.player.play()
        self.assertEqual(self.commands, [("play", "")])

    def test_seek_past_end_stops_until_play_restarts_track(self):
        self.player.seek(65000)
        self.assertEqual(self.commands, [("seek", "to 60000")])
        self.status.update(position="60000", mode="stopped")
        self.player.play()
        self.assertEqual(self.commands[1:], [("seek", "to start"), ("play", "")])

    def test_unreadable_length_closes_track_and_allows_retry(self):
        self.status["length"] = "unknown"
        with self.assertRaisesRegex(RuntimeError, "timing"):
            self.player.open("episode.mp3")
        self.assertEqual(self.commands[-1], ("close", ""))
        self.assertEqual(self.player.duration(), 0)
        self.assertFalse(self.player.playing())
        self.status["length"] = "30000"
        self.player.open("episode.mp3")
        self.assertEqual(self.player.duration(), 30000)
