"""Search one open book. The index and its source text stay in memory."""
import re
import sqlite3


_STOP = set("""
a about according after again all an and any are as at author be been before being
book but by can chapter could current d did do does doing done else explain for from give
had happen happened happens has have he her here him his how i if in into is it
its just ll many me mean mention mentions more most much my of on or our please
re s said say says section she should so summarize summary
some t tell than that the their them then there these they this those to us was
we were what when where which who whom whose why will with would you your
""".split())
_FOLLOW = re.compile(r"\b(why|how|that|this|it|they|he|she|more|again|then|example)\b")
_CONTEXT = {"important", "matter", "example", "significant", "reason", "details"}
_OVERVIEW = re.compile(
    r"\b(?:summari[sz]e|summary|overview|synopsis|themes?|takeaways?|book (?:(?:all|mainly) )?about|"
    r"(?:key|main|central|overall|major) (?:points?|ideas?|messages?|arguments?|lessons?))\b")
_OVERVIEW_MODIFIERS = set("""
brief briefly short quick whole entire main major key central overall recurring
explore explores explored discuss discusses discussed
""".split())
_NUMBERS = "zero one two three four five six seven eight nine ten eleven twelve".split()
_ORDINALS = "first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth".split()
_ORDINAL = re.compile(r"\b(" + "|".join(_ORDINALS) + r")\s+(chapter|section)\b")
_CHAPTER = re.compile(r"\b(chapter|section|ch\.?)\s*(?:#|number)?\s*(\d+|" +
                      "|".join(_NUMBERS) + r")\b")


def _number(value):
    return _NUMBERS.index(value) if value in _NUMBERS else int(value[:10])


def _terms(question, chapter_sections):
    question = _ORDINAL.sub(lambda m: f"{m[2]} {_ORDINALS.index(m[1])+1}", question)
    match = _CHAPTER.search(question)
    section = None
    if match:
        section = _number(match[2])
        if match[1] != "section":
            section = chapter_sections.get(section, section)
        question = _CHAPTER.sub(" ", question)
    question, overview = _OVERVIEW.subn(" ", question)
    words = re.findall(r"[^\W_]+", question)
    ignored = _STOP | _OVERVIEW_MODIFIERS if overview else _STOP
    terms = dict.fromkeys(w for w in words if w not in ignored and (len(w) > 1 or w.isdecimal()))
    return section, list(terms)[:24], bool(overview)


def overview_question(question):
    _, terms, overview = _terms(question.lower(), {})
    return overview and not terms


def depends_on_topic(question):
    question = question.lower()
    section, terms, overview = _terms(question, {})
    return (section is None and not overview and bool(_FOLLOW.search(question))
            and _CONTEXT.issuperset(terms))


def _passages(text):
    # Overlap so a question and its supporting detail can straddle a cut.
    text = " ".join(text.split())
    start = 0
    while len(text) - start > 660:
        end = text.rfind(". ", start + 480, start + 661) + 1
        if not end:
            end = text.rfind(" ", start + 480, start + 661)
            if end < 0:
                end = start + 660
        yield text[start:end]
        start = text.rfind(" ", end - 240, end - 160) + 1 or end - 160
    if start < len(text):
        yield text[start:]


class Index:
    def __init__(self, sections):
        # A worker can query the finished index even if another thread opened the book.
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.execute("""CREATE VIRTUAL TABLE passages USING fts5(
            section UNINDEXED, title, body, tokenize='porter unicode61')""")
        self.chapter_sections = {}
        with self.db:
            for i, (title, text) in enumerate(sections, 1):
                heading = _CHAPTER.match(title.lstrip().lower())
                if heading and heading[1] != "section":
                    self.chapter_sections.setdefault(_number(heading[2]), i)
                self.db.executemany("INSERT INTO passages VALUES (?, ?, ?)",
                                    ((i, title, part) for part in _passages(text)))

    def search(self, query, previous="", chapter=None):
        """Return up to three (section number, title, passage) matches, best first."""
        query = query.lower()
        section, terms, overview = _terms(query, self.chapter_sections)
        if section is None and re.search(r"\b(?:this|current) (chapter|section)\b", query):
            section = chapter
            if section is None:
                return []
        if (section is None and not overview and previous and _FOLLOW.search(query)
                and _CONTEXT.issuperset(terms)):
            section, terms, overview = _terms(previous.lower(), self.chapter_sections)
        select = "SELECT section, title, body FROM passages "
        if not terms:
            if section is None and overview:
                # Row IDs are consecutive in book order. Seek directly even for a single long chapter.
                last = self.db.execute("SELECT max(rowid) FROM passages").fetchone()[0]
                if last:
                    return self.db.execute(select + "WHERE rowid IN (1, ?, ?) ORDER BY rowid",
                                           (1 + last // 2, last)).fetchall()
            if section is None:
                return []
            return self.db.execute(select + "WHERE section = ? ORDER BY rowid LIMIT 3",
                                   (section,)).fetchall()

        # Quoted tokens keep punctuation and FTS operators out of the query syntax.
        expression = " OR ".join(f'"{term}"' for term in terms)
        return self.db.execute(select + """
            WHERE passages MATCH ? AND (? IS NULL OR section = ?)
            ORDER BY bm25(passages) * CASE WHEN section = ? THEN 1.1 ELSE 1 END
                * CASE WHEN instr(lower(body), ?) THEN 1.25 ELSE 1 END, rowid
            LIMIT 3""", (expression, section, section, chapter, " ".join(terms))).fetchall()

    def close(self):
        self.db.close()
