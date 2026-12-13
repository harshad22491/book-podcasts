# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

Book Podcasts is a Windows-only Tk desktop app. It turns a PDF or EPUB into written summaries and two-voice MP3 episodes (Zira asks, David explains), and answers questions about the book. README.md is the user manual and holds the tech stack and privacy sections; keep both current.

## Commands

Run from the repository root with the project's own Python.

```powershell
.venv/Scripts/python.exe -m unittest discover -v                          # all tests, offline, a few seconds
.venv/Scripts/python.exe -m unittest test_studio.Workflow.test_both_formats   # one test
.venv/Scripts/python.exe app.py                                           # run from source
.venv/Scripts/python.exe app.py --smoke-test                              # startup check, no Claude calls
.venv/Scripts/python.exe app.py --sample-test <folder>                    # live: full run on a built-in sample book
.venv/Scripts/python.exe app.py --conversation-test <new folder>          # live: the Ask David window
./build.ps1                                                               # tests, packages and zips into dist/
```

- The live flags use the owner's Claude plan, Windows voices and FFmpeg. `--conversation-test` writes `<folder>.failure.txt` when it fails.
- `build.ps1` refuses to overwrite an existing `dist/Book Podcasts <version>` folder. `version.txt` is the only place the version is set; the README heading repeats it.
- There is no linter. `git config core.hooksPath hooks` enables a pre-commit test run. GitHub Actions runs `build.ps1` and the smoke test on Windows.

## How it fits together

- **Finding a book:** `finder.py` opens a shop in the browser and watches the Downloads folder. `settings.py` keeps the model and speed choices.
- **Creating episodes:** `app.py` starts `studio.build` on a worker thread. `books.split` finds the chapters, `Project.summary` and `Project.script` ask Claude, `facts.Evidence` checks the reply, `speech.render` calls `speak.ps1` and FFmpeg, and `word.write` makes `Summary.docx`.
- **Working side by side:** `studio.Crew` runs up to three Claude requests at once (the owner's limit, `MOST`). The first failure or a pause stops them all. PyMuPDF and audio stay on the one build thread because PyMuPDF is not thread-safe.
- **Asking David:** `listen.py` (window) uses `conversation.Host`, which searches `retrieval.Index` (SQLite FTS5 in memory) and sends at most three passages. `conversation.ask` rejects an answer whose citation or numbers do not match its passage and shows the passage instead.
- **Section numbers are shared.** The number at the start of a track name (`003 Chapter One ...`) is the section's position in `books.split`. `listen.py` reads it back to search that chapter, so creating and asking must use the same chapter list. Both pass `saved_pages` (the text of scanned pages) to `books.split` for the same reason.

## Rules that are easy to break

- **The chosen model only, on the owner's plan.** `engine.py` is the only place that talks to Claude. It strips `ANTHROPIC_*` variables, requires a claude.ai plan sign-in and checks that the chosen model answered. The owner chose this over a local or fallback model; failures stop with a plain message. Do not pass `--bare`, which ignores the plan sign-in.
- **Book text goes through standard input**, never the command line or a log. Progress messages and `ClaudeError` text can be exported in diagnostics, so they must not contain book text, titles or raw errors.
- **Replies are cached** in `<book folder>/Progress` under a hash of model, prompt and text. That is how pause, plan limits and reruns resume. Changing a prompt in `studio.py` makes every book write that step again.
- **Shops open in the browser.** The owner's plan keeps buying, downloading and copy protection out of the app. `books.protected` only detects protection so the message is clear.
- **Pause raises `Paused` from the `check` callback.** Long steps must keep calling `check`.
- `BookError` messages are shown to the user as they are. Any other exception is reduced to its type name.
