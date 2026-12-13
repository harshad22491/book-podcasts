# Changelog

## v0.4.0 (2026-12-13)

### Added
- Separate model choices for episodes and Ask David: Opus 5.5, Sonnet 5.5 or Haiku 5.5. The app asks before a different model rewrites a book.
- Up to three pieces of a book are written at the same time. You choose 1, 2 or 3.
- Find a book opens eBooks.com, Smashwords or Project Gutenberg and offers to use what you download.
- Scanned pages can be read by Claude, after the app asks you.
- Copy-protected files are recognized and explained.

### Changed
- The summary is now a Word document, Summary.docx, with a contents list. Transcripts stay as text files.

## v0.3.0 (2026-12-13)

### Changed
- Claude Opus 5.5 now writes the summaries and the conversations between Zira and David, through your own signed-in Claude plan. Earlier versions read out sentences copied from the book.
- **Book text is now sent to Anthropic.** Earlier versions kept it on the PC. See the privacy section of the README.
- Books divided into parts now give one episode per chapter. Pages such as the copyright notice, notes and index are left out.
- Episode files are named after their chapters.
- Pause stops the current request at once.

### Added
- Names and larger numbers are checked against the book, corrected once, and listed in Summary.txt if still unmatched.
- Ask David understands spelled-out chapter numbers above twelve.

### Removed
- Magnitude and the local Qwen models. There is no offline mode.

## v0.2.0

- Ask David: typed and spoken questions about a book, with the source passage.

## v0.1.1

- First version: local summaries and two-voice episodes from PDF and EPUB books.
