import re
from pathlib import Path
import pymupdf


class BookError(Exception):
    pass


def chapters(path):
    """Group by outline, EPUB spine, or headings. Never modify the input."""
    if Path(path).suffix.lower() not in {".pdf", ".epub"}:
        raise BookError("Choose an EPUB or PDF book.")
    try:
        with pymupdf.open(str(path)) as doc:
            if doc.needs_pass:
                raise BookError("This book is locked. Choose an unlocked copy.")
            toc = [(n, t.strip(), p-1) for n, t, p, *_ in doc.get_toc() if 0 < p <= len(doc)]
            starts = {}
            for level in sorted(set(row[0] for row in toc)):
                starts = {p: t for n, t, p in toc if n == level}
                if len(starts) >= 2:
                    break
            if len(starts) < 2:
                starts = {}
            sections, pages, title = [], [], ""
            for i, page in enumerate(doc):
                text = page.get_text("text", sort=True).strip()
                if not text:
                    continue
                head = text.splitlines()[0].strip()[:100]
                label = starts.get(i)
                if not starts:
                    if (doc.is_reflowable and page.number is not None and
                            doc.location_from_page_number(i)[1] == 0):
                        label = head
                    elif re.match(r"^(chapter|part|book)\s+(\d+|[ivxlcdm]+|[a-z]+)\b", head, re.I):
                        label = head
                if label or not pages:
                    if pages:
                        sections.append((title, "\n\n".join(pages)))
                    title = label or ("Opening" if starts else "Book text")
                    pages = []
                pages.append(text)
            if pages:
                sections.append((title, "\n\n".join(pages)))
    except (pymupdf.FileDataError, RuntimeError, ValueError, OSError, IndexError) as exc:
        raise BookError("Could not read this file. Try a valid, unlocked PDF or EPUB.") from exc
    if not sections or sum(len(re.findall(r"\w+", s)) for _, s in sections) < 8:
        raise BookError("No readable text. Scanned pages need text recognition first.")
    return sections


# Port of Open Podcast's chunkText and Open Notebook's separator preferences.
# Keep every part, including long paragraphs, within a small model budget.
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


def extract(text, limit=650):
    sentences = re.split(r"(?<=[.!?])\s+", " ".join(text.split()))
    selected = [s for s in sentences if len(s) > 25] or sentences
    picks = sorted({0, len(selected)//2, len(selected)-1})
    out = " ".join(selected[i] for i in picks)
    if len(out) <= limit:
        return out
    return out[:limit].rsplit(" ", 1)[0] + "…"
