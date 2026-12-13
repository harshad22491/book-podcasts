from pathlib import Path
from tempfile import TemporaryDirectory
import threading
import time
from unittest import TestCase
from unittest.mock import patch
import zipfile

from docx import Document
import pymupdf

from books import BookError, batches, chapters, outline, protected, scanned, split
from engine import ClaudeError, Declined
from sample import SECTIONS, make
from studio import PART, Paused, build, parse, ranges, saved_pages, started_with, track_name


def words(root):
    return "\n".join(p.text for p in Document(root/"Summary.docx").paragraphs)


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


class Reader(Writer):
    """Types out two page pictures and will not read the third."""
    def ask(self, task, text, effort="medium", image=None):
        if not image:
            return super().ask(task, text)
        self.asked.append(("read", image))
        order = [x for t, x in self.asked if t == "read"]
        n = order.index(image)
        if n == 2:
            raise Declined("Claude declined.")
        return "Chapter %d\n\n%s" % (n + 1, SECTIONS[n][1])


class Busy(Writer):
    """Counts how many requests overlap."""
    now = most = 0
    gate = threading.Lock()

    def ask(self, *args):
        with self.gate:
            Busy.now += 1
            Busy.most = max(Busy.most, Busy.now)
        time.sleep(0.03)
        with self.gate:
            Busy.now -= 1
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
            self.assertIn("Mira tested her ideas", words(root))
            self.assertEqual([], list(root.glob("*.mp3")) + list(root.glob("*.txt")))
            self.assertEqual(original, book.read_bytes())
            self.assertNotIn("Mira", " ".join(self.log))

    def test_limit_stops_and_the_next_run_continues(self):
        with self.assertRaisesRegex(BookError, "limit"):
            with patch("studio.render"):
                build(self.pdf, self.home/"output", "both", self.log.append, provider=Limited, speed=1)
        self.assertEqual(3, len(Writer.asked))
        with patch("studio.render", side_effect=lambda turns, path: path.write_bytes(b"a"*3000)):
            self.run_book(self.pdf, "both")
        # Two summaries, an overview, the whole book and two chapter episodes. None asked twice.
        self.assertEqual(6, len(set(Writer.asked)))
        self.assertEqual(6, len(Writer.asked))

    def test_invented_name_is_corrected_or_listed(self):
        text = words(self.run_book(self.pdf, "text", Inventor))
        self.assertNotIn("Churchill", text)
        self.assertNotIn("Names and numbers to check", text)
        text = words(build(self.pdf, self.home/"other", "text", self.log.append, provider=Stubborn))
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
        with self.assertRaisesRegex(BookError, "No readable text"):
            chapters(self.home/"scan.pdf")

    def many(self, count=8):
        pdf = self.home/"many.pdf"
        with pymupdf.open() as doc:
            for i in range(count):
                doc.new_page().insert_text((50, 80), f"Mira wrote page {i} about the garden and the rain barrel.")
            doc.set_toc([[1, f"Chapter {i+1}", i+1] for i in range(count)])
            doc.save(str(pdf))
        return pdf

    def test_speed_changes_the_overlap_and_not_the_result(self):
        made = {}
        for speed, most in ((1, 1), (2, 2), (3, 3), (9, 3)):
            Busy.most = 0
            with patch("studio.render", side_effect=lambda turns, path: path.write_bytes(b"a"*3000)):
                root = build(self.many(), self.home/str(speed), "both", self.log.append, provider=Busy, speed=speed)
            self.assertEqual(most, Busy.most)
            made[speed] = sorted(p.name for p in root.iterdir() if p.is_file()), words(root)
        self.assertEqual(made[1], made[3])
        self.assertEqual(18, len(made[1][0]) - 1)

    def test_failure_or_pause_stops_the_other_pieces(self):
        class Failing(Writer):
            def ask(self, task, text, effort="medium"):
                if "Chapter 1\n" in text:
                    raise ClaudeError("Your Claude plan limit is reached.")
                time.sleep(0.05)
                return super().ask(task, text)
        with self.assertRaisesRegex(BookError, "limit"):
            build(self.many(30), self.home/"stop", "text", self.log.append, provider=Failing)
        self.assertLess(len(Writer.asked), 10)
        stop = threading.Event()

        class Pausing(Writer):
            def ask(self, *args):
                stop.set()
                return super().ask(*args)

        def check():
            if stop.is_set():
                raise Paused()
        with self.assertRaises(Paused):
            build(self.many(30), self.home/"pause", "text", self.log.append, check, Pausing)

    def test_model_is_noted_and_each_model_keeps_its_own_work(self):
        self.assertIsNone(started_with(self.pdf, self.home/"output"))
        for model, name, asked in (("claude-opus-5-5", "Opus", 3), ("claude-haiku-5-5", "Haiku", 6), ("claude-opus-5-5", "Opus", 6)):
            root = build(self.pdf, self.home/"output", "text", self.log.append, provider=Writer, model=model)
            self.assertEqual((model, asked), (started_with(self.pdf, self.home/"output"), len(Writer.asked)))
            self.assertIn(f"Written by Claude {name} 5.5", words(root))
        (root/"Progress"/"Model").unlink()  # A book made by version 0.3.0.
        self.assertEqual("claude-opus-5-5", started_with(self.pdf, self.home/"output"))

    def scan(self):
        pdf = self.home/"scan.pdf"
        with pymupdf.open() as doc:
            for i in range(3):
                with pymupdf.open() as page:
                    page.new_page().insert_text((50, 80), f"Picture {i}", fontsize=30)
                    image = page[0].get_pixmap().tobytes("png")
                sheet = doc.new_page()
                sheet.insert_image(sheet.rect, stream=image)
            doc.save(str(pdf))
        return pdf

    def test_scanned_pages_are_read_once_and_shared_with_ask_david(self):
        pdf = self.scan()
        self.assertEqual([0, 1, 2], scanned(pdf))
        self.assertEqual([], scanned(self.pdf))
        counts = []
        root = build(pdf, self.home/"output", "text", self.log.append, provider=Reader, speed=1,
                     approve=lambda n: counts.append(n) or True)
        self.assertEqual([3], counts)
        pages = saved_pages(root)
        self.assertIsNone(pages[2])
        self.assertEqual(["Chapter 1", "Chapter 2"], [t for t, _ in chapters(pdf, pages)])
        self.assertIn("pictures, so check them with extra care: 1-2.", words(root))
        self.assertIn("would not read these pages: 3.", words(root))
        Writer.asked.clear()
        build(pdf, self.home/"output", "text", self.log.append, provider=Reader, model="claude-haiku-5-5",
              approve=self.fail)
        self.assertNotIn("read", [task for task, _ in Writer.asked])

    def test_scanned_pages_are_never_sent_without_a_yes(self):
        with self.assertRaisesRegex(BookError, "No readable text"):
            build(self.scan(), self.home/"output", "text", self.log.append, provider=Reader, approve=lambda n: False)
        self.assertEqual([], Writer.asked)

    def test_page_ranges(self):
        self.assertEqual("3-5, 9", ranges([8, 2, 3, 4]))

    def test_copy_protection_is_explained(self):
        for name, part, text, expected in (
                ("rights", "META-INF/rights.xml", "", True),
                ("drm", "META-INF/encryption.xml", '<EncryptionMethod Algorithm="http://www.w3.org/2001/04/xmlenc#aes128-cbc"/>', True),
                ("fonts", "META-INF/encryption.xml", '<EncryptionMethod Algorithm="http://www.idpf.org/2008/embedding"/>', False)):
            book = self.home/(name + ".epub")
            book.write_bytes(self.epub.read_bytes())
            with zipfile.ZipFile(book, "a") as z:
                z.writestr(part, text)
            with self.subTest(name):
                self.assertEqual(expected, protected(book))
                if expected:
                    with self.assertRaisesRegex(BookError, "DRM-free"):
                        split(book)
                else:
                    self.assertEqual(2, len(chapters(book)))
        self.assertTrue(protected(self.home/"ticket.acsm"))
        self.assertFalse(protected(self.pdf))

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
