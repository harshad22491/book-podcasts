"""The window's own decisions, with dialogs, the browser and Claude replaced."""
import json
from pathlib import Path
import queue
from tempfile import TemporaryDirectory
import tkinter as tk
from unittest import TestCase
from unittest.mock import Mock, patch

import app
import finder
import settings


class Choices(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def test_first_settings_and_bad_files_fall_back(self):
        file = self.folder/"new"/"settings.json"
        first = {"episodes": "claude-opus-5-5", "david": "claude-opus-5-5", "speed": 3}
        self.assertEqual(first, settings.load(file))
        settings.save(first | {"speed": 1}, file)
        self.assertEqual(first | {"speed": 1}, settings.load(file))
        for bad in ("broken", "[]", json.dumps({"episodes": "gone", "david": ["x"], "speed": 9})):
            file.write_text(bad, encoding="utf-8")
            self.assertEqual(first, settings.load(file))

    def test_shop_addresses(self):
        self.assertEqual(("https://www.gutenberg.org/ebooks/search/?query=war+%26+peace", False),
                         finder.address("Project Gutenberg (free classics)", "war & peace"))
        self.assertEqual(("https://www.ebooks.com/", True), finder.address("eBooks.com", "war & peace"))

    def test_only_new_finished_books_are_reported_once(self):
        (self.folder/"old.pdf").write_bytes(b"old")
        watch = finder.Watch(self.folder)
        new = self.folder/"new.epub"
        (self.folder/"photo.jpg").write_bytes(b"x")
        new.write_bytes(b"1")
        self.assertEqual([], watch.fresh())
        new.write_bytes(b"12")
        self.assertEqual([], watch.fresh())
        self.assertEqual([new], watch.fresh())
        self.assertEqual([], watch.fresh())


class Window(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.saved = self.enterContext(patch("app.settings.save"))
        self.enterContext(patch("app.settings.load", return_value=dict(settings.DEFAULTS)))
        self.box = self.enterContext(patch("app.messagebox"))
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.ui = app.Window(self.root)
        self.ui.library = self.folder/"Library"

    def test_choices_are_remembered(self):
        self.ui.writer.set("Claude Haiku 5.5")
        self.ui.speed.set("2")
        self.ui.remember()
        self.saved.assert_called_once_with(
            {"episodes": "claude-haiku-5-5", "david": "claude-opus-5-5", "speed": 2})

    def test_changing_the_model_asks_before_rewriting(self):
        self.ui.source = self.folder/"book.pdf"
        for before, answer, allowed, asked in ((None, False, True, 0), ("claude-opus-5-5", False, True, 0),
                                               ("claude-haiku-5-5", False, False, 1), ("claude-haiku-5-5", True, True, 1)):
            self.box.askokcancel.reset_mock()
            self.box.askokcancel.return_value = answer
            with patch("app.started_with", return_value=before):
                self.assertEqual(allowed, self.ui.same_model())
            self.assertEqual(asked, self.box.askokcancel.call_count)

    def test_search_opens_the_shop_and_a_download_is_offered(self):
        with patch("app.webbrowser.open") as browser, patch("app.finder.downloads", return_value=self.folder):
            self.ui.find()
            _, words, shop, search = self.ui.finding
            words.insert(0, "garden")
            shop.set("eBooks.com")
            search()
        browser.assert_called_once_with("https://www.ebooks.com/")
        self.assertEqual("garden", self.root.clipboard_get())
        for name, answer, chosen in (("ticket.acsm", None, None), ("no.epub", False, None), ("yes.epub", True, "yes.epub")):
            (self.folder/name).write_bytes(b"book")
            self.box.askyesno.return_value = answer
            self.ui.arrivals()
            self.ui.arrivals()
            self.assertEqual(chosen, self.ui.source and self.ui.source.name)
        self.box.showinfo.assert_called_once()
        self.assertIsNone(self.ui.watch)
        self.assertNotIn("garden", " ".join(self.ui.events))
        self.assertNotIn(".epub", " ".join(self.ui.events))

    def test_scan_question(self):
        for choice, stopped in ((True, False), (False, False), (None, True)):
            answer = queue.Queue()
            self.box.askyesnocancel.return_value = choice
            self.ui.stop.clear()
            self.ui.ask_scans(answer, 4)
            self.assertEqual(stopped, self.ui.stop.is_set())
            self.assertEqual([] if choice is None else [choice], list(answer.queue))

    def test_work_passes_the_choices_on(self):
        self.ui.source = self.folder/"book.pdf"
        self.ui.chosen = {"episodes": "claude-haiku-5-5", "david": "claude-opus-5-5", "speed": 2}
        with patch("app.build", Mock(return_value=self.folder)) as build:
            self.ui.work("text")
        self.assertEqual(("claude-haiku-5-5", 2), (build.call_args.kwargs["model"], build.call_args.kwargs["speed"]))
        with patch("app.ListeningRoom") as room:
            self.ui.listen()
        self.assertEqual("claude-opus-5-5", room.call_args.args[-1])
        self.ui.room = None
