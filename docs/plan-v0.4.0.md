# Plan: Book Podcasts v0.4.0

Status: approved and built 2026-12-13. CHANGELOG.md lists what was delivered.

## Goal

Find a book, choose the models and speed, and get a Word summary and episodes sooner, from almost any PDF or EPUB.

## What you will see

### 1. Word summary
- Each book folder gets `Summary.docx` in place of `Summary.txt`. Episode transcripts stay as `.txt`.
- It has a title, clickable contents, the overview, a heading for each chapter, "Names and numbers to check" and "Left out".
- It names the model that wrote it.
- If the summary is open in Word when the app needs to save, the app saves a copy under another name and tells you.
- An old `Summary.txt` is left where it is.

### 2. Find a book
- A "Find a book" button takes a title or author and a shop: eBooks.com, Smashwords or Project Gutenberg.
- The shop's results open in your browser. You buy or download there. The app never sees your shop login or payment.
- When a new PDF or EPUB lands in your Downloads folder, the app asks "Use this book?" It only looks after you use Find a book, and ignores files that were already there.
- If the download is copy-protected, the app says so and suggests looking for a "DRM-free" copy.
- Browse stays, for any PDF or EPUB already on the PC.

### 3. Model choice
- Two drop-downs: one for episodes, one for Ask David. Each offers Opus 5.5, Sonnet 5.5 and Haiku 5.5.
- First-time settings: Opus for both. Sonnet was planned for Ask David until the timed test below. The app remembers later choices.
- If a book was started with another model, the app warns you before rewriting it. The earlier work is kept, so switching back resumes it.
- If the chosen model does not answer, the app stops and says why. It never swaps models silently.

### 4. Speed
- A setting of 1, 2 or 3 decides how many pieces of the book Claude works on at once. It starts at 3 and never goes above 3.
- Chapter summaries, episode scripts and scanned pages can overlap. The overview still waits for all the summaries.
- Audio is recorded one episode at a time, while Claude writes the next ones.
- Pause, or reaching the plan limit, stops all the work at once. Finished pieces are kept.

### 5. Scanned pages
- The app counts pages that have a picture but no readable text. It tells you the number and asks before sending them, because they use more of your plan.
- Claude reads them using the episode model. Each page is read once and kept, even if you later change models.
- The summary lists which pages were scanned and any that could not be read.
- Ask David uses the same saved pages, so chapter numbers match the episodes.

### Files that are still refused
Password-protected, copy-protected and damaged files. Each gets a plain message.

## Not in this version
- Downloading from Z-Library, or removing copy protection.
- Buying or downloading from a shop without the browser.
- Books in languages other than English.
- Amazon and Kobo in Find a book.

## Tech stack

| Part | What it does here | Choice and reason | Main alternative | Running cost |
|---|---|---|---|---|
| Frontend | The window you use | Python's built-in Tk, as now. No rewrite is needed for a few new controls. | A web-style window, larger to ship | None |
| Backend | Runs the work | Python 3.13, with up to 3 workers from its standard library | A separate background service, not needed for one user | None |
| PDF and EPUB reading | Gets text and page pictures | PyMuPDF, as now. It can also turn a scanned page into an image. | None needed | None |
| Word files | Writes the summary | python-docx, a free library. Word itself is not required to create the file. | Controlling Word directly, which needs Word installed | None |
| Database | Finds passages for Ask David | SQLite in memory, as now. Settings go in one small file on the PC. | A database server, not needed | None |
| Hosting or installer | Delivers the app | A ZIP, as now. Nothing is hosted. | A Windows installer | None |
| Sign-in and security | Protects the plan and book text | Your Claude plan sign-in, as now. API keys stay ignored. No shop logins are handled. | None needed | None |
| AI models | Write, answer and read scans | Opus 5.5, Sonnet 5.5 and Haiku 5.5 through Claude Code | One fixed model, as now | Your existing plan |
| Outside services | Finding books | Shop search pages in your browser | A direct link to a shop; none was found that allows it | Price of any book bought |
| Testing | Catches faults | Python's unittest, as now, with a stand-in for Claude, plus one live sample run | pytest | Small plan usage for the live run |
| CI (automatic tests on each change) | Tests and packages | GitHub Actions, as now | None needed | Free at present use |
| CD (delivering updates) | Gets new versions to you | User driven: you install a new ZIP. Your library is separate and stays. | The app checks for updates online | None |
| Observability (finding faults) | Explains failures | User driven: Export diagnostics, extended with models, speed, timings and scan counts. No titles, file names or book text. | A live monitoring service | None |

## Build order

Each step is tested before the next one starts.

1. **Word summary.** The owner approves a sample document before the other steps.
2. **Model choice.** The fixed model becomes a setting, with the check on which model answered kept.
3. **Speed.** Overlapping requests, Pause and plan limits across all of them.
4. **Find a book.**
5. **Scanned pages.**
6. Update README and CLAUDE.md (the "Opus only" rule changes), then build the ZIP.

## Done means
- All automatic tests pass, and the packaged app starts on GitHub's Windows computer.
- The sample book gives the same set of files at speed 1 and speed 3, with both times reported.
- Pausing at speed 3 stops every request, and Create resumes without repeating finished work.
- A book finished in v0.3.0 reopens without being written again when Opus is chosen.
- A scanned sample can be summarized and questioned, with its pages listed.
- The Word summary opens in Word with working contents links.

## Checked while planning
- Opus 5.5, Sonnet 5.5 and Haiku 5.5 each answered through the plan, using the app's own connection settings.
- Opus read one clean, computer-made page image correctly with tools turned off.

## Risks
- **Claude may decline to type out some scanned pages**, especially from copyrighted books. Only a made-up page has been tested. If this happens often, the fallback is the text recognition built into Windows, and the owner decides.
- **Fact checks are weaker on scans**, because the writing is compared with Claude's own reading of the page.
- **Sonnet may not answer faster than Opus.** In one tiny test Opus took 5 seconds and Sonnet 8. Timed again after building on three questions about a short made-up book: Opus 4.8 to 6.3 seconds, Sonnet 4.2 to 9.3, Haiku 6.2 to 11.3. The owner chose Opus for Ask David.
- **Three at once reaches the plan limit sooner.**
- **Shop pages can change**, which could break a search link. The shop's home page is the fallback.
