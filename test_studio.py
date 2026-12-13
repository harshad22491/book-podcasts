from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import pymupdf

from books import BookError, batches, chapters, outline, split
from engine import ClaudeError
from sample import make
from studio import PART, Paused, build, parse, track_name


class Writer:
    """Stands in for Claude. Counts requests so tests can see what was reused."""
    asked = []

    def __init__(self, *args):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def ask(self, task, text, effort="medium"):
        self.asked.append((task, text))
        if "podcast conversation" in task:
            return "Zira: What did Mira notice?\nDavid: The covered soil stayed damp."
        return "Mira tested her ideas in the library garden and wrote down the results for others."


class Limited(Writer):
    """Runs out of plan usage after three answers."""
    def ask(self, *args):
        if len(self.asked) == 3:
            raise ClaudeError("Your Claude plan limit is reached.")
        return super().ask(*args)


class Inventor(Writer):
    """Adds a name that is not in the book, and removes it only when told to."""
    stubborn = False

    def ask(self, task, text, effort="medium"):
        reply = super().ask(task, text)
        return reply if "DRAFT" in text and not self.stubborn else reply + " It was like Churchill said."


class Stubborn(Inventor):
    stubborn = True


class Workflow(TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.pdf, self.epub = make(self.home)
        self.log = []
        Writer.asked.clear()

    def run_book(self, path, mode, engine=Writer):
        return build(path, self.home/"output", mode, self.log.append, provider=engine)

    def test_both_formats(self):
        for book in (self.pdf, self.epub):
            original = book.read_bytes()
            parts = chapters(book)
            self.assertEqual(2, len(parts))
            self.assertIn("60 litres", parts[0][1])
            self.assertIn("shade cloth", parts[1][1])
            root = self.run_book(book, "text")
            self.assertIn("Mira tested her ideas", (root/"Summary.txt").read_text(encoding="utf-8"))
            self.assertEqual([], list(root.glob("*.mp3")))
            self.assertEqual(original, book.read_bytes())
            self.assertNotIn("Mira", " ".join(self.log))

    def test_limit_stops_and_the_next_run_continues(self):
        with self.assertRaisesRegex(BookError, "limit"):
            with patch("studio.render"):
                self.run_book(self.pdf, "both", Limited)
        self.assertEqual(3, len(Writer.asked))
        with patch("studio.render", side_effect=lambda turns, path: path.write_bytes(b"a"*3000)):
            self.run_book(self.pdf, "both")
        # Two summaries, an overview, the whole book and two chapter episodes. None asked twice.
        self.assertEqual(6, len(set(Writer.asked)))
        self.assertEqual(6, len(Writer.asked))

    def test_invented_name_is_corrected_or_listed(self):
        text = (self.run_book(self.pdf, "text", Inventor)/"Summary.txt").read_text(encoding="utf-8")
        self.assertNotIn("Churchill", text)
        self.assertNotIn("Names and numbers to check", text)
        text = (build(self.pdf, self.home/"other", "text", self.log.append, provider=Stubborn)
                / "Summary.txt").read_text(encoding="utf-8")
        self.assertIn("Names and numbers to check", text)
        self.assertNotIn("Churchill", " ".join(self.log))

    def test_modes_resume(self):
        for mode, count in [("book", 1), ("chapters", 2), ("both", 3)]:
            with patch("studio.render", side_effect=lambda turns, path: path.write_bytes(b"a"*3000)) as render:
                root = build(self.pdf, self.home/mode, mode, self.log.append, provider=Writer)
                self.assertEqual(count, len(list(root.glob("*.mp3"))))
                for turns, _ in (call.args for call in render.call_args_list):
                    self.assertEqual({"Zira", "David"}, {who for who, _ in turns})
                render.reset_mock()
                build(self.pdf, self.home/mode, mode, self.log.append, provider=Writer)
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

    def test_long_chapter_is_read_to_the_end(self):
        pdf = self.home/"long.pdf"
        body = "Mira watered the garden. " * 40
        with pymupdf.open() as doc:
            for i in range(90):
                doc.new_page().insert_textbox((50, 50, 550, 800), body + f"Page mark {i}.", fontsize=9)
            doc.save(str(pdf))
        with patch("studio.render", side_effect=lambda turns, path: path.write_bytes(b"a"*3000)):
            self.run_book(pdf, "chapters")
        scripts = [text for task, text in Writer.asked if "podcast conversation" in task]
        self.assertEqual(2, len(scripts))
        self.assertTrue(all(len(x) <= PART for x in scripts))
        self.assertIn("Page mark 0.", scripts[0])
        self.assertIn("Page mark 89.", scripts[1])

    def test_pause(self):
        def pause():
            raise Paused()
        with self.assertRaises(Paused):
            build(self.pdf, self.home, "text", self.log.append, pause, Writer)

    def test_outline_opens_parts_and_keeps_whole_chapters(self):
        rows = [(1, "Cover", 0), (1, "Prologue", 2), (1, "Part I", 4), (2, "Chapter One: May", 5),
                (3, "A scene", 6), (2, "Chapter Two: June", 8), (1, "Part II", 10), (2, "Epilogue", 11),
                (1, "Methods", 14), (2, "Survey", 15), (2, "Interviews", 16)]
        self.assertEqual([("Cover", 0), ("Prologue", 2), ("Chapter One: May", 4), ("Chapter Two: June", 8),
                          ("Epilogue", 10), ("Methods", 14)], outline(rows))
        self.assertEqual([("A", 1), ("B", 3)], outline([(1, "My Book", 1), (2, "A", 2), (2, "B", 3), (3, "b1", 4)]))

    def test_front_and_back_pages_are_left_out(self):
        pdf = self.home/"parts.pdf"
        names = ["Copyright", "Author\u2019s Note", "Part I", "Chapter One", "Art", "Notes", "Index"]
        with pymupdf.open() as doc:
            for name in names:
                doc.new_page().insert_text((50, 80), name + " page with several readable words here.")
            doc.set_toc([[1, n, i] if n not in ("Chapter One", "Art") else [2, n, i]
                         for i, n in enumerate(names, 1)])
            doc.save(str(pdf))
        kept, skipped = split(pdf)
        self.assertEqual(["Author\u2019s Note", "Chapter One", "Art"], [t for t, _ in kept])
        self.assertIn("Part I page", kept[1][1])
        self.assertEqual(["Copyright", "Notes", "Index"], skipped)

    def test_script_parsing_and_track_names(self):
        self.assertEqual([["Zira", "Why?"], ["David", "Because. And more."]],
                         parse("Sure:\n**Zira:** Why?\n\nDavid: Because.\nAnd more."))
        self.assertEqual([], parse("David: Only one host."))
        self.assertEqual("003 Chapter One February 1, 1929", track_name(3, "Chapter One: February 1, 1929"))
        self.assertEqual("004 Who What", track_name(4, 'Who? "What..."'))
