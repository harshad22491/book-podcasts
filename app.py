import os
from pathlib import Path
import queue
import sys
import tempfile
import threading
import time
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import webbrowser

from books import PROTECTED, protected
from engine import MODELS
import finder
import settings
from studio import MOST, BookError, Paused, build, started_with
from listen import ListeningRoom

VERSION = Path(__file__).with_name("version.txt").read_text().strip()
MODES = {"Whole book + chapter MP3s": "both", "Whole book MP3": "book",
         "One MP3 per chapter": "chapters", "Written summaries only": "text"}
GREEN, INK, PAPER, DIM = "#155547", "#152e28", "#f7f6ef", "#506760"


class Window:
    def __init__(self, root):
        self.root = root
        root.title("Book Podcasts")
        root.configure(bg=PAPER)
        root.minsize(680, 640)
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.mail = queue.Queue()
        self.stop = threading.Event()
        self.busy = False
        self.room = None
        self.closing = False
        self.library = Path.home() / "Book Podcast Library"
        self.source = self.result = None
        self.events = []
        self.watch = None
        self.chosen = settings.load()
        self.writer = tk.StringVar(value=MODELS[self.chosen["episodes"]])
        self.david = tk.StringVar(value=MODELS[self.chosen["david"]])
        self.speed = tk.StringVar(value=str(self.chosen["speed"]))
        self.mode = tk.StringVar(value=next(iter(MODES)))
        self.name = tk.StringVar(value="Choose a PDF or EPUB")
        self.state = tk.StringVar(value="Ready to start")
        root.option_add("*Font", "{Segoe UI} 10")
        frame = tk.Frame(root, bg=PAPER, padx=30, pady=22)
        frame.pack(fill="both", expand=True)
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(11, weight=1)
        def label(text, row, font=("Segoe UI", 10), color=INK, pad=(0, 0)):
            w = tk.Label(frame, text=text, bg=PAPER, fg=color, font=font, anchor="w")
            w.grid(row=row, column=0, columnspan=2, sticky="ew", pady=pad)
            return w

        def button(parent, text, cmd, primary=False):
            return tk.Button(parent, text=text, command=cmd, cursor="hand2", relief="flat",
                             padx=14, pady=7, bd=0, bg=GREEN if primary else "#e3ebe4",
                             activebackground="#bcdace", fg="white" if primary else INK)

        label("BOOK PODCASTS     /     STUDIO", 0, ("Segoe UI", 9, "bold"), GREEN)
        label("Your book studio", 1, ("Georgia", 25), pad=(6, 2))
        label("Create episodes, or choose a book and ask David a question.", 2, color=DIM)
        label("01    BOOK", 3, ("Segoe UI", 9, "bold"), GREEN, (21, 5))
        source = tk.Frame(frame, bg=PAPER)
        source.grid(row=4, column=1, sticky="e")
        self.pick = button(source, "Browse…", self.browse)
        self.pick.pack(side="left")
        self.seek = button(source, "Find a book…", self.find)
        self.seek.pack(side="left", padx=(8, 0))
        tk.Label(frame, textvariable=self.name, anchor="w", bg="white", fg=INK,
                 padx=12, width=40, height=2).grid(row=4, column=0, sticky="ew", padx=(0, 10))
        label("02    OUTPUT", 5, ("Segoe UI", 9, "bold"), GREEN, (17, 6))
        self.combo = ttk.Combobox(frame, state="readonly", values=list(MODES),
                                  textvariable=self.mode, width=35)
        self.combo.grid(row=6, column=0, sticky="ew", padx=(0, 10), ipady=5)
        self.go = button(frame, "Create", self.toggle, True)
        self.go.grid(row=6, column=1, sticky="ew")
        label("03    MODELS AND SPEED", 7, ("Segoe UI", 9, "bold"), GREEN, (17, 6))
        options = tk.Frame(frame, bg=PAPER)
        options.grid(row=8, column=0, columnspan=2, sticky="ew")
        self.options = []
        for column, (text, variable, values) in enumerate((
                ("Episodes", self.writer, list(MODELS.values())), ("Ask David", self.david, list(MODELS.values())),
                ("Pieces at once", self.speed, [str(n) for n in range(1, MOST + 1)]))):
            options.columnconfigure(column, weight=1)
            tk.Label(options, text=text, bg=PAPER, fg=DIM, anchor="w").grid(row=0, column=column, sticky="w")
            box = ttk.Combobox(options, state="readonly", values=values, textvariable=variable, width=18)
            box.grid(row=1, column=column, sticky="ew", padx=(0, 10 if column < 2 else 0), ipady=4)
            box.bind("<<ComboboxSelected>>", self.remember)
            self.options.append(box)
        label("", 9, ("Segoe UI", 10, "bold"), pad=(18, 5)).configure(textvariable=self.state)
        self.bar = ttk.Progressbar(frame, mode="indeterminate")
        self.bar.grid(row=10, column=0, columnspan=2, sticky="ew")
        self.history = tk.Text(frame, height=6, width=55, bd=0, bg=PAPER, fg=DIM,
                               state="disabled", wrap="word", font=("Consolas", 9))
        self.history.grid(row=11, column=0, columnspan=2, sticky="nsew", pady=9)
        footer = tk.Frame(frame, bg=PAPER)
        footer.grid(row=12, column=0, columnspan=2, sticky="ew")
        button(footer, "Open folder", self.folder).pack(side="left")
        self.play = button(footer, "Listen & ask David", self.listen, True)
        self.play.pack(side="left", padx=8)
        self.play.configure(state="normal")
        button(footer, "Export diagnostics", self.export).pack(side="right")
        label("Claude through your plan     •     English voices     •     v" + VERSION,
              13, ("Segoe UI", 9), DIM, (13, 0))
        self.log("Book text is sent to Claude through your plan. Files are saved on this PC.")
        self.log("Run the same file again to resume.")
        self.root.after(100, self.update)
        self.root.after(1500, self.arrivals)

    def log(self, text):
        line = time.strftime("%H:%M:%S") + "   " + text
        self.events.append(line)
        self.history.configure(state="normal")
        self.history.insert("end", line + "\n")
        self.history.see("end")
        self.history.configure(state="disabled")

    def browse(self):
        name = filedialog.askopenfilename(filetypes=[("Books", "*.pdf *.epub")])
        if name:
            self.choose(Path(name))

    def choose(self, file):
        self.source = file
        self.name.set(file.name if len(file.name)<46 else "…" + file.name[-45:])
        self.result = None
        self.play.configure(state="normal")
        self.state.set("Ready to start")

    def remember(self, event=None):
        ids = {name: model for model, name in MODELS.items()}
        self.chosen = dict(episodes=ids[self.writer.get()], david=ids[self.david.get()], speed=int(self.speed.get()))
        try:
            settings.save(self.chosen)
        except OSError:
            self.log("These choices could not be saved for next time.")

    def find(self):
        """A small window that opens a shop and starts watching the Downloads folder."""
        win = tk.Toplevel(self.root, bg=PAPER, padx=24, pady=18)
        win.title("Find a book")
        win.resizable(False, False)
        win.transient(self.root)
        tk.Label(win, text="Title or author", bg=PAPER, fg=INK, anchor="w").pack(fill="x")
        words = ttk.Entry(win, width=44)
        words.pack(fill="x", ipady=4, pady=(2, 10))
        tk.Label(win, text="Shop", bg=PAPER, fg=INK, anchor="w").pack(fill="x")
        shop = ttk.Combobox(win, state="readonly", values=list(finder.SHOPS))
        shop.current(0)
        shop.pack(fill="x", ipady=4, pady=(2, 10))
        tk.Label(win, bg=PAPER, fg=DIM, justify="left", wraplength=340, anchor="w",
                 text="The shop opens in your browser. Look for PDF or EPUB copies marked DRM-free, because the "
                      "app cannot open copy-protected books. It will offer to use the file once it is in your "
                      "Downloads folder.").pack(fill="x", pady=(0, 12))

        def search(event=None):
            text = words.get().strip()
            if not text:
                words.focus_set()
                return
            link, paste = finder.address(shop.get(), text)
            if paste:
                self.root.clipboard_clear()
                self.root.clipboard_append(text)
            self.watch = finder.Watch(finder.downloads())
            webbrowser.open(link)
            self.log("Shop opened. Watching the Downloads folder for a new book.")
            self.state.set("Paste your search in the shop with Ctrl+V" if paste else "Waiting for your download")
            win.destroy()
        words.bind("<Return>", search)
        tk.Button(win, text="Search", command=search, bg=GREEN, fg="white", relief="flat", bd=0,
                  padx=14, pady=7, cursor="hand2").pack(anchor="e")
        words.focus_set()
        self.finding = win, words, shop, search

    def arrivals(self):
        """Offer each new download. Wait while a book is being made or the listening room is open."""
        open_room = self.room and self.room.win.winfo_exists()
        if self.watch and not self.busy and not open_room and not self.closing:
            for file in self.watch.fresh():
                if protected(file):
                    self.log("The new download is copy-protected.")
                    messagebox.showinfo("Copy-protected book", file.name + "\n\n" + PROTECTED)
                elif messagebox.askyesno("New download", "Use this book?\n\n" + file.name):
                    self.choose(file)
                    self.watch = None
                    break
        self.root.after(1500, self.arrivals)

    def same_model(self):
        """Ask before a different model replaces a book's finished files."""
        try:
            before = started_with(self.source, self.library)
        except OSError:
            return True  # Reading the book reports the problem in plain words.
        now = self.chosen["episodes"]
        if before in (None, now):
            return True
        old = MODELS.get(before, "another model")
        return messagebox.askokcancel(
            "Write this book again?",
            f"This book was started with {old}. Continuing with {MODELS[now]} writes it again from the start and "
            f"replaces its summary and episodes.\n\nThe earlier writing is kept, so choosing {old} again "
            "brings it back. Its audio would be recorded again.")

    def toggle(self):
        if self.busy:
            self.stop.set()
            self.state.set("Pausing…")
            self.go.configure(state="disabled")
            return
        if not self.source:
            self.browse()
        if not self.source or not self.same_model():
            return
        self.stop.clear()
        self.busy = True
        self.result = None
        self.go.configure(text="Pause")
        self.play.configure(state="disabled")
        self.pick.configure(state="disabled")
        for box in (self.combo, self.seek, *self.options):
            box.configure(state="disabled")
        self.bar.start(12)
        threading.Thread(target=self.work, args=(MODES[self.mode.get()],), daemon=True).start()

    def work(self, mode):
        def check():
            if self.stop.is_set():
                raise Paused()
        def approve(count):
            answer = queue.Queue()
            self.mail.put((answer, count))
            while True:
                try:
                    return answer.get(timeout=0.3)
                except queue.Empty:
                    check()
        model, speed = self.chosen["episodes"], self.chosen["speed"]
        self.mail.put(f"Using {MODELS[model]}, up to {speed} piece(s) at once")
        try:
            result = build(self.source, self.library, mode, self.mail.put, check,
                           model=model, speed=speed, approve=approve)
            self.mail.put((result, mode))
        except Paused:
            self.mail.put("Paused. Select Create to resume.")
        except BookError as exc:
            self.mail.put(str(exc))
        except Exception as exc:
            self.mail.put("Stopped (" + type(exc).__name__ + "). Check disk space and folder access.")
        finally:
            self.mail.put(None)

    def update(self):
        while not self.mail.empty():
            event = self.mail.get()
            if event is None:
                self.busy = False
                if self.closing:
                    self.root.destroy()
                    return
                self.bar.stop()
                self.pick.configure(state="normal")
                self.play.configure(state="normal")
                self.seek.configure(state="normal")
                for box in (self.combo, *self.options):
                    box.configure(state="readonly")
                self.go.configure(text="Create", state="normal")
            elif isinstance(event, tuple) and isinstance(event[0], queue.Queue):
                self.ask_scans(*event)
            elif isinstance(event, tuple):
                self.result, mode = event
                if mode != "text":
                    self.audio = self.result / "Whole book.mp3"
                    self.play.configure(state="normal")
            else:
                self.log(event)
                self.state.set(event[:76])
        self.root.after(100, self.update)

    def ask_scans(self, answer, count):
        choice = messagebox.askyesnocancel(
            "Scanned pages", f"{count} page(s) in this book are pictures of text.\n\n"
            "Send them to Claude to be read? This uses extra plan usage, once per book.\n\n"
            "Yes reads them. No leaves them out. Cancel stops.")
        if choice is None:
            self.stop.set()
        else:
            answer.put(choice)

    def folder(self):
        self.library.mkdir(exist_ok=True, parents=True)
        os.startfile(self.result if self.result and self.result.exists() else self.library)

    def listen(self):
        if not self.source:
            self.browse()
        if self.source:
            self.room = ListeningRoom(self.root, self.source, self.library, self.log,
                                      getattr(self, "audio", None) if self.result else None,
                                      self.chosen["david"])

    def export(self):
        name = filedialog.asksaveasfilename(initialfile="Book Podcasts diagnostics.txt",
                                             defaultextension=".txt", filetypes=[("Text", "*.txt")])
        if name:
            Path(name).write_text("Book Podcasts " + VERSION + "\n" + "\n".join(self.events),
                                  encoding="utf-8")

    def close(self):
        if self.closing:
            return
        self.closing = True
        if self.room and self.room.win.winfo_exists():
            self.room.close()
            self.room.win.bind("<Destroy>", lambda e: self.root.after_idle(self.root.destroy)
                               if e.widget == self.room.win else None, add="+")
        elif self.busy:
            self.stop.set()
            self.go.configure(state="disabled")
            self.state.set("Waiting for this step to finish before closing…")
        else:
            self.root.destroy()


def smoke(root, ui):
    from sample import make
    from books import chapters
    with tempfile.TemporaryDirectory() as folder:
        for path in make(folder):
            if len(chapters(path)) != 2:
                raise RuntimeError("Book extraction failed")
        from retrieval import Index
        import voice
        import word
        word.write(Path(folder, "Summary.docx"), "Sample", "Overview.", [("One", "Text.")], "Note.", {}, [])
        index = Index(chapters(path))
        if not index.search("shade cloth") or not Path(voice.__file__).with_suffix(".ps1").is_file():
            raise RuntimeError("Offline search or speech bundle missing")
        index.close()
        root.update()
        if not ui.go.winfo_exists():
            raise RuntimeError("Desktop startup failed")
    root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    if set(sys.argv) & {"--smoke-test", "--sample-test", "--conversation-test"}:
        root.withdraw()
    ui = Window(root)
    if "--smoke-test" in sys.argv:
        smoke(root, ui)
    elif "--conversation-test" in sys.argv:
        from sample import conversation_check
        try:
            conversation_check(root, ui, Path(sys.argv[2]).resolve())
        except Exception:
            import traceback
            Path(sys.argv[2]).with_suffix(".failure.txt").write_text(traceback.format_exc(), encoding="utf-8")
            sys.exit(1)
    elif "--sample-test" in sys.argv:
        from sample import make
        folder = Path(sys.argv[2]).resolve()
        folder.mkdir(exist_ok=True, parents=True)
        ui.library = folder / "Library"
        ui.source = make(folder)[1]
        ui.toggle()
        while ui.busy:
            root.update()
            time.sleep(0.05)
        (folder / "check.txt").write_text("\n".join(ui.events), encoding="utf-8")
        root.destroy()
        sys.exit(0 if ui.result else 1)
    else:
        root.mainloop()
