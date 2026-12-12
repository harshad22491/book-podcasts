from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

from conversation import Host, UNKNOWN, ask, read_turns
from retrieval import Index
from sample import SECTIONS


class Conversation(TestCase):
    def setUp(self):
        self.index = Index(SECTIONS)
        self.addCleanup(self.index.close)
        self.ai = Mock()

    def test_trailing_and_inline_citations(self):
        self.ai.ask.return_value = "The library bought shade cloth. [1]"
        row = ask(self.index, self.ai, "What did the library buy in chapter 2?")
        self.assertEqual("The library bought shade cloth.", row["answer"])
        self.ai.ask.return_value = "She planted beans. This is mentioned in extract [1]."
        row = ask(self.index, self.ai, "What did Mira plant in chapter two?")
        self.assertEqual("She planted beans.", row["answer"])

    def test_overview_shows_both_sample_passages(self):
        self.ai.ask.return_value = "Mira saves water in the library garden."
        row = ask(self.index, self.ai, "What is the main idea of this book?")
        self.assertIn("garden", row["answer"])
        self.assertIn("60 litres", row["quote"])
        self.assertIn("shade cloth", row["quote"])

    def test_grounded_answer(self):
        self.ai.ask.return_value = "[1] Mira had 20 litres left."
        row = ask(self.index, self.ai, "How much water was left in chapter one?")
        self.assertEqual(row["answer"], "Mira had 20 litres left.")
        self.assertIn(SECTIONS[0][0], row["source"])
        self.assertEqual(row["quote"], SECTIONS[0][1])

    def test_yes_no_restores_the_context_of_a_misleading_purchase_fragment(self):
        self.ai.ask.return_value = "[1] buying another barrel."
        row = ask(self.index, self.ai, "Did the library buy another barrel in chapter two?")
        self.assertEqual(row["answer"], "The library kept the barrel and bought shade cloth "
                         "instead of buying another barrel.")
        self.assertEqual(row["quote"], SECTIONS[1][1])

    def test_suggestion_is_labelled_even_for_a_yes_no_question(self):
        advice = "Try shade cloth over a small patch of soil first."
        self.ai.ask.return_value = "[1] " + advice
        row = ask(self.index, self.ai, "Would you suggest shade cloth for my garden?")
        self.assertEqual(row["answer"], "My interpretation: " + advice)
        self.assertIn(SECTIONS[1][0], row["source"])
        self.assertEqual(row["quote"], SECTIONS[1][1])

    def test_cancel_during_answer_discards_the_late_reply(self):
        with TemporaryDirectory() as folder, patch("conversation.Magnitude") as model:
            history = Path(folder) / "questions.jsonl"
            host = Host(self.index, history, self.fail)
            self.addCleanup(host.close)

            def finish_after_cancel(*args):
                host.cancel()
                return "[1] Mira had 20 litres left."

            model.return_value.ask.side_effect = finish_after_cancel
            with self.assertRaisesRegex(RuntimeError, "Conversation closed"):
                host.answer("How much water was left in chapter one?")
            model.return_value.interrupt.assert_called_once_with()
            self.assertEqual(host.history, [])
            self.assertFalse(history.exists())

    def test_short_context_even_for_a_long_book(self):
        index = Index([("Garden", "Mira watered the garden. " * 2000)])
        self.addCleanup(index.close)
        self.ai.ask.return_value = "NONE"
        ask(index, self.ai, "What did Mira water?")
        _, prompt, limit = self.ai.ask.call_args.args
        self.assertIn("Mira watered the garden.", prompt)
        self.assertLessEqual(prompt.count("\n["), 3)
        self.assertLess(len(prompt), 2300)
        self.assertLessEqual(limit, 150)

    def test_follow_up_uses_only_previous_question(self):
        previous = dict(question="What did the shade cloth do?", answer="Private answer")
        self.ai.ask.return_value = "[1] The covered soil stayed damp."
        row = ask(self.index, self.ai, "Tell me more.", previous)
        prompt = self.ai.ask.call_args.args[1]
        self.assertIn(previous["question"], prompt)
        self.assertNotIn(previous["answer"], prompt)
        self.assertEqual(row["quote"], SECTIONS[1][1])

    def test_host_keeps_topic_across_follow_ups_then_switches(self):
        with TemporaryDirectory() as folder, patch("conversation.Magnitude") as model:
            host = Host(self.index, Path(folder) / "questions.jsonl", self.fail)
            self.addCleanup(host.close)
            ai = model.return_value
            ai.ask.return_value = "[1] The soil under the cloth was still damp."
            shade = "What did the shade cloth do?"
            for question in (shade, "Tell me more", "Why did that matter?"):
                self.assertEqual(host.answer(question)["quote"], SECTIONS[1][1], question)
            self.assertIn(shade, ai.ask.call_args.args[1])

            ai.ask.return_value = "[1] The first storm filled the barrel with 60 litres."
            rain = "How much rain did the first storm bring?"
            for question in (rain, "Tell me more"):
                self.assertEqual(host.answer(question)["quote"], SECTIONS[0][1], question)
            self.assertIn(rain, ai.ask.call_args.args[1])
            self.assertNotIn(shade, ai.ask.call_args.args[1])

    def test_unknown_with_and_without_matches(self):
        self.assertEqual(ask(self.index, self.ai, "Who invented submarines?")["answer"], UNKNOWN)
        self.ai.ask.assert_not_called()
        self.ai.ask.return_value = "NONE"
        row = ask(self.index, self.ai, "How old was Mira?")
        self.ai.ask.assert_called_once()
        self.assertEqual((row["answer"], row["source"], row["quote"]), (UNKNOWN, "", ""))

    def test_bad_citation_wrong_number_and_offline_use_book_passage(self):
        for response in ("[2] It was empty.", "[1] There were 99 litres.", ""):
            with self.subTest(response=response):
                self.ai.ask.return_value = response
                row = ask(self.index, self.ai, "How many litres remained in chapter 1?")
                self.assertIn("leaving 20 litres", row["answer"])
                self.assertEqual(row["quote"], SECTIONS[0][1])
                self.assertIn(SECTIONS[0][0], row["source"])

    def test_history_is_private_to_each_book_even_on_save_error(self):
        with TemporaryDirectory() as folder, patch("conversation.Magnitude") as model:
            model.return_value.ask.return_value = "[1] Mira used 8 litres each day."
            history = Path(folder) / "garden" / "questions.jsonl"
            log = []
            host = Host(self.index, history, log.append)
            self.addCleanup(host.close)
            first = host.answer("How much water did Mira use in chapter one?")
            self.assertEqual(read_turns(history), [first])
            self.assertEqual(read_turns(Path(folder) / "other" / history.name), [])
            with patch("conversation.remember", side_effect=OSError(first["question"])):
                second = host.answer("How many litres each day?")
            self.assertEqual(host.history, [first, second])
            self.assertEqual(read_turns(history), [first])
            self.assertTrue(log)
            self.assertNotIn("Mira", " ".join(log))
