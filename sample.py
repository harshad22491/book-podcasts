"""An original short book with two independently checkable experiments."""
from pathlib import Path
import zipfile
import pymupdf

SECTIONS = [
    ("Chapter 1. Catching the rain",
     "Mira's library had a small garden. Its only tap was far from the new seedlings. "
     "Mira placed a barrel below the sloping roof and marked the water level every morning. "
     "The first storm filled the barrel with 60 litres. Over the next five days she used "
     "8 litres each day, leaving 20 litres. The marks showed how long the water could last. "
     "When a neighbour suggested a bigger barrel, Mira decided to measure how much water "
     "the plants needed first."),
    ("Chapter 2. Testing the shade",
     "Mira planted beans in two identical beds. She stretched a shade cloth over one bed "
     "and left the other in the sun. Each bed received the same water. By the fourth day, "
     "the soil under the cloth was still damp while the uncovered bed felt dry. "
     "She repeated the trial twice and recorded the same pattern. The library kept the "
     "barrel and bought shade cloth instead of buying another barrel. Mira recorded the "
     "results in the library notebook so the next volunteer could repeat the experiment.")
]


def make(folder):
    folder = Path(folder)
    folder.mkdir(exist_ok=True, parents=True)
    pdf, epub = folder/"The library garden.pdf", folder/"The library garden.epub"
    with pymupdf.open() as doc:
        for title, body in SECTIONS:
            page = doc.new_page()
            page.insert_text((50, 80), title, fontsize=21)
            assert page.insert_textbox((50, 125, 520, 650), body, fontsize=14) >= 0
        doc.set_toc([[1, title, i] for i, (title, _) in enumerate(SECTIONS, 1)])
        doc.save(str(pdf))
    with zipfile.ZipFile(epub, "w") as z:
        z.writestr("mimetype", "application/epub+zip")
        z.writestr("META-INF/container.xml", '<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="book.opf" media-type="application/oebps-package+xml"/></rootfiles></container>')
        z.writestr("book.opf", """<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="id">
        <metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:identifier id="id">garden</dc:identifier>
        <dc:title>The library garden</dc:title><dc:language>en</dc:language></metadata>
        <manifest><item id="a" href="0.xhtml" media-type="application/xhtml+xml"/>
        <item id="b" href="1.xhtml" media-type="application/xhtml+xml"/></manifest>
        <spine><itemref idref="a"/><itemref idref="b"/></spine></package>""")
        for i, (title, body) in enumerate(SECTIONS):
            z.writestr(f"{i}.xhtml", f'<html xmlns="http://www.w3.org/1999/xhtml"><head><title>{title}</title></head><body><h1>{title}</h1><p>{body}</p></body></html>')
    return pdf, epub


if __name__ == "__main__":
    make("local/examples")
