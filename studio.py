import hashlib
import json
from pathlib import Path
import re

from books import BookError, batches, chapters, extract
from engine import Magnitude
from speech import render


class Paused(Exception):
    pass


def save(path, text):
    tmp = path.with_suffix(path.suffix + ".part")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sentences(text):
    return [s.strip() for s in re.split(r'(?<=[.!?])\s+', " ".join(text.split())) if s.strip()]


def question(reply, evidence):
    line = reply.strip().strip('"').removeprefix("Zira:").strip()
    if not (line.endswith("?") and line.count("?") == 1 and 10 < len(line) < 155):
        return ""
    if re.search(r"\b(you|your|we|I|us|my)\b", line, re.I):
        return ""
    source = set(re.findall(r"\w+", evidence.lower()))
    if not any(len(x) > 3 and x in source for x in re.findall(r"\w+", line.lower())):
        return ""
    if any(x not in source for x in re.findall(r"\d+", line)):
        return ""
    return line


class Project:
    def __init__(self, root, report, check, ai):
        self.root, self.report, self.check, self.ai = root, report, check, ai
        self.cache = root / "Progress"
        self.cache.mkdir(parents=True, exist_ok=True)
        self.basic = False

    def request(self, task, text, limit=320):
        self.check()
        key = digest(json.dumps([task, text, limit]))
        file = self.cache / (key + ".txt")
        if file.exists():
            return file.read_text(encoding="utf-8")
        reply = self.ai.ask(task, text, limit)
        if reply:
            save(file, reply)
            return reply
        self.basic = True
        self.report("Using a basic version for this section. Retry later to upgrade it.")
        return ""

    def select(self, text, n):
        lines = sentences(text)
        if len(lines) <= n:
            return " ".join(lines)
        numbered = "\n".join(f"{i}. {line}" for i, line in enumerate(lines, 1))
        answer = self.request(f"Select the {n} most informative sentences for a summary. "
                              "Cover the subject, important evidence, and outcome. Return ONLY "
                              "the sentence numbers separated by commas, e.g. 1, 3, 6, 8.",
                              numbered, 100)
        ids = list(dict.fromkeys(int(x)-1 for x in re.findall(r"\b\d{1,5}\b", answer)
                                 if 1 <= int(x) <= len(lines)))
        if len(ids) < min(n, 2):
            self.basic = True
            ids = [round(i*(len(lines)-1)/(n-1)) for i in range(n)]
        # Keep setup for passages where later sentences use pronouns.
        selected = ids[:n]
        if 0 not in selected:
            selected = [0] + selected[:n-1]
        return " ".join(lines[i] for i in sorted(selected))

    def summary(self, text):
        # Open Podcast's condenseContent, adapted for bounded local selection.
        # A selected sentence is always copied from the source.
        while len(text) > 4000:
            pieces = list(batches(text, 4000))
            notes = []
            for i, part in enumerate(pieces, 1):
                self.report(f"Condensing section {i} of {len(pieces)}")
                result = self.select(part, 4)
                notes.append(result if len(result) < 1250 else extract(part, 900))
            reduced = "\n\n".join(notes)
            if len(reduced) >= len(text):
                self.basic = True
                return extract(text)
            text = reduced
        return self.select(text, 5)

    def segment(self, title, summary, short):
        lines = sentences(summary)
        size = len(lines) if short else max(1, (len(lines)+1)//2)
        turns = []
        for i in range(0, len(lines), size):
            self.check()
            answer = " ".join(lines[i:i+size])
            reply = self.request("Write one specific interview question answered directly by "
                                 "the passage. Ask about the main event, observation or idea. "
                                 "Use third person. Do not address the listener. No assumptions. "
                                 "Return only the question, under 16 words.", answer, 80)
            prompt = question(reply, answer)
            if not prompt:
                prompt = "What happens next?" if i else "What stands out in " + title + "?"
            turns.extend([["Zira", prompt], ["David", answer]])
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


def build(path, library, mode="both", report=print, check=lambda: None, provider=Magnitude):
    report("Reading book")
    if mode not in ("book", "chapters", "both", "text"):
        raise BookError("Choose what to create.")
    sections = chapters(path)
    check()
    root = book_folder(path, library)
    report(f"Found {len(sections)} section(s)")
    with provider(report, check) as ai:
        job = Project(root, report, check, ai)
        notes = []
        for i, (title, text) in enumerate(sections, 1):
            report(f"Summarizing chapter {i} of {len(sections)}")
            content = " ".join(text.split()).removeprefix(" ".join(title.split())).strip()
            notes.append((title, job.summary(content or text)))
        body = "\n\n".join(f"{i}. {title}\n{note}" for i, (title, note) in enumerate(notes, 1))
        report("Writing the book overview")
        overview = job.summary("\n\n".join(note for _, note in notes)) if len(notes) > 1 else job.select(notes[0][1], 2)
        status = "Includes basic extracts. Retry with Magnitude." if job.basic else "Key passages selected with Qwen 3.5 2B via Magnitude."
        save(root/"Summary.txt", f"{path.stem}\n{status}\n\nOverview\n{overview}\n\nChapters\n\n{body}\n")
        if mode in ("book", "both"):
            turns = []
            for i, (title, note) in enumerate(notes, 1):
                report(f"Writing the full episode, section {i} of {len(notes)}")
                turns += job.segment(title, note, len(notes) > 1)
            job.episode("Whole book", turns)
        if mode in ("chapters", "both"):
            for i, (title, note) in enumerate(notes, 1):
                report(f"Writing episode {i} of {len(notes)}")
                job.episode(f"Chapter {i:03}", job.segment(title, note, False))
        report("Finished with basic sections. Run again to retry them." if job.basic else "Finished")
    return root
