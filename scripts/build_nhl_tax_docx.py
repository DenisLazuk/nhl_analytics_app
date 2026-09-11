"""Build NHL tax article DOCX from Markdown.

Usage:
    python scripts/build_nhl_tax_docx.py
    python scripts/build_nhl_tax_docx.py --source "Налоги НХЛ Sports.ru корзина звезды.md"
"""

from __future__ import annotations

import argparse
import re
import zipfile
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Mm, Pt, RGBColor

PROJECT_DIR = Path(__file__).resolve().parent.parent
ARTICLE_DIR = PROJECT_DIR / "content" / "articles"
DEFAULT_SOURCE = ARTICLE_DIR / "Налоги НХЛ final.md"
DEFAULT_OUTPUT = ARTICLE_DIR / "exports" / "Налоги НХЛ final.docx"
SKIP_PREFIXES = ("**Статус:**", "**Опубликовано:**", "**Графика:**", "**Цифры:**")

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


def _configure_document(doc, *, title: str, subject: str = "") -> None:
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
    _set_style_font(styles["List Number"], 11)
    styles["List Number"].paragraph_format.space_after = Pt(4)

    doc.core_properties.title = title
    doc.core_properties.subject = subject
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


def _add_inline_markdown(paragraph, text: str, *, italic: bool = False) -> None:
    cursor = 0
    for match in INLINE_RE.finditer(text):
        if match.start() > cursor:
            run = paragraph.add_run(text[cursor : match.start()])
            run.italic = italic
            _set_run_font(run)

        token = match.group(0)
        if token.startswith("**") and token.endswith("**"):
            run = paragraph.add_run(token[2:-2])
            run.bold = True
            run.italic = italic
            _set_run_font(run)
        else:
            link = LINK_RE.fullmatch(token)
            if link:
                _add_hyperlink(paragraph, link.group("label"), link.group("url"))
        cursor = match.end()

    if cursor < len(text):
        run = paragraph.add_run(text[cursor:])
        run.italic = italic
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


def build_docx(source_path: Path, output_path: Path) -> tuple[int, int]:
    markdown = source_path.read_text(encoding="utf-8")
    title = "НХЛ в цифрах"
    for raw in markdown.splitlines():
        if raw.startswith("# "):
            title = raw[2:].strip()
            break

    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc = Document()
    _configure_document(doc, title=title)
    _add_rule(doc, color="E3120B", size=32)

    expected_images = 0
    expected_links = 0

    for raw_line in markdown.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith(SKIP_PREFIXES):
            continue

        expected_links += len(LINK_RE.findall(line))
        image = IMAGE_RE.fullmatch(line)

        if image:
            image_path = (source_path.parent / image.group("path")).resolve()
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
        elif re.match(r"^\d+\.\s", line):
            paragraph = doc.add_paragraph(style="List Number")
            _add_inline_markdown(paragraph, re.sub(r"^\d+\.\s+", "", line))
        else:
            italic = line.startswith("*") and line.endswith("*") and not line.startswith("**")
            body = line[1:-1] if italic else line
            paragraph = doc.add_paragraph()
            _add_inline_markdown(paragraph, body, italic=italic)

    doc.save(output_path)
    _validate_docx(output_path, expected_images, expected_links, source_path=source_path)
    return expected_images, expected_links


def _validate_docx(
    output_path: Path,
    expected_images: int,
    expected_links: int,
    *,
    source_path: Path,
) -> None:
    check = Document(output_path)
    if len(check.inline_shapes) != expected_images:
        raise RuntimeError(
            f"Expected {expected_images} images, found {len(check.inline_shapes)}"
        )

    with zipfile.ZipFile(output_path) as archive:
        media = [
            name for name in archive.namelist() if name.startswith("word/media/")
        ]
        document_xml = archive.read("word/document.xml").decode("utf-8")

    if len(media) != expected_images:
        raise RuntimeError(f"Expected {expected_images} media files, found {len(media)}")

    actual_links = document_xml.count("<w:hyperlink")
    if actual_links != expected_links:
        raise RuntimeError(
            f"Expected {expected_links} links, found {actual_links}"
        )

    if source_path.name == DEFAULT_SOURCE.name:
        relationships = zipfile.ZipFile(output_path).read(
            "word/_rels/document.xml.rels"
        ).decode("utf-8")
        for marker in ("36,5702%", "foreign tax credit", "39,9%", "НХЛ в цифрах"):
            if marker not in document_xml:
                raise RuntimeError(f"Final text missing from DOCX: {marker}")
        if "https://t.me/+pm8VreoaS2FiZGYy" not in relationships:
            raise RuntimeError("Tracked Telegram link is missing from DOCX")
    elif "НХЛ в цифрах" not in document_xml:
        raise RuntimeError("Article text missing from DOCX: НХЛ в цифрах")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build NHL tax article DOCX")
    parser.add_argument(
        "--source",
        default=DEFAULT_SOURCE.name,
        help="Markdown file name inside content/articles/",
    )
    parser.add_argument(
        "--output",
        default="",
        help="Output .docx path (default: exports/<source stem>.docx)",
    )
    args = parser.parse_args()
    source_path = Path(args.source)
    if not source_path.is_absolute():
        source_path = ARTICLE_DIR / source_path
    if args.output:
        output_path = Path(args.output)
        if not output_path.is_absolute():
            output_path = ARTICLE_DIR / output_path
    else:
        output_path = ARTICLE_DIR / "exports" / f"{source_path.stem}.docx"

    images, links = build_docx(source_path, output_path)
    try:
        print(f"Built {output_path}")
    except UnicodeEncodeError:
        print(f"Built DOCX in exports/ ({images} images, {links} links)")
    print(f"Embedded images: {images}")
    print(f"Clickable links: {links}")


if __name__ == "__main__":
    main()
