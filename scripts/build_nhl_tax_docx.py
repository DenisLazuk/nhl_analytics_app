"""Build the final NHL tax article DOCX from Markdown.

Supports the Markdown subset used by the article: headings, paragraphs, bold
text, links, blockquotes, bullet lists, horizontal rules, and local images.
"""

from __future__ import annotations

import re
import zipfile
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Mm, Pt, RGBColor

PROJECT_DIR = Path(__file__).resolve().parent.parent
ARTICLE_DIR = PROJECT_DIR / "content" / "articles" / "nhl-taxes"
SOURCE_PATH = ARTICLE_DIR / "Налоги НХЛ final.md"
OUTPUT_PATH = ARTICLE_DIR / "exports" / "Налоги НХЛ final.docx"

FONT_NAME = "Arial"
TEXT_COLOR = RGBColor(51, 51, 51)
GRAY_COLOR = RGBColor(118, 121, 123)

IMAGE_RE = re.compile(r"^!\[(?P<alt>.*?)]\((?P<path>.*?)\)$")
LINK_RE = re.compile(r"\[(?P<label>[^\]]+)]\((?P<url>https?://[^)]+)\)")
INLINE_RE = re.compile(r"(\*\*.*?\*\*|\[[^\]]+]\(https?://[^)]+\))")


def _set_run_font(run) -> None:
    run.font.name = FONT_NAME
    fonts = run._element.get_or_add_rPr().get_or_add_rFonts()
    fonts.set(qn("w:eastAsia"), FONT_NAME)


def _set_style_font(style, size: float, *, bold: bool = False, color=TEXT_COLOR) -> None:
    style.font.name = FONT_NAME
    style.font.size = Pt(size)
    style.font.bold = bold
    style.font.color.rgb = color
    fonts = style._element.get_or_add_rPr().get_or_add_rFonts()
    fonts.set(qn("w:eastAsia"), FONT_NAME)


def _configure_document(doc) -> None:
    section = doc.sections[0]
    section.page_width = Mm(210)
    section.page_height = Mm(297)
    section.top_margin = Mm(16)
    section.bottom_margin = Mm(17)
    section.left_margin = Mm(18)
    section.right_margin = Mm(18)

    styles = doc.styles
    _set_style_font(styles["Normal"], 11)
    styles["Normal"].paragraph_format.space_after = Pt(8)
    styles["Normal"].paragraph_format.line_spacing = 1.13

    _set_style_font(styles["Title"], 22, bold=True)
    styles["Title"].paragraph_format.space_after = Pt(14)
    styles["Title"].paragraph_format.keep_with_next = True

    _set_style_font(styles["Heading 1"], 16, bold=True)
    styles["Heading 1"].paragraph_format.space_before = Pt(16)
    styles["Heading 1"].paragraph_format.space_after = Pt(7)
    styles["Heading 1"].paragraph_format.keep_with_next = True

    _set_style_font(styles["Heading 2"], 13, bold=True)
    styles["Heading 2"].paragraph_format.space_before = Pt(12)
    styles["Heading 2"].paragraph_format.space_after = Pt(5)
    styles["Heading 2"].paragraph_format.keep_with_next = True

    _set_style_font(styles["Quote"], 11)
    styles["Quote"].paragraph_format.left_indent = Mm(8)
    styles["Quote"].paragraph_format.right_indent = Mm(5)

    _set_style_font(styles["List Bullet"], 9.5)
    styles["List Bullet"].paragraph_format.space_after = Pt(3)

    doc.core_properties.title = "У «Торонто» — 53%, у «Тампы» — 37%?"
    doc.core_properties.subject = "Что не учитывает вирусная таблица налогов НХЛ"
    doc.core_properties.author = "Денис"


def _add_hyperlink(paragraph, label: str, url: str) -> None:
    relationship_id = paragraph.part.relate_to(
        url,
        "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink",
        is_external=True,
    )
    hyperlink = OxmlElement("w:hyperlink")
    hyperlink.set(qn("r:id"), relationship_id)

    run = OxmlElement("w:r")
    properties = OxmlElement("w:rPr")
    fonts = OxmlElement("w:rFonts")
    for key in ("ascii", "hAnsi", "eastAsia"):
        fonts.set(qn(f"w:{key}"), FONT_NAME)
    properties.append(fonts)

    color = OxmlElement("w:color")
    color.set(qn("w:val"), "0D4F8B")
    properties.append(color)
    underline = OxmlElement("w:u")
    underline.set(qn("w:val"), "single")
    properties.append(underline)

    run.append(properties)
    text = OxmlElement("w:t")
    text.text = label
    run.append(text)
    hyperlink.append(run)
    paragraph._p.append(hyperlink)


def _add_inline_markdown(paragraph, text: str) -> None:
    cursor = 0
    for match in INLINE_RE.finditer(text):
        if match.start() > cursor:
            run = paragraph.add_run(text[cursor : match.start()])
            _set_run_font(run)

        token = match.group(0)
        if token.startswith("**") and token.endswith("**"):
            run = paragraph.add_run(token[2:-2])
            run.bold = True
            _set_run_font(run)
        else:
            link = LINK_RE.fullmatch(token)
            if link:
                _add_hyperlink(paragraph, link.group("label"), link.group("url"))
        cursor = match.end()

    if cursor < len(text):
        run = paragraph.add_run(text[cursor:])
        _set_run_font(run)


def _add_rule(doc, *, color: str, size: int) -> None:
    paragraph = doc.add_paragraph()
    paragraph.paragraph_format.space_after = Pt(7)
    properties = paragraph._p.get_or_add_pPr()
    borders = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), str(size))
    bottom.set(qn("w:space"), "1")
    bottom.set(qn("w:color"), color)
    borders.append(bottom)
    properties.append(borders)


def _add_image(doc, path: Path, alt_text: str) -> None:
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_before = Pt(5)
    paragraph.paragraph_format.space_after = Pt(10)
    paragraph.paragraph_format.keep_together = True
    shape = paragraph.add_run().add_picture(str(path), width=Inches(6.7))
    shape._inline.docPr.set("descr", alt_text)
    shape._inline.docPr.set("title", alt_text)


def build_docx() -> tuple[int, int]:
    markdown = SOURCE_PATH.read_text(encoding="utf-8")
    doc = Document()
    _configure_document(doc)
    _add_rule(doc, color="E3120B", size=32)

    expected_images = 0
    expected_links = 0

    for raw_line in markdown.splitlines():
        line = raw_line.strip()
        if not line:
            continue

        expected_links += len(LINK_RE.findall(line))
        image = IMAGE_RE.fullmatch(line)

        if image:
            image_path = (SOURCE_PATH.parent / image.group("path")).resolve()
            if not image_path.exists():
                raise FileNotFoundError(f"Image not found: {image_path}")
            _add_image(doc, image_path, image.group("alt"))
            expected_images += 1
        elif line == "---":
            _add_rule(doc, color="DADADA", size=8)
        elif line.startswith("### "):
            paragraph = doc.add_paragraph(style="Heading 2")
            _add_inline_markdown(paragraph, line[4:])
        elif line.startswith("## "):
            paragraph = doc.add_paragraph(style="Heading 1")
            _add_inline_markdown(paragraph, line[3:])
        elif line.startswith("# "):
            paragraph = doc.add_paragraph(style="Title")
            _add_inline_markdown(paragraph, line[2:])
        elif line.startswith("> "):
            paragraph = doc.add_paragraph(style="Quote")
            _add_inline_markdown(paragraph, line[2:])
        elif line.startswith("- "):
            paragraph = doc.add_paragraph(style="List Bullet")
            _add_inline_markdown(paragraph, line[2:])
        else:
            paragraph = doc.add_paragraph()
            _add_inline_markdown(paragraph, line)

    doc.save(OUTPUT_PATH)
    _validate_docx(expected_images, expected_links)
    return expected_images, expected_links


def _validate_docx(expected_images: int, expected_links: int) -> None:
    check = Document(OUTPUT_PATH)
    if len(check.inline_shapes) != expected_images:
        raise RuntimeError(
            f"Expected {expected_images} images, found {len(check.inline_shapes)}"
        )

    with zipfile.ZipFile(OUTPUT_PATH) as archive:
        media = [
            name for name in archive.namelist() if name.startswith("word/media/")
        ]
        relationships = archive.read("word/_rels/document.xml.rels").decode("utf-8")
        document_xml = archive.read("word/document.xml").decode("utf-8")

    if len(media) != expected_images:
        raise RuntimeError(f"Expected {expected_images} media files, found {len(media)}")

    actual_links = document_xml.count("<w:hyperlink")
    if actual_links != expected_links:
        raise RuntimeError(
            f"Expected {expected_links} links, found {actual_links}"
        )

    for marker in ("36,5702%", "foreign tax credit", "39,9%", "НХЛ в цифрах"):
        if marker not in document_xml:
            raise RuntimeError(f"Final text missing from DOCX: {marker}")

    if "https://t.me/+pm8VreoaS2FiZGYy" not in relationships:
        raise RuntimeError("Tracked Telegram link is missing from DOCX")


def main() -> None:
    images, links = build_docx()
    print("Built final DOCX successfully")
    print(f"Embedded images: {images}")
    print(f"Clickable links: {links}")


if __name__ == "__main__":
    main()
