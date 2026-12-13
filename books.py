import re
from pathlib import Path
import pymupdf


class BookError(Exception):
    pass


# Pages around the book itself. They are left out of episodes and answers.
EXTRAS = re.compile(
    r"^(?:(?:front |back )?cover|(?:half[- ]?)?title page|half[- ]?title|"
    r"copyright(?: (?:page|notice|information))?|(?:table of )?contents|"
    r"dedication|epigraph|(?:the )?cast of characters\b.*|(?:list of )?(?:illustrations|figures|"
    r"tables|maps|abbreviations)|photo(?:graph)?s|images|"
    r"(?:photo(?:graph)?s?|picture|image|illustration|text|art) (?:credits?|insert|section|permissions)|"
    r"credits|permissions|acknowledge?ments?|"
    r"(?:end|foot)?notes(?: (?:and|on|&) (?:the )?sources)?|(?:notes on |a note on )?(?:the )?sources|"
    r"(?:selected |select )?bibliography|(?:selected )?references|works cited|further reading|index|"
    r"about the (?:authors?|publisher|type)|also by\b.*|(?:other )?books by\b.*|praise for\b.*|"
    r"newsletter(?: sign-?up)?|discover more|landmarks)$", re.I)
PARTS = re.compile(r"^(?:part|book|volume|section|act)\b", re.I)
CHAPTER = re.compile(r"^(?:chapter\b|\d+\b(?!\.\d))", re.I)


def outline(rows, whole=True):
    """Pick the entries that are chapters, opening up parts (or a lone book title) that hold them."""
    chosen, i = [], 0
    while i < len(rows):
        level, title, page = rows[i]
        end = i + 1
        while end < len(rows) and rows[end][0] > level:
            end += 1
        inside = rows[i+1:end]
        top = min((r[0] for r in inside), default=0)
        children = [r for r in inside if r[0] == top]
        numbered = sum(bool(CHAPTER.match(r[1])) for r in children)
        if children and not CHAPTER.match(title) and (
                PARTS.match(title) or numbered * 2 >= len(children) or whole and end - i == len(rows)):
            opened = outline(inside, False)
            # Text between a part heading and its first chapter belongs to that chapter.
            chosen.append((opened[0][0], page))
            chosen += opened[1:]
        else:
            chosen.append((title, page))
        i = end
    return chosen


def split(path):
    """Return (chapters, titles left out). Never modify the input."""
    if Path(path).suffix.lower() not in {".pdf", ".epub"}:
        raise BookError("Choose an EPUB or PDF book.")
    try:
        with pymupdf.open(str(path)) as doc:
            if doc.needs_pass:
                raise BookError("This book is locked. Choose an unlocked copy.")
            toc = [(n, " ".join(t.split()), p-1) for n, t, p, *_ in doc.get_toc() if 0 < p <= len(doc)]
            starts = {p: t for t, p in outline(toc)}
            if len(starts) < 2:
                starts = {}
            sections, pages, title = [], [], ""
            for i, page in enumerate(doc):
                # Some EPUB converters leave page markers such as _153463419_ in the text.
                text = re.sub(r"\b_\d{5,}_\b", "", page.get_text("text", sort=True)).strip()
                label = starts.get(i)
                if not text and not label:
                    continue
                head = text.splitlines()[0].strip()[:100] if text else ""
                if not starts:
                    if (doc.is_reflowable and page.number is not None and
                            doc.location_from_page_number(i)[1] == 0):
                        label = head
                    elif re.match(r"^(chapter|part|book)\s+(\d+|[ivxlcdm]+|[a-z]+)\b", head, re.I):
                        label = head
                if label or not title:
                    if pages:
                        sections.append((title, "\n\n".join(pages)))
                    title = label or ("Opening" if starts else "Book text")
                    pages = []
                if text:
                    pages.append(text)
            if pages:
                sections.append((title, "\n\n".join(pages)))
    except (pymupdf.FileDataError, RuntimeError, ValueError, OSError, IndexError) as exc:
        raise BookError("Could not read this file. Try a valid, unlocked PDF or EPUB.") from exc
    if not sections or sum(len(re.findall(r"\w+", s)) for _, s in sections) < 8:
        raise BookError("No readable text. Scanned pages need text recognition first.")

    def extra(title, text):
        return bool(EXTRAS.match(title.strip(" .:")) or title == "Opening" and
                    re.search(r"copyright|all rights reserved", text, re.I))
    kept = [s for s in sections if not extra(*s)]
    if not kept:
        return sections, []
    return kept, [title for title, text in sections if extra(title, text)]


def chapters(path):
    return split(path)[0]


# Port of Open Podcast's chunkText and Open Notebook's separator preferences.
# Keep every part, including long paragraphs, within one request.
def batches(text, size=4800):
    current = ""
    for paragraph in re.split(r"\n\n+", text.strip()):
        if current and len(current) + len(paragraph) + 2 > size:
            yield current
            current = ""
        while len(paragraph) > size:
            cut = size
            for separator in ("\n", ". ", ", ", " "):
                idx = paragraph.rfind(separator, size//2, size)
                if idx >= 0:
                    cut = idx + len(separator)
                    break
            yield paragraph[:cut].strip()
            paragraph = paragraph[cut:].lstrip()
        current = (current + "\n\n" + paragraph).strip()
    if current:
        yield current
