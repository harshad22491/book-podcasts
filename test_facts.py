from unittest import TestCase

from facts import Evidence, digits, numbers

BOOK = ("Lamont, fifty-eight, was second in command at J.P. Morgan. Stocks rose 62 percent and the Dow "
        "closed at 319.69. Partners earned at least $1,000,000. Americans sailed on the Aquitania in 1929.")


class Facts(TestCase):
    def test_number_words(self):
        for words, value in (("fifty-eight", "58"), ("one hundred and ten", "110"),
                             ("nineteen twenty-nine", "1929"), ("two, three", "2, 3"),
                             ("two million", "2000000"), ("three hundred thousand", "300000"),
                             ("chapter thirty-two", "chapter 32")):
            self.assertEqual(value, digits(words))
        self.assertEqual({1_500_000.0}, numbers("1.5 million"))
        self.assertEqual({18_500.0}, numbers("eighteen and a half thousand"))

    def test_same_facts_in_other_words_pass(self):
        text = ("David: He's 58. In America, Lamont earned a million dollars or more in nineteen twenty-nine. "
                "The Dow was near 320, up sixty-two percent. Two people sailed.")
        self.assertEqual([], Evidence(BOOK).unsupported(text))

    def test_rounding_large_amounts_is_fair_but_years_are_exact(self):
        book = Evidence("In 1929 the profit was $277,500.")
        self.assertEqual([], book.unsupported("It made more than two hundred and seventy-seven thousand."))
        self.assertEqual(["300000"], book.unsupported("It made three hundred thousand."))
        self.assertEqual(["1931"], book.unsupported("It happened in 1931."))

    def test_invented_names_and_numbers_are_found(self):
        text = "Zira: Who is he? David: He met Winston Churchill in 1931 and paid $75,000 to Lamont."
        self.assertEqual(["Winston", "Churchill", "1931", "75000"], Evidence(BOOK).unsupported(text))
