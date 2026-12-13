from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt

from books import BookError
import word


class Summary(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "Summary.docx"

    def write(self, **changes):
        book = dict(title="The library garden", overview="Mira measured rain.\n\nThen she tested shade.",
                    chapters=[("Catching the rain", "A barrel filled.\n\nIt lasted."), ("Testing the shade", "Soil stayed damp.")],
                    note="Written by a test.", unsure={}, skipped=[])
        return word.write(self.path, **(book | changes))

    def test_layout_follows_the_owners_sample(self):
        self.assertEqual(self.path, self.write())
        doc = Document(self.path)
        self.assertEqual(["The library garden", "Overview", "Mira measured rain.", "Then she tested shade.",
                          "Contents", "1.\tCatching the rain", "2.\tTesting the shade",
                          "Chapters", "Catching the rain", "A barrel filled.", "It lasted.", "Testing the shade",
                          "Soil stayed damp.", "About this summary", "Written by a test."],
                         [p.text for p in doc.paragraphs])
        page = doc.sections[0]
        self.assertAlmostEqual(Cm(21), page.page_width, delta=Cm(0.02))
        self.assertAlmostEqual(Cm(29.7), page.page_height, delta=Cm(0.02))
        self.assertEqual({Cm(2.54)}, {page.left_margin, page.right_margin, page.top_margin, page.bottom_margin})
        for p in (p for p in doc.paragraphs if "\t" not in p.text):
            self.assertEqual(WD_ALIGN_PARAGRAPH.JUSTIFY, p.style.paragraph_format.alignment)
            self.assertEqual(("Aptos", Pt(12), Pt(8)),
                             (p.style.font.name, p.style.font.size, p.style.paragraph_format.space_after))
        rows = {p.text: p for p in doc.paragraphs}
        self.assertTrue(rows["Chapters"].paragraph_format.page_break_before)
        self.assertTrue(rows["Catching the rain"].style.font.bold)
        self.assertFalse(rows["A barrel filled."].style.font.bold)

    def test_only_chapters_are_numbered_and_word_can_navigate_them(self):
        self.write()
        doc = Document(self.path)
        numbered = [p.text for p in doc.paragraphs if p._p.pPr is not None and p._p.pPr.numPr is not None]
        self.assertEqual(["Catching the rain", "Testing the shade"], numbered)
        self.assertEqual({"Heading 2"}, {p.style.name for p in doc.paragraphs if p.text in numbered})

    def test_contents_lines_jump_to_their_chapters(self):
        self.write()
        xml = Document(self.path).element.xml
        for n in (1, 2):
            self.assertEqual(1, xml.count(f'w:anchor="chapter_{n}"'))
            self.assertEqual(1, xml.count(f'w:name="chapter_{n}"'))

    def test_doubtful_names_and_left_out_pages_are_listed(self):
        self.write(unsure={"Testing the shade": ["Churchill", "46"]}, skipped=["Index", "Notes"], scans=["Read: 3-5."])
        text = "\n".join(p.text for p in Document(self.path).paragraphs)
        self.assertIn("Names and numbers to check", text)
        self.assertIn("Testing the shade: Churchill, 46", text)
        self.assertIn("Left out\nIndex, Notes", text)
        self.assertIn("Scanned pages\nRead: 3-5.", text)

    def test_characters_word_cannot_store_are_dropped(self):
        self.write(overview="Damp\x0c soil\x00.")
        self.assertIn("Damp soil.", [p.text for p in Document(self.path).paragraphs])

    def test_summary_open_in_word_is_saved_beside_it(self):
        replace = Path.replace

        def locked(names):
            def move(source, target):
                if Path(target).name in names:
                    raise PermissionError
                return replace(source, target)
            return patch.object(Path, "replace", move)
        with locked({"Summary.docx"}):
            self.assertEqual("Summary (new).docx", self.write().name)
        with locked({"Summary.docx", "Summary (new).docx"}), self.assertRaisesRegex(BookError, "Close"):
            self.write()
        self.assertEqual(["Summary (new).docx"], [p.name for p in self.path.parent.iterdir()])
