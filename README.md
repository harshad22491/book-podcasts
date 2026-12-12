# Book Podcasts · Windows · 0.1.1

Open Book Podcasts 0.1.1.exe in the extracted folder. Keep the _internal folder beside it. For the installed copy, the launcher in the project folder opens the packaged app.

1. Choose Browse and select an unlocked English PDF or EPUB with readable text.
2. Choose a full episode, one recording per section, both, or just summaries. Select Create. Magnitude can take a minute or two to start.
3. Use Play MP3 or Open folder. Look in Book Podcast Library in your Windows home folder for Summary.txt, transcripts and audio. The original stays unchanged. Move or rename any outputs you edit before rerunning because generated files for that book are refreshed.
4. Pause stops after the current step. To resume, choose the same file, with the same name and output option. Keep Progress beside your results. To start fresh or restore a previous result, move the entire result folder somewhere safe before rerunning. Keep a backup of your library before changing versions.

The overview and chapter notes are condensed selections of original passages. Zira asks generated questions. David reads selected passages. The full episode gives each section a turn. Chapter episodes break the selection into shorter exchanges. Review generated questions and summaries against the book. They can miss context. If Magnitude fails, the app uses basic sentence selection and scripted prompts. Try again to replace these. Extremely short sections may need little or no selection.

Scanned pages need text recognition first. The app uses outlines, EPUB sections and page headings. Sections can include front matter. Without usable markers a book may become one episode. Blank or image-only pages are skipped. The app does not read charts or images. Use English books with the two English voices.

## Tech stack

- Desktop controls use Python 3.13 and Tk. No browser or server to administer. PyInstaller bundles the runtime with the ZIP. PyMuPDF reads PDFs and EPUBs without a second converter.
- Storage uses local text and MP3 files plus a progress folder. Database and extra login are not needed for one Windows user. The library contains book text. Keep it private. No book data is sent to a hosted service by the app.
- Magnitude CLI for Windows and a discoverable local Qwen 3.5 2B model are needed for AI. The app calls only 127.0.0.1 port 10100. It starts the installed Windows launcher when necessary and closes only the instance it starts. It never changes model or sharing settings. Small sequential batches and reusable responses limit memory use and repeat work.
- MP3 creation requires Windows PowerShell 5.1, the Microsoft David Desktop and Zira Desktop voices, and FFmpeg on PATH with libmp3lame. These and Magnitude are separate machine prerequisites. No new paid service, online sign-in or model download is needed on the configured laptop.
- See NOTICE.txt for adapted Open Notebook and Open Podcast components. Chapter extraction, output modes and speech glue are implemented here. No Claude Code, Docker, hosting or cloud speech service is required.
- Diagnostics show local progress and allow a report containing timestamps, version and fixed status messages. No remote reporting is enabled. A future opt-in monitor could send error codes, durations and version to an approved private endpoint after deciding access, retention and cost. Exclude content, file names, user names and raw exceptions.
- Manual checks and automatic local pre-commit tests use unittest. The Windows workflow runs tests and packaging on pushes and pull requests once hosted. Manual workflow runs also retain the ZIP for seven days. No automatic installation, updates or publication. Hosted checks cannot confirm the physical laptop's model or voices.

## Development and recovery

Install requirements.txt and PyInstaller 6.22.3 into a Python 3.13 virtual environment named .venv. Run .venv/Scripts/python.exe -m unittest discover -v and enable local checks with git config core.hooksPath hooks. Run build.ps1 in Windows PowerShell. Move an earlier dist copy and ZIP to a backup directory first. Restore by extracting the previous ZIP to a separate folder and opening its executable. The library is independent of the application.

The packaged --smoke-test checks startup and reads two synthetic files. The --sample-test option followed by a new empty folder runs the desktop processing path with an original sample EPUB and the installed speech and model tools. Use this only with a dedicated test folder. Before wider distribution, test on another Windows PC with the prerequisites and review the bundled dependency licenses.
