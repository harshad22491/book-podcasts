"""Listening and conversation share the same selected book, never the audio filename alone."""
from concurrent.futures import ThreadPoolExecutor
import queue
import re
import tkinter as tk
from tkinter import ttk
from tkinter.scrolledtext import ScrolledText

from books import BookError, chapters
from conversation import Host, MAX_QUESTION
from playback import Player
from retrieval import Index
from engine import MODEL
from studio import book_folder, saved_pages
import voice

PAPER, INK, GREEN, SOFT = "#f7f6ef", "#152e28", "#155547", "#e3ebe4"


def clock(ms):
    minutes, seconds = divmod(int(ms)//1000, 60)
    return f"{minutes}:{seconds:02d}"


class ListeningRoom:
    def __init__(self, parent, source, library, log, selected=None, model=MODEL):
        self.model = model
        self.log = log
        self.win = win = tk.Toplevel(parent)
        win.title("Listen and ask David")
        win.configure(bg=PAPER, padx=22, pady=16)
        win.minsize(660, 535)
        win.protocol("WM_DELETE_WINDOW", self.close)
        win.transient(parent)
        win.grab_set()
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.player = Player()
        self.host = None
        self.files = []
        self.closing = self.dragging = False
        self.messages = queue.SimpleQueue()
        self.selected = selected
        self.sound = tk.BooleanVar(win, value=True)
        self.review = tk.BooleanVar(win, value=False)
        self.status = tk.StringVar(win)
        self.time = tk.StringVar(win, "0:00 / 0:00")
        self.label("LISTEN   /   ASK DAVID", ("Segoe UI", 9, "bold"))
        self.label(source.stem[:54], ("Georgia", 18))
        row = self.row()
        self.play = self.button(row, "Play", self.toggle, True)
        self.tracks = ttk.Combobox(row, state="disabled", width=34)
        self.tracks.pack(side="left", padx=7)
        self.tracks.bind("<<ComboboxSelected>>", self.track)
        self.seek = ttk.Scale(row, from_=0, to=1)
        self.seek.pack(side="left", fill="x", expand=True, padx=6)
        self.seek.bind("<ButtonPress-1>", self.start_drag)
        self.seek.bind("<ButtonRelease-1>", self.end_drag)
        tk.Label(row, textvariable=self.time, bg=PAPER, fg=INK).pack(side="right")
        self.chat = ScrolledText(win, width=76, height=13, state="disabled", wrap="word",
                                 padx=12, pady=9, relief="flat", font=("Segoe UI", 11),
                                 fg=INK, bg="white")
        self.chat.pack(expand=True, fill="both", pady=6)
        self.chat.tag_configure("speaker", foreground=GREEN, font=("Segoe UI", 10, "bold"))
        self.chat.tag_configure("source", foreground="#4b635d", font=("Segoe UI", 10))
        tk.Label(win, textvariable=self.status, bg=PAPER, fg=INK, anchor="w",
                 wraplength=600, justify="left").pack(fill="x")
        row = self.row()
        self.question = ttk.Entry(row, font=("Segoe UI", 12))
        self.question.pack(side="left", fill="x", expand=True, ipady=5, padx=(0, 8))
        self.question.bind("<Return>", self.ask)
        self.send = self.button(row, "Ask David", self.ask, True)
        self.mic = self.button(row, "Speak", self.dictate)
        row = self.row()
        tk.Checkbutton(row, variable=self.sound, text="Read answers aloud", bg=PAPER,
                       fg=INK, activebackground=PAPER).pack(side="left")
        tk.Checkbutton(row, variable=self.review, text="Review dictation", bg=PAPER,
                       fg=INK, activebackground=PAPER).pack(side="left")
        self.stop = self.button(row, "Stop voice", voice.stop)
        self.resume = self.button(row, "Resume episode", self.resume_track)
        self.button(row, "Close", self.close)
        self.start("open", "Finding passages in your book…", self.prepare, source, library)
        win.after(80, self.tick)

    def row(self):
        frame = tk.Frame(self.win, bg=PAPER)
        frame.pack(fill="x", pady=6)
        return frame

    def label(self, text, font):
        tk.Label(self.win, bg=PAPER, fg=GREEN, text=text, font=font, anchor="w").pack(fill="x")

    def button(self, row, text, command, main=False):
        btn = tk.Button(row, text=text, command=command, bg=GREEN if main else SOFT,
                        fg="white" if main else INK, bd=0, padx=12, pady=7, cursor="hand2")
        btn.pack(side="left", padx=3)
        return btn

    def prepare(self, source, library):
        folder = book_folder(source, library)
        index = Index(chapters(source, saved_pages(folder)))
        host = Host(index, folder/"Conversation.jsonl", self.messages.put, self.model)
        return host, sorted(folder.glob("*.mp3"), key=lambda x: (x.name != "Whole book.mp3", x.name))

    def start(self, kind, message, func, *args):
        self.kind = kind
        self.status.set(message)
        self.future = self.pool.submit(func, *args)
        self.controls()

    def controls(self):
        ready = not self.kind and self.host is not None and not self.closing
        for btn in (self.send, self.mic, self.question):
            btn.configure(state="normal" if ready else "disabled")
        playable = ready and self.player.duration()
        for btn in (self.play, self.resume, self.seek):
            btn.configure(state="normal" if playable else "disabled")
        self.tracks.configure(state="readonly" if ready and self.files else "disabled")
        self.stop.configure(state="normal" if self.kind in ("mic", "speech") else "disabled")

    def track(self, event=None):
        try:
            self.player.open(self.files[self.tracks.current()])
            self.status.set("Press Play. Ask a question at any time to pause.")
        except RuntimeError as exc:
            self.status.set(str(exc))
        self.controls()

    def toggle(self):
        try:
            if self.player.playing():
                self.player.pause()
            else:
                self.player.play()
        except RuntimeError as exc:
            self.status.set(str(exc))

    def resume_track(self):
        if self.player.duration():
            try:
                if not self.player.playing():
                    self.player.play()
            except RuntimeError as exc:
                self.status.set(str(exc))

    def start_drag(self, event):
        self.dragging = True

    def end_drag(self, event):
        self.dragging = False
        if not self.kind and self.player.duration():
            try:
                self.player.seek(self.seek.get())
            except RuntimeError as exc:
                self.status.set(str(exc))

    def pause(self):
        try:
            self.player.pause()
            return True
        except RuntimeError as exc:
            self.status.set(str(exc))
            return False

    def dictate(self):
        if not self.kind and self.pause():
            self.start("mic", "Listening for one question…", voice.listen)

    def ask(self, event=None):
        if self.kind or not self.host:
            return
        text = self.question.get().strip()
        if not 0 < len(text) <= MAX_QUESTION:
            self.status.set(f"Enter a question of 1 to {MAX_QUESTION} characters.")
            return
        if not self.pause():
            return
        match = re.match(r"(\d{3}) ", self.tracks.get())
        chapter = int(match[1]) if match else None
        self.start("answer", "Checking the book…", self.host.answer, text, chapter)

    def show(self, turn):
        chat = self.chat
        chat.configure(state="normal")
        for label, key in (("YOU", "question"), ("DAVID", "answer")):
            chat.insert("end", label + "    ", "speaker")
            chat.insert("end", turn[key] + "\n\n")
        if turn["source"]:
            chat.insert("end", turn["source"] + "\n", "speaker")
            chat.insert("end", turn["quote"] + "\n\n", "source")
        chat.configure(state="disabled")
        chat.see("end")

    def done(self):
        kind, self.kind = self.kind, ""
        try:
            result = self.future.result()
            if kind == "open":
                self.host, self.files = result
                for row in self.host.history:
                    self.show(row)
                if self.files:
                    self.tracks.configure(values=[file.stem for file in self.files])
                    self.tracks.current(self.files.index(self.selected) if self.selected in self.files else 0)
                    self.track()
                else:
                    self.status.set("Ask about the book now. Create MP3s in the studio to listen.")
            elif kind == "mic":
                self.controls()
                self.question.delete(0, "end")
                self.question.insert(0, result)
                if self.closing:
                    return
                if self.review.get():
                    self.status.set("Check the wording, then press Enter or Ask David.")
                elif self.player.duration() and result.lower().strip(" .!?") in (
                        "resume", "continue", "resume episode", "resume the podcast", "continue the podcast"):
                    self.question.delete(0, "end")
                    self.resume_track()
                    self.status.set("Resumed your episode.")
                else:
                    self.ask()
            elif kind == "answer":
                self.controls()
                self.question.delete(0, "end")
                self.show(result)
                self.status.set("Ask another question or resume your episode.")
                if self.sound.get() and not self.closing:
                    self.start("speech", "David is speaking…", voice.speak, result["answer"])
            else:
                self.status.set("Ask another question or resume your episode.")
        except (RuntimeError, BookError) as exc:
            self.log("Conversation step stopped (" + kind + ").")
            self.status.set(str(exc))
        except Exception as exc:
            self.log("Conversation step failed (" + type(exc).__name__ + ").")
            self.status.set("Could not complete this step. Check the book and folder access.")
        self.controls()
        if not self.kind:
            self.question.focus_set()

    def tick(self):
        while not self.messages.empty():
            msg = self.messages.get()
            self.status.set(msg)
            self.log(msg)
        if self.kind and self.future.done():
            self.done()
        if self.closing and not self.kind:
            self.finish()
            return
        if self.player.duration() and not self.dragging:
            try:
                pos, total = self.player.position(), self.player.duration()
                self.seek.configure(to=total)
                self.seek.set(pos)
                self.time.set(clock(pos) + " / " + clock(total))
                self.play.configure(text="Pause" if self.player.playing() else "Play")
            except RuntimeError as exc:
                self.status.set(str(exc))
        self.win.after(150, self.tick)

    def close(self):
        if self.closing:
            return
        self.closing = True
        if self.host:
            self.host.cancel()
        self.pause()
        voice.stop()
        self.status.set("Closing the book after this step…")
        self.controls()

    def finish(self):
        try:
            try:
                self.player.close()
            except RuntimeError:
                self.log("Windows could not close the audio device.")
            if self.host:
                self.host.close()
            while not self.messages.empty():
                self.log(self.messages.get())
        finally:
            self.pool.shutdown(wait=False)
            self.win.destroy()
