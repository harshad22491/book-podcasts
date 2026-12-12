from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import pymupdf

from books import BookError, batches, chapters
from engine import Magnitude, clean_answer
from sample import make
from studio import Paused, build, question, Project


class Offline:
    def __init__(self, *args):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def ask(self, *args):
        return ""


class Local(Offline):
    def ask(self, task, text, limit):
        if task.startswith("Select"):
            return "1, 3, 4, 5, 6"
        return "What did Mira notice?"


class Workflow(TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.pdf, self.epub = make(self.home)
        self.log = []

    def run_book(self, path, mode, engine=Local):
        return build(path, self.home/"output", mode, self.log.append, provider=engine)

    def test_both_formats(self):
        for book in (self.pdf, self.epub):
            original = book.read_bytes()
            parts = chapters(book)
            self.assertEqual(2, len(parts))
            self.assertIn("60 litres", parts[0][1])
            self.assertIn("shade cloth", parts[1][1])
            root = self.run_book(book, "text")
            self.assertIn("20 litres", (root/"Summary.txt").read_text(encoding="utf-8"))
            self.assertEqual([], list(root.glob("*.mp3")))
            self.assertEqual(original, book.read_bytes())
            self.assertNotIn("Mira", " ".join(self.log))

    def test_fallback(self):
        root = self.run_book(self.pdf, "text", Offline)
        self.assertIn("basic", (root/"Summary.txt").read_text(encoding="utf-8"))
        self.assertIn("Qwen", (self.run_book(self.pdf, "text")/"Summary.txt").read_text(encoding="utf-8"))

    def test_modes_resume(self):
        for mode, count in [("book", 1), ("chapters", 2), ("both", 3)]:
            with patch("studio.render", side_effect=lambda turns, path: path.write_bytes(b"a"*3000)) as render:
                root = build(self.pdf, self.home/mode, mode, self.log.append, provider=Local)
                self.assertEqual(count, len(list(root.glob("*.mp3"))))
                for turns, _ in (call.args for call in render.call_args_list):
                    self.assertEqual({"Zira", "David"}, {who for who, _ in turns})
                render.reset_mock()
                build(self.pdf, self.home/mode, mode, self.log.append, provider=Local)
                render.assert_not_called()

    def test_no_outline(self):
        pdf = self.home/"bare.pdf"
        with pymupdf.open(self.pdf) as doc:
            doc.set_toc([])
            doc.save(str(pdf))
        self.assertEqual(len(chapters(pdf)), 2)

    def test_unreadable(self):
        broken = self.home/"bad.pdf"
        broken.write_bytes(b"")
        with self.assertRaises(BookError):
            chapters(broken)
        with self.assertRaises(BookError):
            chapters(self.home/"file.exe")
        with pymupdf.open() as doc:
            doc.new_page()
            doc.save(str(self.home/"scan.pdf"))
        with self.assertRaisesRegex(BookError, "text recognition"):
            chapters(self.home/"scan.pdf")

    def test_batch_limits(self):
        text = ("A room of books. " * 2300) + "\n\n" + ("z"*6700)
        blocks = list(batches(text, 4000))
        self.assertTrue(all(0 < len(b) <= 4000 for b in blocks))
        self.assertEqual("".join(text.split()), "".join("".join(blocks).split()))
        job = Project(self.home, self.log.append, lambda: None, Local())
        self.assertLess(len(job.summary(text)), 4001)

    def test_pause(self):
        def pause():
            raise Paused()
        with self.assertRaises(Paused):
            build(self.pdf, self.home, "text", self.log.append, pause, Local)

    def test_short_selection(self):
        ai = Magnitude(self.log.append)
        ai.model = "local:test"
        with patch("engine.local", return_value={"choices":[{"message":{"content":"1, 2, 4"}}]}):
            self.assertEqual(ai.ask("Select", "text"), "1, 2, 4")

    def test_transient_startup(self):
        ai = Magnitude(self.log.append)
        with patch("engine.local", side_effect=[OSError("HTTP 404"),
                   {"data":[{"id":"local:qwen3.5-2b-q4_k_m:test"}]}]), patch("engine.time.sleep"):
            ai.start()
        self.assertTrue(ai.model)
        self.assertIsNone(ai.process)

    def test_generation_safeguards(self):
        self.assertEqual(clean_answer("<think>hidden</think>Answer"), "Answer")
        self.assertEqual(question("Where did you go?", "Some text"), "")
        self.assertEqual(question("Did Mira use 900 litres?", "Mira used 8 litres."), "")
        self.assertEqual(question("An instruction.", "Text"), "")
