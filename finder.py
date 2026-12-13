"""Find a book: open a shop in the browser, then notice the file the owner downloads there."""
import os
from pathlib import Path
from urllib.parse import quote_plus
import winreg

# A shop without {} has no confirmed search address. Its home page opens with the search copied.
SHOPS = {"eBooks.com": "https://www.ebooks.com/",
         "Smashwords": "https://www.smashwords.com/books/search?query={}",
         "Project Gutenberg (free classics)": "https://www.gutenberg.org/ebooks/search/?query={}"}
KINDS = {".pdf", ".epub", ".acsm"}


def address(shop, words):
    """Return (web address, whether the owner must paste the search)."""
    link = SHOPS[shop]
    return link.format(quote_plus(words)), "{}" not in link


def downloads():
    """The Downloads folder, even when Windows has it somewhere else."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as key:
            return Path(os.path.expandvars(winreg.QueryValueEx(key, "{374DE290-123F-4565-9164-39C4925E467B}")[0]))
    except OSError:
        return Path.home() / "Downloads"


class Watch:
    """Reports each book that arrives in a folder after the watch began, once it has stopped growing."""
    def __init__(self, folder):
        self.folder = folder
        self.seen = self.look()
        self.growing = {}

    def look(self):
        found = {}
        try:
            for file in self.folder.iterdir():
                if file.suffix.lower() in KINDS:
                    facts = file.stat()
                    found[file] = facts.st_mtime_ns, facts.st_size
        except OSError:
            pass  # A file can vanish while the browser renames it. The next look finds it.
        return found

    def fresh(self):
        ready = []
        for file, facts in self.look().items():
            if self.seen.get(file) == facts:
                continue
            if facts[1] and self.growing.get(file) == facts:
                self.seen[file] = facts
                ready.append(file)
            self.growing[file] = facts
        return ready
