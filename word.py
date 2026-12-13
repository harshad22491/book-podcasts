"""The Word summary. Its look follows the owner's own sample: A4, Aptos 12, justified, bold headings."""
import re

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Inches, Pt, RGBColor

from books import BookError

FONT = "Aptos"


def clean(text):
    """Drop control characters, which a Word file cannot hold."""
    return re.sub(r"[\x00-\x08\x0b-\x1f￾￿]", "", text)


def style(doc, name, bold):
    """Real heading styles fill Word's navigation pane, while looking like the sample's bold text."""
    look = doc.styles[name]
    look.font.name, look.font.size, look.font.bold = FONT, Pt(12), bold
    look.font.color.rgb = RGBColor(0, 0, 0)
    fonts = look.element.rPr.rFonts
    for theme in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
        fonts.attrib.pop(qn("w:" + theme), None)  # A theme font would override the named one.
    for script in ("eastAsia", "cs"):
        fonts.set(qn("w:" + script), FONT)
    shape = look.paragraph_format
    shape.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    shape.space_before, shape.space_after, shape.line_spacing = Pt(0), Pt(8), 278 / 240
    shape.keep_with_next = bold
    for border in look.element.pPr.findall(qn("w:pBdr")):
        look.element.pPr.remove(border)


def numbering(doc):
    """Add a 1. 2. 3. list and return its number."""
    root = doc.part.numbering_part.element
    ident = max((int(a.get(qn("w:abstractNumId"))) for a in root.findall(qn("w:abstractNum"))), default=0) + 1
    # Word requires every abstractNum to come before the first num.
    root.insert(0, parse_xml(
        f'<w:abstractNum {nsdecls("w")} w:abstractNumId="{ident}"><w:multiLevelType w:val="singleLevel"/>'
        '<w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="decimal"/><w:lvlText w:val="%1."/>'
        '<w:lvlJc w:val="left"/><w:pPr><w:ind w:left="720" w:hanging="720"/></w:pPr></w:lvl></w:abstractNum>'))
    return root.add_num(ident).numId


def link(doc, number, name):
    """One line of the contents list. It jumps to the chapter without needing Word to refresh anything."""
    line = doc.add_paragraph()
    shape = line.paragraph_format
    shape.left_indent, shape.first_line_indent, shape.space_after = Inches(0.5), Inches(-0.5), Pt(4)
    shape.alignment = WD_ALIGN_PARAGRAPH.LEFT
    run = line.add_run(f"{number}.\t{clean(name)}")
    run.font.color.rgb = RGBColor(0x05, 0x63, 0xC1)
    jump = parse_xml(f'<w:hyperlink {nsdecls("w")} w:anchor="chapter_{number}" w:history="1"/>')
    run._r.addprevious(jump)
    jump.append(run._r)


def anchor(heading, number):
    start = parse_xml(f'<w:bookmarkStart {nsdecls("w")} w:id="{number}" w:name="chapter_{number}"/>')
    heading._p.pPr.addnext(start)
    heading._p.append(parse_xml(f'<w:bookmarkEnd {nsdecls("w")} w:id="{number}"/>'))


def compose(title, overview, chapters, note, unsure, skipped, scans):
    doc = Document()
    page = doc.sections[0]
    page.page_width, page.page_height = Cm(21), Cm(29.7)
    page.left_margin = page.right_margin = page.top_margin = page.bottom_margin = Inches(1)
    for name in ("Normal", "Title", "Heading 1", "Heading 2"):
        style(doc, name, name != "Normal")
    info = doc.core_properties
    info.title, info.author, info.comments = clean(title)[:255], "Book Podcasts", ""

    def prose(text):
        for paragraph in re.split(r"\n\s*\n", clean(text).strip()):
            doc.add_paragraph(" ".join(paragraph.split()))

    doc.add_paragraph(clean(title), "Title")
    doc.add_paragraph("Overview", "Heading 1")
    prose(overview)
    doc.add_paragraph("Contents", "Heading 1")
    for i, (name, _) in enumerate(chapters, 1):
        link(doc, i, name)
    doc.add_paragraph("Chapters", "Heading 1").paragraph_format.page_break_before = True
    number = numbering(doc)
    for i, (name, text) in enumerate(chapters, 1):
        heading = doc.add_paragraph(clean(name), "Heading 2")
        mark = heading._p.get_or_add_pPr().get_or_add_numPr()
        mark.get_or_add_ilvl().val, mark.get_or_add_numId().val = 0, number
        anchor(heading, i)
        prose(text)
    if unsure:
        doc.add_paragraph("Names and numbers to check", "Heading 1")
        prose("These were not found in the matching part of the book.")
        for label, odd in unsure.items():
            prose(f"{label}: {', '.join(odd)}")
    if skipped:
        doc.add_paragraph("Left out", "Heading 1")
        prose(", ".join(skipped))
    if scans:
        doc.add_paragraph("Scanned pages", "Heading 1")
        for line in scans:
            prose(line)
    doc.add_paragraph("About this summary", "Heading 1")
    prose(note)
    return doc


def write(path, title, overview, chapters, note, unsure, skipped, scans=()):
    """Save the summary and return where it went. Word locks a file that is open in it."""
    part = path.with_suffix(".docx.part")
    compose(title, overview, chapters, note, unsure, skipped, scans).save(str(part))
    for target in (path, path.with_stem(path.stem + " (new)")):
        try:
            part.replace(target)
            return target
        except PermissionError:
            continue
    part.unlink()
    raise BookError("Close the summary in Word, then select Create again. Finished work is saved.")
