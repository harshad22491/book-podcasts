import os
from pathlib import Path
import queue
import sys
import tempfile
import threading
import time
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from engine import MODEL_NAME
from studio import BookError, Paused, build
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
        root.minsize(630, 550)
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.mail = queue.Queue()
        self.stop = threading.Event()
        self.busy = False
        self.room = None
        self.closing = False
        self.library = Path.home() / "Book Podcast Library"
        self.source = self.result = None
        self.events = []
        self.mode = tk.StringVar(value=next(iter(MODES)))
        self.name = tk.StringVar(value="Choose a PDF or EPUB")
        self.state = tk.StringVar(value="Ready to start")
        root.option_add("*Font", "{Segoe UI} 10")
        frame = tk.Frame(root, bg=PAPER, padx=30, pady=22)
        frame.pack(fill="both", expand=True)
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(9, weight=1)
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
        self.pick = button(frame, "Browse…", self.browse)
        self.pick.grid(row=4, column=1, sticky="e")
        tk.Label(frame, textvariable=self.name, anchor="w", bg="white", fg=INK,
                 padx=12, width=40, height=2).grid(row=4, column=0, sticky="ew", padx=(0, 10))
        label("02    OUTPUT", 5, ("Segoe UI", 9, "bold"), GREEN, (17, 6))
        self.combo = ttk.Combobox(frame, state="readonly", values=list(MODES),
                                  textvariable=self.mode, width=35)
        self.combo.grid(row=6, column=0, sticky="ew", padx=(0, 10), ipady=5)
        self.go = button(frame, "Create", self.toggle, True)
        self.go.grid(row=6, column=1, sticky="ew")
        label("", 7, ("Segoe UI", 10, "bold"), pad=(18, 5)).configure(textvariable=self.state)
        self.bar = ttk.Progressbar(frame, mode="indeterminate")
        self.bar.grid(row=8, column=0, columnspan=2, sticky="ew")
        self.history = tk.Text(frame, height=6, width=55, bd=0, bg=PAPER, fg=DIM,
                               state="disabled", wrap="word", font=("Consolas", 9))
        self.history.grid(row=9, column=0, columnspan=2, sticky="nsew", pady=9)
        footer = tk.Frame(frame, bg=PAPER)
        footer.grid(row=10, column=0, columnspan=2, sticky="ew")
        button(footer, "Open folder", self.folder).pack(side="left")
        self.play = button(footer, "Listen & ask David", self.listen, True)
        self.play.pack(side="left", padx=8)
        self.play.configure(state="normal")
        button(footer, "Export diagnostics", self.export).pack(side="right")
        label(MODEL_NAME + "     •     English voices     •     v" + VERSION,
              11, ("Segoe UI", 9), DIM, (13, 0))
        self.log("Book text is sent to Claude through your plan. Files are saved on this PC.")
        self.log("Run the same file again to resume.")
        self.root.after(100, self.update)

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
            self.source = Path(name)
            self.name.set(self.source.name if len(self.source.name)<46 else "…" + self.source.name[-45:])
            self.result = None
            self.play.configure(state="normal")
            self.state.set("Ready to start")

    def toggle(self):
        if self.busy:
            self.stop.set()
            self.state.set("Pausing…")
            self.go.configure(state="disabled")
            return
        if not self.source:
            self.browse()
        if not self.source:
            return
        self.stop.clear()
        self.busy = True
        self.result = None
        self.go.configure(text="Pause")
        self.play.configure(state="disabled")
        self.pick.configure(state="disabled")
        self.combo.configure(state="disabled")
        self.bar.start(12)
        threading.Thread(target=self.work, args=(MODES[self.mode.get()],), daemon=True).start()

    def work(self, mode):
        def check():
            if self.stop.is_set():
                raise Paused()
        try:
            result = build(self.source, self.library, mode, self.mail.put, check)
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
                self.combo.configure(state="readonly")
                self.go.configure(text="Create", state="normal")
            elif isinstance(event, tuple):
                self.result, mode = event
                if mode != "text":
                    self.audio = self.result / "Whole book.mp3"
                    self.play.configure(state="normal")
            else:
                self.log(event)
                self.state.set(event[:76])
        self.root.after(100, self.update)

    def folder(self):
        self.library.mkdir(exist_ok=True, parents=True)
        os.startfile(self.result if self.result and self.result.exists() else self.library)

    def listen(self):
        if not self.source:
            self.browse()
        if self.source:
            self.room = ListeningRoom(self.root, self.source, self.library, self.log,
                                      getattr(self, "audio", None) if self.result else None)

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
