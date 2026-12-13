# Book Podcasts · Windows · 0.4.0

Open Book Podcasts 0.4.0.exe in the extracted folder. Keep the _internal folder beside it. For the installed copy, the launcher in the project folder opens the packaged app.

Claude reads each chapter and writes the episodes, using the model you choose. The app reaches it through Claude Code, signed in to your own Claude plan. **Book text is sent to Anthropic.** See [Privacy and your Claude plan](#privacy-and-your-claude-plan) first.

1. Choose Browse and select any unlocked English PDF or EPUB, or use [Find a book](#find-a-book). It does not have to be a book.
2. To ask David immediately, select Listen & ask David. To generate audio first, choose a full episode, one recording per chapter, both, or just summaries. Select Create. A 46-chapter book can take an hour or more with one episode per chapter.
3. Use Listen & ask David or Open folder. Look in Book Podcast Library in your Windows home folder for Summary.docx, the transcripts and the audio. The original stays unchanged. Move or rename any outputs you edit before rerunning because generated files for that book are refreshed.
4. Pause stops the current request. Finished work is kept in Progress beside your results, and the same happens if you reach your plan limit or lose the connection. To resume, choose the same file, with the same name and output option. To start fresh, move the entire result folder somewhere safe before rerunning. Episodes made by version 0.2.0 or earlier use different chapter numbers, so move those folders first. Keep a backup of your library before changing versions.

## Models and speed

- Episodes and Ask David each have their own model: Opus 5.5, Sonnet 5.5 or Haiku 5.5. The app remembers your choices. It stops if a different model answers.
- Changing the episode model on a book you have already started writes that book again from the start, and the app asks first. The earlier writing is kept, so going back to the first model brings it back. The audio is recorded again.
- Pieces at once is how many chapters or pages Claude works on together, from 1 to 3. A higher number finishes sooner and reaches your plan limit sooner. Audio is still recorded one episode at a time.

## Find a book

1. Select Find a book, type a title or author, and choose eBooks.com, Smashwords or Project Gutenberg. The shop opens in your browser. For eBooks.com, paste your search with Ctrl+V. Smashwords may ask you to sign in with a free account.
2. Buy or download the book there as usual. The app never sees your shop login or payment.
3. When a new PDF or EPUB reaches your Downloads folder, the app asks whether to use it.

Look for copies marked DRM-free. The app cannot open copy-protected books and says so when you download one.

## Scanned pages

When pages are pictures of text, the app tells you how many and asks before sending them to Claude. This uses extra plan usage, once per book. Claude can misread a poor scan or refuse a page. Summary.docx lists the pages that were scanned, refused or skipped. Create the book once before asking David about a scanned file, so that its pages have been read.

## Talk to David

Open the same PDF or EPUB to reconnect to its existing episodes and saved questions. Choose a track and press Play. You can also ask questions without generating audio.

- Type a question and press Enter, or press Speak and ask one question in English. The episode pauses when you submit or start dictation. The microphone is only used when you request it. Check Review dictation to correct speech recognition before sending.
- Read the answer and its source passage or listen to David. The citation identifies the section and the book's heading where available. Select Stop voice to interrupt speech and Resume episode to continue playback. Saying “resume the podcast” through Speak also works with automatic sending.
- Try “What did the experiment show?”, “Why did that matter?” or “How could I apply this?” Practical suggestions are labelled as interpretations. For a chapter track try “Summarize this chapter”. For the full recording specify the chapter name or number. There is no automatic chapter detection from the whole-book audio position.
- History is saved in Conversation.jsonl alongside the book's outputs. The window reopens the latest 50 entries. To start over, close the room and move this file to a private backup folder. The original books and existing MP3s stay untouched. Renaming the book or changing its contents creates a different library entry.
- Search ranks words from your question. It can miss synonyms and whole-book themes. Overview questions sample the beginning, middle and end. Each question is limited to 360 characters. The model sees at most three 660-character extracts plus short headings and one earlier topic question. A citation identifies evidence to check. It does not guarantee a correct answer. If Claude is unavailable, the app says why and answers nothing.

## What gets written

- Summary.docx holds the overview, a contents list that jumps to each chapter, and the chapter summaries. If it is open in Word while the app saves, the new one is called Summary (new).docx. A Summary.txt from an earlier version is left alone.
- Each chapter gets a summary of up to about 250 words. Chapter episodes are conversations written from the full chapter text, up to about 1,600 words for a long chapter. The whole book episode is written from the chapter summaries, so it is an overview and not every chapter in full.
- The outline decides the chapters. Parts are opened up into the chapters inside them. Pages such as the copyright notice, contents, notes, bibliography and index are left out of episodes and answers. Summary.docx lists what was left out.
- Names and larger numbers in the writing are compared with the book. Anything missing is sent back once for correction. What remains is listed at the end of Summary.docx under Names and numbers to check. This finds invented details. It cannot find two real people or figures swapped around, so check important facts against the book.

The app uses outlines, EPUB sections and page headings. Sections can include front matter. Without usable markers a book may become one long episode, written in parts. Blank pages are skipped. The app does not read charts or illustrations. Files that need a password are refused. Use English books with the two English voices.

## Tech stack

- Desktop controls use Python 3.13 and Tk. No browser or server to administer. PyInstaller bundles the runtime with the ZIP. PyMuPDF reads PDFs and EPUBs without a second converter and draws scanned pages. python-docx writes the summary, so Word is not needed to create it.
- Storage uses local text and MP3 files plus a progress folder. SQLite FTS5 builds a temporary search index in memory when a book opens. An external database is not needed for one Windows user. The library contains book text. Keep it private. Your model and speed choices are in settings.json under AppData, Local, Book Podcasts.
- Claude Code provides AI with the claude-opus-5-5, claude-sonnet-5-5 and claude-haiku-5-5 models. The app runs the installed claude.exe once per request, with at most three at a time, in an empty temporary folder, with its tools, plug-in servers and settings files turned off. The app never swaps models. If the chosen one is unavailable it stops and explains why.
- Voice questions use the Windows offline US English speech recognizer and the default microphone. David speaks the reply. Windows Media Control Interface handles local playback and seeking. The Windows speech feature is separate from the ZIP. Typed questions work without microphone access.
- MP3 creation requires Windows PowerShell 5.1, the Microsoft David Desktop and Zira Desktop voices, and FFmpeg on PATH with libmp3lame. These and Claude Code, signed in to a paid Claude plan, are separate machine prerequisites.
- See NOTICE.txt for adapted Open Notebook and Open Podcast components. Chapter extraction, output modes and speech glue are implemented here. No Docker, hosting or cloud speech service is required.
- Diagnostics show local progress and allow a report containing timestamps, version, models, speed, page counts and fixed status messages. No remote reporting is enabled. A future opt-in monitor could send error codes, durations and version to an approved private endpoint after deciding access, retention and cost. Exclude content, file names, user names and raw exceptions.
- Manual checks and automatic local pre-commit tests use unittest. The Windows workflow runs tests and packaging on pushes and pull requests once hosted. Manual workflow runs also retain the ZIP for seven days. No automatic installation, updates or publication. Hosted checks cannot confirm the physical laptop's Claude sign-in or voices.

## Privacy and your Claude plan

- Creating episodes sends the text of every included chapter to Anthropic, and pictures of scanned pages if you agree. Asking David sends your question, up to three passages and your previous topic question. Speech, dictation, audio files and the library stay on this PC.
- If Model Improvement is on in your Claude privacy settings, Anthropic can use what is sent for training. Check it at claude.ai under Settings, Privacy.
- Each book counts towards the usage limits of your Claude plan. The app ignores API keys on the PC and refuses a pay-per-use sign-in. If you have turned on extra usage for your plan, going past the limit may still be charged, so check that setting.
- This setup is for your own use with your own plan. Anthropic does not permit an app to run other people's requests through your plan. Read its [current terms](https://code.claude.com/docs/en/legal-and-compliance) before sharing the app.

## Repository choices

[SQLite FTS5](https://www.sqlite.org/fts5.html) supplies local word ranking without installing a search server or another AI model. [BM25S](https://github.com/xhluca/bm25s) is an alternative for larger indexes. [RAG-Anything](https://github.com/HKUDS/RAG-Anything) and [LightRAG](https://github.com/HKUDS/LightRAG) offer multimodal and relationship-based retrieval. Their extra indexing stages would add setup for text-only books. Reconsider them for diagrams or tables. [Vosk](https://github.com/alphacep/vosk-api) and [faster-whisper](https://github.com/SYSTRAN/faster-whisper) are options if local dictation quality needs improvement.

## Development and recovery

Install requirements.txt and PyInstaller 6.22.3 into a Python 3.13 virtual environment named .venv. Run .venv/Scripts/python.exe -m unittest discover -v and enable local checks with git config core.hooksPath hooks. Run build.ps1 in Windows PowerShell. Move an earlier dist copy and ZIP to a backup directory first. Restore by extracting the previous ZIP to a separate folder and opening its executable. The library is independent of the application.

The packaged --smoke-test checks startup and reads two synthetic files. The --sample-test option followed by a new empty folder runs the desktop processing path with an original sample EPUB, the installed speech tools and live Claude requests. Use this only with a dedicated test folder. Before wider distribution, test on another Windows PC with the prerequisites and review the bundled dependency licenses.

The optional --conversation-test flag takes a new, unused folder path. It runs a silent sample session with generated voice input, a typed follow-up and an unknown question. It requires the installed Windows speech and media components, Claude Code and FFmpeg. No live microphone input is captured.

## License

Book Podcasts is licensed under the [GNU Affero General Public License v3.0](LICENSE). See [NOTICE.txt](NOTICE.txt) for the MIT license covering adapted upstream code. The document reader uses [PyMuPDF](https://pymupdf.io/licensing), available under AGPLv3.
