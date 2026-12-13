# Changelog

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
