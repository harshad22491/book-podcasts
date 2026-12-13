from unittest import TestCase

from retrieval import Index
from sample import SECTIONS


class Retrieval(TestCase):
    def index(self, sections=SECTIONS):
        book = Index(sections)
        self.addCleanup(book.close)
        return book

    def test_overview_samples_beginning_middle_and_end_despite_playback_and_history(self):
        sections = [(f"Part {i}", f"Scene {i}.") for i in range(1, 10)]
        book = self.index(sections)
        for question in ("What is the main idea of this book?", "Summarize the book",
                         "What are the main themes?", "What is this book about?",
                         "What recurring themes does the book explore?",
                         "Give me a brief overview of the entire book."):
            with self.subTest(question=question):
                hits = book.search(question, previous="Scene in chapter 2", chapter=3)
                self.assertEqual([1, 5, 9], [hit[0] for hit in hits])

    def test_overview_handles_empty_short_and_unsectioned_books(self):
        self.assertEqual([], self.index([]).search("Themes?"))
        hits = self.index().search("Summarise the whole book")
        self.assertEqual([(1, *SECTIONS[0]), (2, *SECTIONS[1])], hits)
        text = "Opening. " * 500 + "Middle. " * 500 + "Ending. " * 500
        hits = self.index([("Book text", text)]).search("Key takeaways?")
        self.assertEqual(3, len(hits))
        for (_, _, passage), marker in zip(hits, ("Opening.", "Middle.", "Ending.")):
            self.assertIn(marker, passage)
            self.assertLessEqual(len(passage), 660)

    def test_overview_keeps_chapter_and_topic_limits(self):
        book = self.index()
        self.assertEqual([(2, *SECTIONS[1])], book.search("Main themes in chapter two?"))
        self.assertEqual([(1, *SECTIONS[0])], book.search("Main idea of this chapter?", chapter=1))
        self.assertEqual([(2, *SECTIONS[1])], book.search("Summarize the book's shade experiment"))
        self.assertEqual([], book.search("What is the main idea about submarines?"))

    def test_explicit_chapter_overrides_playback(self):
        book = self.index()
        for label in ("chapter 2", "section two", "second chapter", "Ch. #2"):
            with self.subTest(label=label):
                hits = book.search(f"What about the barrel in {label}?", chapter=1)
                self.assertEqual([(2, *SECTIONS[1])], hits)
        self.assertEqual([], book.search("shade cloth in chapter 1"))
        self.assertEqual([], book.search("Summarize chapter 99"))

    def test_current_chapter_overrides_history_and_limits_topic(self):
        book = self.index()
        for label in ("this chapter", "the current section"):
            hits = book.search(f"Summarize {label}", previous="How many litres?", chapter=2)
            self.assertEqual([(2, *SECTIONS[1])], hits)
        self.assertEqual([], book.search("How many litres in the current section?", chapter=2))

    def test_chapter_heading_after_foreword(self):
        foreword = ("Foreword", "A note from the editor.")
        for title in ("Chapter 1. Catching the rain", "CHAPTER ONE"):
            with self.subTest(title=title):
                chapter = (title, SECTIONS[0][1])
                book = self.index([foreword, chapter])
                self.assertEqual([(2, *chapter)], book.search("Summarize chapter 1", chapter=1))
                self.assertEqual([(2, *chapter)], book.search("Tell me more", "first chapter"))
                for label in ("section 1", "first section", "current chapter"):
                    self.assertEqual([(1, *foreword)], book.search(label, chapter=1))

    def test_chapter_without_matching_heading_uses_section_number(self):
        book = self.index([("Opening", "A note."), ("Garden", "Rain fell.")])
        self.assertEqual([(2, "Garden", "Rain fell.")], book.search("chapter two"))

    def test_follow_up_reuses_topic_and_scope_only_when_needed(self):
        book = self.index()
        previous = "What about the barrel in chapter one?"
        self.assertEqual([(1, *SECTIONS[0])], book.search("Tell me more.", previous))
        self.assertEqual([(2, *SECTIONS[1])], book.search("Why shade cloth?", previous))
        self.assertEqual([], book.search("Tell me more."))

    def test_supporting_detail_across_passage_boundary(self):
        # The first cut falls just after "cobalt" and before the next sentence.
        detail = "The signal was cobalt. The code was vermilion"
        book = self.index([("Signals", "water " * 90 + detail + " in the " + "cloud " * 150)])
        self.assertIn(detail, book.search("cobalt vermilion")[0][2])

    def test_long_section_keeps_last_fact_and_limits_results(self):
        text = "Water filled the tank. " * 2500 + "x" * 3000 + " A robin arrived."
        book = self.index([("Garden", text)])
        self.assertIn("A robin arrived.", book.search("robin")[0][2])
        self.assertEqual(3, len(book.search("water")))

    def test_open_books_are_independent(self):
        garden = self.index()
        sky = self.index([("Night sky", "Orion rose at dusk.")])
        self.assertEqual([], sky.search("litres"))
        self.assertEqual([], garden.search("Orion"))
        self.assertEqual([(1, *SECTIONS[0])], garden.search("litres"))

    def test_punctuation_and_search_operators(self):
        book = self.index()
        self.assertEqual([(2, *SECTIONS[1])], book.search('("SHADE-cloth" OR *)?!'))
        self.assertEqual([], book.search('?! " ( ) : - *'))

    def test_spelled_out_chapter_numbers_above_twelve(self):
        index = Index([("Prologue", "Rain fell."), ("Chapter Thirty-Two: February 18, 1933", "The bank closed."),
                       ("Chapter Thirty-Three", "The vault opened.")])
        self.addCleanup(index.close)
        for question in ("Summarize chapter 32", "Summarize chapter thirty-two", "Summarize chapter thirty two"):
            self.assertEqual(["The bank closed."], [hit[2] for hit in index.search(question)])
