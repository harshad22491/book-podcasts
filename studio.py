import hashlib
import json
import re

from books import BookError, batches, split
from engine import MODEL, MODEL_NAME, Claude
from facts import Evidence
from speech import render

PART = 60_000  # Characters per request. Longer chapters are written in parts.

SUMMARY = ("Summarize this chapter for someone who has not read the book. Use your own words. Say who "
           "people are, what happened, and why it matters, in the order the chapter tells it. "
           "Write flowing paragraphs, about {words} words in total. Return only the summary.")
OVERVIEW = ("These are summaries of every chapter in one book, in order. Write an overview of the whole "
            "book for someone deciding what it is about and what to take from it. Use your own words, "
            "in flowing paragraphs, about {words} words in total. Return only the overview.")
SCRIPT = ("Write a podcast conversation between two hosts about {what}. Zira is curious. She asks short, "
          "specific questions and sometimes reacts or pushes back. David has read the book and explains "
          "it in his own words, warmly and clearly, for someone who has not read it. He says who people "
          "are the first time they come up, connects causes to consequences, and picks the moments worth "
          "telling. Cover the main events and ideas in order. Do not copy sentences from the text; quote "
          "only a short, memorable phrase. Write for the ear: no lists, headings, links or stage "
          "directions. {place} Write about {words} words. Start every turn on its own line with 'Zira:' "
          "or 'David:' and return nothing else.")
REVISE = (" A draft follows the text. These names or numbers in the draft were not found in the text: "
          "{odd}. Return the complete draft again in the same format. Correct or remove each one the text "
          "does not support, and keep one only if it is the same fact in different words. "
          "Change nothing else.")


class Paused(Exception):
    pass


def save(path, text):
    tmp = path.with_suffix(path.suffix + ".part")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def length(text, share, low, high):
    """A target word count that follows the size of the source, rounded for the prompt."""
    return max(low, min(high, round(len(text.split()) * share, -1)))


def parse(reply):
    """Turn 'Zira: ...' lines into turns. An unusable script gives an empty list."""
    turns = []
    for line in reply.splitlines():
        line = line.replace("*", "").strip()
        match = re.match(r"(Zira|David)\s*:\s*(.*)", line)
        if match:
            turns.append([match[1], match[2]])
        elif line and turns:
            turns[-1][1] = (turns[-1][1] + " " + line).strip()
    turns = [t for t in turns if t[1]]
    return turns if {who for who, _ in turns} == {"Zira", "David"} else []


def prose(reply):
    return len(reply.split()) >= 10 and not parse(reply)


def track_name(number, title):
    safe = " ".join(re.sub(r'[<>:"/\\|?*\x00-\x1f]', " ", title).split())[:60].strip(" .")
    return f"{number:03} {safe or 'Chapter'}"


class Project:
    def __init__(self, root, report, check, ai):
        self.root, self.report, self.check, self.ai = root, report, check, ai
        self.cache = root / "Progress"
        self.cache.mkdir(parents=True, exist_ok=True)
        self.unsure = {}

    def request(self, task, text, valid):
        """Ask once and keep the reply, so a paused or failed run resumes where it stopped."""
        self.check()
        file = self.cache / (digest(json.dumps([MODEL, task, text])) + ".txt")
        if file.exists():
            return file.read_text(encoding="utf-8")
        for _ in range(2):
            reply = self.ai.ask(task, text)
            if valid(reply):
                save(file, reply)
                return reply
            self.report("The reply was not usable. Asking again.")
        raise BookError("Claude's reply could not be used. Finished work is saved. Select Create to retry.")

    def write(self, label, task, text, evidence, valid):
        """Write, then check names and numbers against the book and correct the draft once."""
        draft = self.request(task, text, valid)
        odd = evidence.unsupported(draft)
        if odd:
            self.report("Checking names and numbers against the book")
            draft = self.request(task + REVISE.format(odd=", ".join(odd)),
                                 text + "\n\nDRAFT\n" + draft, valid)
            odd = evidence.unsupported(draft)
        if odd:
            self.unsure.setdefault(label, []).extend(x for x in odd if x not in self.unsure.get(label, []))
        return draft

    def summary(self, title, text, evidence):
        parts = list(batches(text, PART))
        notes = [self.write(title, SUMMARY.format(words=length(part, 0.1, 60, 250)),
                            f"{title}\n\n{part}", evidence, prose) for part in parts]
        if len(notes) == 1:
            return notes[0]
        joined = "\n\n".join(notes)
        return self.write(title, SUMMARY.format(words=350), f"{title}\n\n{joined}", evidence, prose)

    def script(self, label, what, text, evidence, share, high):
        parts = list(batches(text, PART))
        turns = []
        for i, part in enumerate(parts, 1):
            place = "Open by setting the scene and end with the main thing to remember."
            if len(parts) > 1:
                place = (f"This is part {i} of {len(parts)} of one continuous conversation, so "
                         + ("set the scene first. " if i == 1 else "carry on without a greeting. ")
                         + ("End with the main thing to remember." if i == len(parts) else "Do not wrap up."))
            task = SCRIPT.format(what=what, place=place, words=length(part, share, 120, high))
            turns += parse(self.write(label, task, part, evidence, parse))
        return turns

    def episode(self, name, turns):
        self.check()
        text = "\n\n".join(who + ": " + words for who, words in turns)
        script = self.root / (name + ".txt")
        audio = self.root / (name + ".mp3")
        marker = self.cache / (name + ".sha256")
        save(script, text)
        if (audio.is_file() and audio.stat().st_size > 2048 and marker.exists()
                and marker.read_text() == digest(text)):
            self.report("Reusing completed audio")
            return
        self.report("Recording David and Zira")
        render(turns, audio)
        save(marker, digest(text))


def book_folder(path, library):
    with path.open("rb") as stream:
        ident = hashlib.file_digest(stream, "sha256").hexdigest()[:12]
    safe = re.sub(r'[^\w .-]', "_", path.stem)[:52].strip(" .") or "Book"
    return library / (safe + " - " + ident)


def build(path, library, mode="both", report=print, check=lambda: None, provider=Claude):
    report("Reading book")
    if mode not in ("book", "chapters", "both", "text"):
        raise BookError("Choose what to create.")
    sections, skipped = split(path)
    check()
    root = book_folder(path, library)
    report(f"Found {len(sections)} chapter(s). Left out {len(skipped)} page group(s) such as the index.")
    with provider(report, check) as ai:
        job = Project(root, report, check, ai)
        notes, proofs = [], []
        for i, (title, text) in enumerate(sections, 1):
            report(f"Summarizing chapter {i} of {len(sections)}")
            proofs.append(Evidence(f"{path.stem} {title} {text}"))
            notes.append((title, job.summary(title, text, proofs[-1])))
        report("Writing the book overview")
        whole = Evidence(path.stem + " " + " ".join(f"{t} {x}" for t, x in sections))
        digest_text = "\n\n".join(f"{i}. {title}\n{note}" for i, (title, note) in enumerate(notes, 1))
        overview = job.write("Overview", OVERVIEW.format(words=length(digest_text, 0.1, 60, 400)),
                             digest_text, whole, prose)

        def report_file():
            text = (f"{path.stem}\nWritten by {MODEL_NAME} from the book's text. "
                    f"Check important facts against the book.\n\nOverview\n{overview}\n\nChapters\n\n{digest_text}\n")
            if job.unsure:
                text += ("\nNames and numbers to check\nThese were not found in the matching part of the book.\n"
                         + "".join(f"- {label}: {', '.join(odd)}\n" for label, odd in job.unsure.items()))
            if skipped:
                text += "\nLeft out\n" + ", ".join(skipped) + "\n"
            save(root/"Summary.txt", text)

        report_file()
        if mode in ("book", "both"):
            report("Writing the whole book episode")
            job.episode("Whole book", job.script(
                "Whole book", "a whole book, from the chapter summaries below", digest_text, whole, 0.5, 4500))
        if mode in ("chapters", "both"):
            for i, (title, text) in enumerate(sections, 1):
                report(f"Writing episode {i} of {len(sections)}")
                turns = job.script(title, "one chapter of a book", f"{title}\n\n{text}", proofs[i-1], 0.4, 1600)
                job.episode(track_name(i, title), turns)
        report_file()
        report("Finished")
    return root
