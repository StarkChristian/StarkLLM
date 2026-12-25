"""Chats and answers as Word documents (docs/roadmap-2026-12.md, R1). Everything happens on this PC: the chat page
sends the messages, the engine writes the .docx with python-docx and sends it back. No template, no network.

The answers are Markdown as the model writes it; the common parts become real Word formatting: headings, bold,
italic, inline code, code blocks, lists (also numbered and nested), quotes, tables and links. Anything else stays
as text, never as raw Markdown symbols where they can be avoided.
"""
import io
import re
import unicodedata
from datetime import datetime, timezone
from typing import Dict, List, Optional

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor

# **bold**, __bold__, *italic*, _italic_, `code`, [text](url)
INLINE = re.compile(
    r"(\*\*(?P<b1>.+?)\*\*|__(?P<b2>.+?)__|(?<![\w*])\*(?P<i1>[^*\n]+?)\*(?![\w*])|(?<![\w_])_(?P<i2>[^_\n]+?)_(?![\w_])"
    r"|`(?P<code>[^`\n]+)`|\[(?P<lt>[^\]\n]+)\]\((?P<lu>[^)\s]+)\))"
)
HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
BULLET = re.compile(r"^(\s*)[-*+]\s+(.*)$")
NUMBERED = re.compile(r"^(\s*)(\d+)[.)]\s+(.*)$")
QUOTE = re.compile(r"^\s*>\s?(.*)$")
TABLE_SEP = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$")
RULE = re.compile(r"^\s*([-*_])(\s*\1){2,}\s*$")

# characters Word cannot keep (control characters other than tab and line ends)
_BAD_XML = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def _clean(text: str) -> str:
    return _BAD_XML.sub("", str(text or ""))


def _hyperlink(paragraph, text: str, url: str):
    """A real link in Word (only http, https and mailto addresses; anything else stays text)."""
    if not re.match(r"^(https?://|mailto:)", url, re.I):
        paragraph.add_run(f"{text} ({url})")
        return
    part = paragraph.part
    r_id = part.relate_to(url, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink", is_external=True)
    link = OxmlElement("w:hyperlink")
    link.set(qn("r:id"), r_id)
    run = OxmlElement("w:r")
    props = OxmlElement("w:rPr")
    color = OxmlElement("w:color")
    color.set(qn("w:val"), "1F4FBF")
    props.append(color)
    underline = OxmlElement("w:u")
    underline.set(qn("w:val"), "single")
    props.append(underline)
    run.append(props)
    t = OxmlElement("w:t")
    t.text = _clean(text)
    t.set(qn("xml:space"), "preserve")
    run.append(t)
    link.append(run)
    paragraph._p.append(link)


def add_inline(paragraph, text: str, bold: bool = False):
    """Markdown of one line into runs of a paragraph."""
    text = _clean(text)
    pos = 0
    for m in INLINE.finditer(text):
        if m.start() > pos:
            r = paragraph.add_run(text[pos:m.start()])
            r.bold = bold or None
        if m.group("b1") or m.group("b2"):
            inner = m.group("b1") or m.group("b2")
            add_inline(paragraph, inner, bold=True)
        elif m.group("i1") or m.group("i2"):
            r = paragraph.add_run(m.group("i1") or m.group("i2"))
            r.italic = True
            r.bold = bold or None
        elif m.group("code"):
            r = paragraph.add_run(m.group("code"))
            r.font.name = "Consolas"
            r.font.size = Pt(9.5)
        elif m.group("lt"):
            _hyperlink(paragraph, m.group("lt"), m.group("lu"))
        pos = m.end()
    if pos < len(text):
        r = paragraph.add_run(text[pos:])
        r.bold = bold or None


def _cells(line: str) -> List[str]:
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [c.strip() for c in s.split("|")]


def add_markdown(doc, markdown: str):
    """Markdown of an answer into the document."""
    lines = _clean(markdown).replace("\r\n", "\n").split("\n")
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.strip().startswith("```"):
            code = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code.append(lines[i])
                i += 1
            i += 1  # the closing fence
            p = doc.add_paragraph()
            r = p.add_run("\n".join(code))
            r.font.name = "Consolas"
            r.font.size = Pt(9)
            _shade(p, "F2F2F2")
            continue
        if not line.strip():
            i += 1
            continue
        h = HEADING.match(line)
        if h:
            level = min(len(h.group(1)) + 1, 6)  # the chat title is heading 1
            p = doc.add_heading(level=level)
            add_inline(p, h.group(2))
            i += 1
            continue
        if RULE.match(line):
            i += 1
            continue
        # a table: a row of cells, then a separator row
        if "|" in line and i + 1 < len(lines) and TABLE_SEP.match(lines[i + 1]):
            head = _cells(line)
            rows = []
            i += 2
            while i < len(lines) and "|" in lines[i] and lines[i].strip():
                rows.append(_cells(lines[i]))
                i += 1
            cols = max([len(head)] + [len(r) for r in rows])
            table = doc.add_table(rows=1 + len(rows), cols=cols)
            table.style = "Table Grid"
            for c in range(cols):
                cell = table.rows[0].cells[c]
                add_inline(cell.paragraphs[0], head[c] if c < len(head) else "", bold=True)
            for r_i, row in enumerate(rows, start=1):
                for c in range(cols):
                    add_inline(table.rows[r_i].cells[c].paragraphs[0], row[c] if c < len(row) else "")
            doc.add_paragraph()
            continue
        b = BULLET.match(line)
        n = NUMBERED.match(line)
        if b or n:
            indent = len((b or n).group(1).replace("\t", "    "))
            depth = min(indent // 2, 2)
            if b:
                style = "List Bullet" if depth == 0 else f"List Bullet {depth + 1}"
                p = doc.add_paragraph(style=style)
                add_inline(p, b.group(2))
            else:
                # the number the model wrote is kept (Word's own numbering would restart in odd places)
                p = doc.add_paragraph(style="List Paragraph")
                p.paragraph_format.left_indent = Pt(18 * (depth + 1))
                p.paragraph_format.first_line_indent = Pt(-14)
                p.add_run(f"{n.group(2)}. ")
                add_inline(p, n.group(3))
            i += 1
            continue
        q = QUOTE.match(line)
        if q:
            quoted = []
            while i < len(lines) and QUOTE.match(lines[i]):
                quoted.append(QUOTE.match(lines[i]).group(1))
                i += 1
            p = doc.add_paragraph(style="Quote") if "Quote" in [s.name for s in doc.styles] else doc.add_paragraph()
            for k, ql in enumerate(quoted):
                if k:
                    p.add_run().add_break()
                add_inline(p, ql)
            continue
        # a paragraph: lines until an empty line or another block
        para = [line.strip()]
        i += 1
        while i < len(lines) and lines[i].strip() and not _starts_block(lines, i):
            para.append(lines[i].strip())
            i += 1
        p = doc.add_paragraph()
        for k, pl in enumerate(para):
            if k:
                p.add_run().add_break()
            add_inline(p, pl)


def _starts_block(lines: List[str], i: int) -> bool:
    line = lines[i]
    return bool(line.strip().startswith("```") or HEADING.match(line) or BULLET.match(line) or NUMBERED.match(line)
                or QUOTE.match(line) or RULE.match(line)
                or ("|" in line and i + 1 < len(lines) and TABLE_SEP.match(lines[i + 1])))


def _shade(paragraph, fill: str):
    props = paragraph._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    props.append(shd)


AI_NOTE = "Created with AI assistance (StarkLLM)"
_CUSTOM_PROPS_CT = "application/vnd.openxmlformats-officedocument.custom-properties+xml"
_CUSTOM_PROPS_NS = "http://schemas.openxmlformats.org/officeDocument/2006/custom-properties"
_VT_NS = "http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes"
# the format id every custom document property carries (ECMA-376 part 1, 22.3.2.2)
_CUSTOM_PROP_FMTID = "{D5CDD505-2E9C-101B-9397-08002B2CF9AE}"


def generator_name(version: str = "") -> str:
    """'StarkLLM 2.7.0 (AI-generated content)': who made the file, in its properties (EU AI Act, Article 50(2))."""
    return f"StarkLLM {version} (AI-generated content)" if version else "StarkLLM (AI-generated content)"


MARK_KINDS = ("chat", "chat-answer", "letter", "summary", "studio", "audio")


def mark_fields(model: str = "", kind: str = "chat", now: Optional[datetime] = None) -> Dict[str, str]:
    """The fields of the mark of an AI-made file besides the generator (docs/design/ai-notices.md, section 4):
    model (when known), created (ISO 8601, UTC) and kind. They hold no personal data."""
    name = re.sub(r"[^\w.:\-/@+]", "", str(model or ""))[:80]
    moment = (now or datetime.now(timezone.utc)).astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    fields = {"model": name} if name else {}
    fields.update({"created": moment, "kind": kind if kind in MARK_KINDS else "chat"})
    return fields


def _mark_ai_generated(doc, version: str, model: str = "", kind: str = "chat", now: Optional[datetime] = None):
    """Machine-readable marking of AI-generated content (EU AI Act, Article 50(2)): the core properties (creator,
    keywords, comments), the application in docProps/app.xml, and custom properties: ai_generated=true, generator,
    and (mark_fields) model, created and kind."""
    from xml.sax.saxutils import escape

    from docx.opc.constants import RELATIONSHIP_TYPE as RT
    from docx.opc.packuri import PackURI
    from docx.opc.part import Part

    generator = generator_name(version)
    props = doc.core_properties
    props.author = generator  # dc:creator
    props.last_modified_by = generator
    props.keywords = "AI-generated"
    props.comments = "AI-generated content, created with StarkLLM"
    package = doc.part.package
    for part in package.iter_parts():
        if str(part.partname) == "/docProps/app.xml" and isinstance(getattr(part, "_blob", None), bytes):
            # the template of python-docx says "Microsoft Macintosh Word" here
            part._blob = re.sub(rb"<Application>[^<]*</Application>",
                                b"<Application>" + escape(generator).encode("utf-8") + b"</Application>", part._blob)
    xml = (
        "<?xml version='1.0' encoding='UTF-8' standalone='yes'?>\n"
        f'<Properties xmlns="{_CUSTOM_PROPS_NS}" xmlns:vt="{_VT_NS}">'
        f'<property fmtid="{_CUSTOM_PROP_FMTID}" pid="2" name="ai_generated"><vt:bool>true</vt:bool></property>'
        f'<property fmtid="{_CUSTOM_PROP_FMTID}" pid="3" name="generator"><vt:lpwstr>{escape(generator)}</vt:lpwstr></property>'
        + "".join(f'<property fmtid="{_CUSTOM_PROP_FMTID}" pid="{4 + n}" name="{name}"><vt:lpwstr>{escape(value)}</vt:lpwstr></property>'
                  for n, (name, value) in enumerate(mark_fields(model, kind, now).items()))
        + "</Properties>"
    ).encode("utf-8")
    custom = Part(PackURI("/docProps/custom.xml"), _CUSTOM_PROPS_CT, xml, package)
    package.relate_to(custom, RT.CUSTOM_PROPERTIES)


def _ai_footer(doc, text: str):
    """A short visible line at the foot of every page: the reader sees that the content was made with AI."""
    for section in doc.sections:
        p = section.footer.paragraphs[0] if section.footer.paragraphs else section.footer.add_paragraph()
        p.text = ""
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(_clean(text))
        r.font.size = Pt(8)
        r.font.color.rgb = RGBColor(0x77, 0x77, 0x77)


# ── right to left (S06, MSI 2.7.1-t1: Persian and Arabic answers were left aligned, the full stop on the wrong side) ──
def is_rtl(text: str) -> bool:
    """Most words of the text are written from right to left (a Latin name in a Persian sentence does not turn it)."""
    rtl = ltr = 0
    for word in (text or "").split():
        kinds = {unicodedata.bidirectional(c) for c in word}
        if kinds & {"R", "AL"}:
            rtl += 1
        elif "L" in kinds:
            ltr += 1
    return rtl > ltr or (rtl == ltr and rtl > 0)


# the places of these elements in w:pPr, w:rPr and w:tblPr are fixed: they go before these
_AFTER_BIDI = ("w:adjustRightInd", "w:snapToGrid", "w:spacing", "w:ind", "w:contextualSpacing", "w:mirrorIndents",
               "w:suppressOverlap", "w:jc", "w:textDirection", "w:textAlignment", "w:textboxTightWrap", "w:outlineLvl",
               "w:divId", "w:cnfStyle", "w:rPr", "w:sectPr", "w:pPrChange")
_AFTER_RTL = ("w:cs", "w:em", "w:lang", "w:eastAsianLayout", "w:specVanish", "w:oMath")
_AFTER_SZCS = ("w:highlight", "w:u", "w:effect", "w:bdr", "w:shd", "w:fitText", "w:vertAlign") + ("w:rtl",) + _AFTER_RTL
_AFTER_BCS = ("w:i", "w:iCs", "w:caps", "w:smallCaps", "w:strike", "w:dstrike", "w:outline", "w:shadow", "w:emboss", "w:imprint",
              "w:noProof", "w:snapToGrid", "w:vanish", "w:webHidden", "w:color", "w:spacing", "w:w", "w:kern", "w:position",
              "w:sz", "w:szCs") + _AFTER_SZCS
_AFTER_VISUAL = ("w:tblStyleRowBandSize", "w:tblStyleColBandSize", "w:tblW", "w:jc", "w:tblCellSpacing", "w:tblInd", "w:tblBorders",
                 "w:shd", "w:tblLayout", "w:tblCellMar", "w:tblLook")


def _put(parent, tag: str, successors, **attrs):
    el = parent.find(qn(tag))
    if el is None:
        el = OxmlElement(tag)
        after = [c for c in parent if c.tag in {qn(t) for t in successors}]
        if after:
            after[0].addprevious(el)
        else:
            parent.append(el)
    for k, v in attrs.items():
        el.set(qn(f"w:{k}"), v)
    return el


def _run_rtl(r):
    """A run of a right-to-left paragraph: its letters in the fonts, size and weight of complex scripts."""
    rpr = r.get_or_add_rPr()
    _put(rpr, "w:rtl", _AFTER_RTL)
    if rpr.find(qn("w:b")) is not None:
        _put(rpr, "w:bCs", _AFTER_BCS)
    size = rpr.find(qn("w:sz"))
    if size is not None:
        _put(rpr, "w:szCs", _AFTER_SZCS, val=size.get(qn("w:val")))


def _paragraph_direction(p, rtl: bool):
    if not rtl:
        return
    _put(p._p.get_or_add_pPr(), "w:bidi", _AFTER_BIDI)
    for r in p._p.iter(qn("w:r")):
        fonts = r.find(qn("w:rPr") + "/" + qn("w:rFonts")) if r.find(qn("w:rPr")) is not None else None
        text = "".join(t.text or "" for t in r.iter(qn("w:t")))
        if fonts is not None and fonts.get(qn("w:ascii")) == "Consolas" and not is_rtl(text):
            continue  # code stays as it is
        if any(unicodedata.bidirectional(c) == "L" for c in text) and not any(unicodedata.bidirectional(c) in ("R", "AL") for c in text):
            continue  # "120 EUR" keeps the order of its parts
        _run_rtl(r)


RTL_LANGUAGES = ("fa", "ar", "he", "ur")


def _set_directions(doc, rtl_letter: bool = False):
    """Every paragraph and table in the direction of most of its words; rtl_letter: a letter in a right-to-left language
    stands at the right as a whole, also its lines in Latin letters (a street, a name)."""
    for style in ("Normal",):
        rpr = doc.styles[style].element.get_or_add_rPr()
        rpr.get_or_add_rFonts().set(qn("w:cs"), "Arial")  # Arabic letters; the Latin font of the document has none
    for p in doc.paragraphs:
        _paragraph_direction(p, rtl_letter or is_rtl(p.text))
    for table in doc.tables:
        rtl = is_rtl(" ".join(c.text for row in table.rows for c in row.cells))
        if rtl:
            _put(table._tbl.tblPr, "w:bidiVisual", _AFTER_VISUAL)
        for row in table.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    _paragraph_direction(p, rtl)
    for section in doc.sections:
        for p in section.footer.paragraphs:
            _paragraph_direction(p, is_rtl(p.text))


def _set_language(doc, lang: str):
    """The language of the text, for Word's spelling check ("de", "fr-FR")."""
    if not re.fullmatch(r"[a-z]{2,3}(?:-[A-Za-z]{2,4})?", lang or ""):
        return
    rpr = doc.styles["Normal"].element.get_or_add_rPr()
    for old in rpr.findall(qn("w:lang")):
        rpr.remove(old)
    el = OxmlElement("w:lang")
    el.set(qn("w:val"), lang)
    rpr.append(el)


def chat_to_docx(title: str, messages: List[Dict], labels: Optional[Dict[str, str]] = None, date_text: str = "",
                 version: Optional[str] = None, letter: bool = False, lang: str = "") -> bytes:
    """messages: [{role: 'user'|'assistant', content, time?, sources?: [str]}] -> the bytes of a .docx file.
    labels: the words of the user's language ({"user", "assistant", "sources", "exported", "ai_note"}).
    version: the app version for the document properties (default: the engine's version).
    letter: a reply letter, which is the document itself: only its text, without the title, the "Exported from
    StarkLLM" line and the speaker labels, which were in the UI language above a letter in another language (scenario
    round 50). The AI note stays in the footer. lang: the language of the text."""
    words = {"user": "You", "assistant": "StarkLLM", "sources": "Sources", "exported": "Exported from StarkLLM",
             "ai_note": AI_NOTE}
    words.update({k: v for k, v in (labels or {}).items() if isinstance(v, str) and v.strip()})
    if version is None:
        from app.core.config import settings
        version = settings.VERSION
    doc = Document()
    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(11)
    doc.core_properties.title = _clean(title)[:200]
    _mark_ai_generated(doc, _clean(version)[:40], model=words.get("model", ""), kind=words.get("kind", "letter" if letter else "chat"))
    _ai_footer(doc, words["ai_note"])
    _set_language(doc, lang)
    if letter:
        for m in messages:
            if m.get("role") not in ("user", "assistant"):
                continue
            # one paragraph per block of the letter, its line breaks kept (address blocks, the closing)
            for block in re.split(r"\n[ \t]*\n", _clean(m.get("content", "")).strip("\n")):
                p = doc.add_paragraph()
                for k, line in enumerate(block.split("\n")):
                    if k:
                        p.add_run().add_break()
                    p.add_run(line)
        _set_directions(doc, (lang or "")[:2] in RTL_LANGUAGES)
        buf = io.BytesIO()
        doc.save(buf)
        return buf.getvalue()
    doc.add_heading(_clean(title) or "StarkLLM", level=1)
    meta = doc.add_paragraph()
    run = meta.add_run(f"{words['exported']}{' · ' + date_text if date_text else ''}")
    run.font.size = Pt(9)
    run.font.color.rgb = RGBColor(0x66, 0x66, 0x66)
    for m in messages:
        role = m.get("role")
        if role not in ("user", "assistant"):
            continue
        who = doc.add_paragraph()
        r = who.add_run(words["user"] if role == "user" else words["assistant"])
        r.bold = True
        r.font.color.rgb = RGBColor(0x4F, 0x46, 0xE5) if role == "user" else RGBColor(0x05, 0x96, 0x69)
        if m.get("time"):
            t = who.add_run(f"  {m['time']}")
            t.font.size = Pt(9)
            t.font.color.rgb = RGBColor(0x88, 0x88, 0x88)
        if role == "user":
            p = doc.add_paragraph()
            for k, line in enumerate(_clean(m.get("content", "")).split("\n")):
                if k:
                    p.add_run().add_break()
                p.add_run(line)
        else:
            add_markdown(doc, m.get("content", ""))
        sources = [s for s in (m.get("sources") or []) if isinstance(s, str) and s.strip()]
        if sources:
            p = doc.add_paragraph()
            sr = p.add_run(f"{words['sources']}: ")
            sr.italic = True
            sr.font.size = Pt(9)
            for k, s in enumerate(sources[:30]):
                x = p.add_run(("; " if k else "") + _clean(s)[:300])
                x.font.size = Pt(9)
                x.italic = True
        sep = doc.add_paragraph()
        sep.alignment = WD_ALIGN_PARAGRAPH.CENTER
        sep.add_run("· · ·").font.color.rgb = RGBColor(0xBB, 0xBB, 0xBB)
    _set_directions(doc)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
