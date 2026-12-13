# Book Podcasts · Windows · 0.2.0

Open Book Podcasts 0.2.0.exe in the extracted folder. Keep the _internal folder beside it. For the installed copy, the launcher in the project folder opens the packaged app.

1. Choose Browse and select an unlocked English PDF or EPUB with readable text.
2. To ask David immediately, select Listen & ask David. To generate audio first, choose a full episode, one recording per section, both, or just summaries. Select Create. Magnitude can take a minute or two to start.
3. Use Listen & ask David or Open folder. Look in Book Podcast Library in your Windows home folder for Summary.txt, transcripts and audio. The original stays unchanged. Move or rename any outputs you edit before rerunning because generated files for that book are refreshed.
4. Pause stops after the current step. To resume, choose the same file, with the same name and output option. Keep Progress beside your results. To start fresh or restore a previous result, move the entire result folder somewhere safe before rerunning. Keep a backup of your library before changing versions.

## Talk to David

Open the same PDF or EPUB to reconnect to its existing episodes and saved questions. Choose a track and press Play. You can also ask questions without generating audio.

- Type a question and press Enter, or press Speak and ask one question in English. The episode pauses when you submit or start dictation. The microphone is only used when you request it. Check Review dictation to correct speech recognition before sending.
- Read the answer and its source passage or listen to David. The citation identifies the section and the book's heading where available. Select Stop voice to interrupt speech and Resume episode to continue playback. Saying “resume the podcast” through Speak also works with automatic sending.
- Try “What did the experiment show?”, “Why did that matter?” or “How could I apply this?” Practical suggestions are labelled as interpretations. For a chapter track try “Summarize this chapter”. For the full recording specify the chapter name or number. There is no automatic chapter detection from the whole-book audio position.
- History is saved in Conversation.jsonl alongside the book's outputs. The window reopens the latest 50 entries. To start over, close the room and move this file to a private backup folder. The original books and existing MP3s stay untouched. Renaming the book or changing its contents creates a different library entry.
- Search ranks words from your question. It can miss synonyms and whole-book themes. Overview questions sample the beginning, middle and end. Each question is limited to 360 characters. The model sees at most three 660-character extracts plus short headings and one earlier topic question. A citation identifies evidence to check. It does not guarantee a correct answer. If a model is unavailable, the app can still show and read relevant text.

The overview and chapter notes are condensed selections of original passages. Zira asks generated questions. David reads selected passages. The full episode gives each section a turn. Chapter episodes break the selection into shorter exchanges. Review generated questions and summaries against the book. They can miss context. If Magnitude fails, the app uses basic sentence selection and scripted prompts. Try again to replace these. Extremely short sections may need little or no selection.

Scanned pages need text recognition first. The app uses outlines, EPUB sections and page headings. Sections can include front matter. Without usable markers a book may become one episode. Blank or image-only pages are skipped. The app does not read charts or images. Use English books with the two English voices.

## Tech stack

- Desktop controls use Python 3.13 and Tk. No browser or server to administer. PyInstaller bundles the runtime with the ZIP. PyMuPDF reads PDFs and EPUBs without a second converter.
- Storage uses local text and MP3 files plus a progress folder. SQLite FTS5 builds a temporary search index in memory when a book opens. An external database and extra login are not needed for one Windows user. The library contains book text. Keep it private. No book data is sent to a hosted service by the app.
- Magnitude CLI for Windows and its local Qwen models provide AI. The app calls only 127.0.0.1 port 10100. It starts the installed Windows launcher when necessary and closes only the instance it starts. It leaves network sharing settings untouched. For conversation it prefers the installed Qwen 3.5 9B model with a fixed 4,096-token window. The smaller 2B model remains available for summaries and fallback. When the app launches a 2B service with automatic sizing, it temporarily requests 4,096 tokens and restores automatic sizing when it closes. An existing service or custom setting is left alone. Small sequential batches and reusable responses limit memory use and repeat work.
- Voice questions use the Windows offline US English speech recognizer and the default microphone. David speaks the reply. Windows Media Control Interface handles local playback and seeking. The Windows speech feature is separate from the ZIP. Typed questions work without microphone access.
- MP3 creation requires Windows PowerShell 5.1, the Microsoft David Desktop and Zira Desktop voices, and FFmpeg on PATH with libmp3lame. These and Magnitude are separate machine prerequisites. No new paid service, online sign-in or model download is needed on the configured laptop.
- See NOTICE.txt for adapted Open Notebook and Open Podcast components. Chapter extraction, output modes and speech glue are implemented here. No Claude Code, Docker, hosting or cloud speech service is required.
- Diagnostics show local progress and allow a report containing timestamps, version and fixed status messages. No remote reporting is enabled. A future opt-in monitor could send error codes, durations and version to an approved private endpoint after deciding access, retention and cost. Exclude content, file names, user names and raw exceptions.
- Manual checks and automatic local pre-commit tests use unittest. The Windows workflow runs tests and packaging on pushes and pull requests once hosted. Manual workflow runs also retain the ZIP for seven days. No automatic installation, updates or publication. Hosted checks cannot confirm the physical laptop's model or voices.

## Repository choices

[SQLite FTS5](https://www.sqlite.org/fts5.html) supplies local word ranking without installing a search server or a second AI model. [BM25S](https://github.com/xhluca/bm25s) is an alternative for larger indexes. [RAG-Anything](https://github.com/HKUDS/RAG-Anything) and [LightRAG](https://github.com/HKUDS/LightRAG) offer multimodal and relationship-based retrieval. Their extra indexing stages would add setup for text-only books. Reconsider them for diagrams or tables. [Vosk](https://github.com/alphacep/vosk-api) and [faster-whisper](https://github.com/SYSTRAN/faster-whisper) are options if local dictation quality needs improvement.

## Development and recovery

Install requirements.txt and PyInstaller 6.22.3 into a Python 3.13 virtual environment named .venv. Run .venv/Scripts/python.exe -m unittest discover -v and enable local checks with git config core.hooksPath hooks. Run build.ps1 in Windows PowerShell. Move an earlier dist copy and ZIP to a backup directory first. Restore by extracting the previous ZIP to a separate folder and opening its executable. The library is independent of the application.

The packaged --smoke-test checks startup and reads two synthetic files. The --sample-test option followed by a new empty folder runs the desktop processing path with an original sample EPUB and the installed speech and model tools. Use this only with a dedicated test folder. Before wider distribution, test on another Windows PC with the prerequisites and review the bundled dependency licenses.

The optional --conversation-test flag takes a new, unused folder path. It runs a silent sample session with generated voice input, a typed follow-up and an unknown question. It requires the installed Windows speech and media components, local models and FFmpeg. No live microphone input is captured.

## License

Book Podcasts is licensed under the [GNU Affero General Public License v3.0](LICENSE). See [NOTICE.txt](NOTICE.txt) for the MIT license covering adapted upstream code. The document reader uses [PyMuPDF](https://pymupdf.io/licensing), available under AGPLv3.
