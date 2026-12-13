"""Grounded, short-window book questions. The transcript stays beside the book's outputs."""
import json
import re
from threading import Event

from engine import MODEL, Claude
from retrieval import depends_on_topic, overview_question

MAX_QUESTION = 360
UNKNOWN = "I couldn't find that in the book. Try naming a topic or a chapter."
TASK = (
    "Answer the latest question as David, a friendly book host. Use only the numbered "
    "extracts below. When a question asks about an example, comparison or application "
    "outside the book, distinguish your suggestion from the book. "
    "If the extracts do not establish the answer, output only NONE. Otherwise write "
    "the single most relevant extract number in brackets, then a direct answer using the wording of the selected extract in "
    "one or two short sentences. Preserve exact numbers and the meaning of the text. "
    "Do not use outside knowledge or invent missing facts."
)


def read_turns(file, limit=50):
    if not file.is_file():
        return []
    turns = []
    with file.open(encoding="utf-8", errors="replace") as stream:
        for line in stream:
            try:
                row = json.loads(line)
                if all(isinstance(row.get(k), str) for k in ("question", "answer", "source", "quote")):
                    turns.append(row)
            except (ValueError, AttributeError):
                continue
    return turns[-limit:]


def remember(file, row):
    file.parent.mkdir(parents=True, exist_ok=True)
    with file.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(row, ensure_ascii=False) + "\n")


def reply(question, answer, source="", quote=""):
    return dict(question=question, answer=answer, source=source, quote=quote)


def citation(hit):
    number, title, _ = hit
    return f"Section {number} · {title[:95]}"


def ask(index, ai, question, previous=None, chapter=None):
    q = question.strip()
    if not 1 <= len(q) <= MAX_QUESTION:
        raise ValueError("Ask one question of up to 360 characters.")
    last = previous or {}
    earlier = last.get("question", "")[:160]
    hits = index.search(q, previous=earlier, chapter=chapter)[:3]
    if not hits and earlier and not re.search(r"\b(chapter|section)\b", q, re.I) and re.search(r"\b(that|this|it|he|she|they|those|same)\b", q, re.I):
        hits = index.search(earlier, chapter=chapter)[:3]
    if not hits:
        return reply(q, UNKNOWN)
    notes = "\n".join(f"[{n}] {title[:55]} — {body[:660]}"
                      for n, (_, title, body) in enumerate(hits, 1))
    context = f"Previous question: {earlier}\n" if earlier else ""
    prompt = context + "Extracts:\n" + notes + "\nLatest question: " + q
    opinion = bool(re.search(r"\b(apply|application|critique|disagree|counterargument|suggest|advice|my own)\b", q, re.I))
    binary = re.match(r"^(?:is|are|do|does|did|was|were|has|have|had|can|could|will|would)\b", q, re.I)
    overview = overview_question(q)
    task = TASK
    if overview:
        task = ("Briefly summarize the actions or ideas in these excerpts in their original order. "
                "Use only two short sentences. Keep distinct events separate. Make no causal claims, "
                "comparisons, or assumptions that are not explicitly stated in the text. "
                "A stated theme is not required. Do not assume the samples cover the entire book.")
    if binary:
        task = ("Find one sentence that directly confirms or contradicts the question. "
                "Return only the extract number in brackets then copy that sentence exactly, "
                "including any negative words. If the answer is not given, output NONE.")
    if opinion:
        task = ("Give a brief practical suggestion or critique in response to the question. "
                "Relate it explicitly to an idea in the extracts. Begin with its extract "
                "number in square brackets. Keep it under 40 words. Do not claim your opinion is in the book. "
                "If there is no relevant idea, output NONE.")
    answer = ai.ask(task, prompt, "low").strip()
    if answer.upper().startswith("NONE"):
        if not overview:
            return reply(q, UNKNOWN)
        answer = ""
    # The model sometimes cites at the end of its answer or within a sentence.
    refs = {int(x) for x in re.findall(r"\[(\d{1,5})\]", answer)}
    words = re.sub(r"\s*(?:This is mentioned in extract )?\[\d+\]\.?", "", answer)
    words = " ".join(words.split())
    if overview and words:
        evidence = " ".join(hit[2] for hit in hits)
        if (set(re.findall(r"\d+", words)) <= set(re.findall(r"\d+", evidence))
                and set(re.findall(r"[a-z]{4,}", words.lower())) & set(evidence.lower().split())):
            return reply(q, "Here’s what the selected passages cover. " + words,
                         "  •  ".join(dict.fromkeys(citation(h) for h in hits)),
                         "\n\n".join(h[2] for h in hits))
    if not refs and len(hits) == 1:
        refs = {1}
    if not overview and len(words) >= 2 and len(refs) == 1 and 1 <= min(refs) <= len(hits):
        hit = hits[min(refs)-1]
        if binary and not opinion:
            quote = words.strip('“”"')
            if len(quote) >= 12 and quote in hit[2]:
                # Give the entire sentence even if the model only copied a clause.
                line = next((x for x in re.split(r"(?<=[.!?])\s+", hit[2]) if quote in x), None)
                if line:
                    return reply(q, line, citation(hit), hit[2])
            return reply(q, "Here's what the text says. " + hit[2], citation(hit), hit[2])
        # A numeric claim without a matching number is unsafe to read aloud.
        facts = set(re.findall(r"\d+(?:\.\d+)?", hit[2]))
        # Avoid unsupported quantities written out in words as well.
        extra = set(re.findall(r"\b(?:one|two|three|four|five|six|seven|eight|nine|ten|hundred|thousand)\b", re.sub(r"\b(?:chapter|section) \w+", "", words.lower())))
        overlap = set(re.findall(r"[a-z]{4,}", words.lower())) & set(re.findall(r"[a-z]{4,}", hit[2].lower()))
        if (overlap and all(re.search(rf"\b{x}\b", hit[2].lower()) for x in extra)
                and all(x in facts for x in re.findall(r"\d+(?:\.\d+)?", words))):
            return reply(q, ("My interpretation: " if opinion else "") + words, citation(hit), hit[2])
    hit = hits[0]
    excerpt = hit[2]
    return reply(q, "Here's the closest passage I found. " + excerpt, citation(hit), hit[2])


class Host:
    """One Claude connection per listening session, opened only on first use."""
    def __init__(self, index, file, report, model=MODEL):
        self.index, self.file, self.report, self.model = index, file, report, model
        self.history = read_turns(file)
        self.ai = None
        self.cancelled = Event()

    def cancel(self):
        self.cancelled.set()
        if self.ai:
            self.ai.interrupt()

    def check(self):
        if self.cancelled.is_set():
            raise RuntimeError("Conversation closed.")

    def answer(self, question, chapter=None):
        self.check()
        if self.ai is None:
            ai = Claude(self.report, self.check, self.model)
            ai.__enter__()
            self.ai = ai
        prior = next((r for r in reversed(self.history) if r["source"]
                      and not depends_on_topic(r["question"])), None)
        row = ask(self.index, self.ai, question, prior, chapter)
        self.check()
        self.history.append(row)
        try:
            remember(self.file, row)
        except OSError:
            self.report("Answer available but history could not be saved.")
        return row

    def close(self):
        if self.ai:
            self.ai.close()
        self.index.close()
