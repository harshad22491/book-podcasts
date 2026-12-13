"""Find names and numbers in generated text that the book never mentions.

This catches invented details. It cannot catch two real people swapped around.
"""
import re

ONES = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
        "fifteen sixteen seventeen eighteen nineteen").split()
TENS = "twenty thirty forty fifty sixty seventy eighty ninety".split()
VALUES = {w: i for i, w in enumerate(ONES)} | {w: 10*i for i, w in enumerate(TENS, 2)}
SCALES = {"hundred": 100, "thousand": 10**3, "million": 10**6, "billion": 10**9, "trillion": 10**12}
_WORD = "(?:" + "|".join([*VALUES, *SCALES]) + ")"
_RUN = re.compile(rf"\b{_WORD}(?:(?:[\s-]+|\s+and\s+){_WORD})*\b", re.I)
_HALF = re.compile(rf"\b({_WORD}(?:[\s-]+{_WORD})*|\d+) and a half(?=[\s-]+(?:" + "|".join(SCALES) + "))", re.I)
_SCALED = re.compile(r"(\d+(?:\.\d+)?)[\s-]+(" + "|".join(SCALES) + r")\b", re.I)
_NAME = re.compile(r"[A-Z][^\W\d_]+")
_START = re.compile(r"(?:^|[.!?:…]|[.!?…][\"”’')])\s*[\"“‘'(]*$")
SPEAKERS = {"zira", "david"}


def _value(match):
    """'sixty-two' is 62. 'nineteen twenty-nine' is 1929. 'two, three' stays separate."""
    found, total, current = [], 0, None
    for word in re.findall(r"[a-z]+", match[0].lower()):
        if word == "and":
            continue
        if word in SCALES:
            if word == "hundred":
                current = (current or 1) * 100
            else:
                total, current = total + (current or 1) * SCALES[word], None
            continue
        n = VALUES[word]
        if current is None:
            current = n
        elif current % 100 == 0 and current or 20 <= current % 100 and current % 10 == 0 and n < 10:
            current += n
        else:
            found.append(total + current)
            total, current = 0, n
    found.append(total + (current or 0))
    if len(found) == 2 and all(10 <= n < 100 for n in found):
        return f"{found[0]}{found[1]}"
    return " ".join(map(str, found))


def digits(text):
    return _RUN.sub(_value, text)


def numbers(text):
    text = re.sub(r"(?<=\d),(?=\d{3})", "", text)
    text = _HALF.sub(lambda m: digits(m[1]) + ".5", text)
    text = _SCALED.sub(lambda m: f"{float(m[1]) * SCALES[m[2].lower()]:.0f}", text)
    return {float(n) for n in re.findall(r"\d+(?:\.\d+)?", digits(text))}


def _words(text):
    return re.findall(r"[^\W\d_]+", text.lower())


class Evidence:
    """The parts of a book that a piece of writing is checked against."""
    def __init__(self, text):
        self.words = set(_words(text))
        self.stems = {w[:5] for w in self.words if len(w) >= 5}
        exact = numbers(text)
        self.numbers = exact | {float(int(n)) for n in exact} | {float(round(n)) for n in exact}

    def has_number(self, n):
        # "More than 277 thousand" is a fair way to say 277,500 aloud. Years must match exactly.
        return n in self.numbers or n >= 10_000 and any(abs(e - n) <= e * 0.01 for e in self.numbers)

    def unsupported(self, text):
        """Names and larger numbers missing from the evidence, in reading order."""
        odd = []
        for match in _NAME.finditer(text):
            word = match[0].lower()
            if _START.search(text[max(0, match.start()-6):match.start()]) or word in SPEAKERS:
                continue
            if word not in self.words and word[:5] not in self.stems:
                odd.append(match[0])
        # Small numbers are often the writer counting things the book lists.
        odd += [f"{n:g}" if n < 1e6 else f"{n:.0f}"
                for n in sorted(numbers(text)) if n > 12 and not self.has_number(n)]
        return list(dict.fromkeys(odd))
