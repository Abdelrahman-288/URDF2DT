"""Builds the manual (PDF and Word) in "User Manual/" from docs/manual/manual.md, and docs/REBUILD_PLAN.pdf.

    python scripts/build_manual.py --screens     also takes the pictures again, from the real window

The screens must be built first (npm run build in urdf2dt-web).
"""

from __future__ import annotations

import sys
import tempfile
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "urdf2dt-core")]
SOURCE, IMAGES, OUT = ROOT / "docs/manual/manual.md", ROOT / "docs/manual/images", ROOT / "User Manual"

from markdown_it import MarkdownIt  # noqa: E402
from urdf2dt.version import APP_VERSION  # noqa: E402

CSS = """
body { font: 10.5pt/1.5 "Segoe UI", "Helvetica Neue", Arial, sans-serif; color: #1f2328; }
h1 { font-size: 26pt; margin: 0 0 4pt; } h2 { font-size: 15pt; margin: 22pt 0 6pt; break-after: avoid; }
p, ul, ol { margin: 0 0 8pt; } li { margin-bottom: 3pt; } a { color: #0b5cad; }
img { display: block; width: 84%; border: 1px solid #d0d7de; border-radius: 4px; }
figure { margin: 8pt 0 10pt; break-inside: avoid; } figcaption { font-size: 9pt; color: #57606a; }
table { width: 100%; border-collapse: collapse; margin: 0 0 10pt; } tr { break-inside: avoid; }
th, td { text-align: left; vertical-align: top; border-bottom: 1px solid #d0d7de; padding: 4pt 8pt 4pt 0; }
code { font: 9.5pt Consolas, Menlo, monospace; overflow-wrap: anywhere; }
"""


def text() -> str:
    return SOURCE.read_text(encoding="utf-8").replace("{VERSION}", APP_VERSION)


def screens() -> None:
    from window_driver import Driver, pause

    d = Driver(Path(tempfile.mkdtemp()))
    d.window.resize(1280, 800)

    def snap(name: str, ms: int = 800) -> None:
        pause(ms)
        d.window.grab().save(str(IMAGES / f"{name}.png"))

    def put(selector: str, value: object) -> None:
        d.wait(selector, f"!!document.querySelector({selector!r})")
        d.js(f"(() => {{ const e = document.querySelector({selector!r}); e.value = '{value}'; for (const n of ['input', 'change']) "
             "e.dispatchEvent(new Event(n, {bubbles: true})); return true; })()")

    def pose(*q: float) -> None:
        for i, value in enumerate(q):
            put(f'input[data-joint="{i}"]', value)

    def press(selector: str) -> None:
        d.js(f"(document.querySelector({selector!r}).click(), true)")

    def screen(route: str, ready: str) -> None:
        d.go(route)
        d.wait(route, f"!!document.querySelector({ready!r})")

    meshes = "/meshes/.test(document.querySelector('[data-role=\"viewport-status\"]')?.textContent ?? '')"
    d.wait("the start screen", "!!document.querySelector('[data-action=\"open-sample\"]')")
    d.js("(localStorage.setItem('urdf2dt.tour', 'seen'), true)")
    screen("settings", '[data-form="settings"]')
    press('[name="theme"][value="light"]')
    d.click('[data-form="settings"] button[type="submit"]')
    screen("start", '[data-action="open-sample"]')
    snap("start")
    press('[data-action="open-sample"]')
    d.wait("the robot", meshes, 40)
    pose(0.6, -1.2, 1.5, -1.9, -1.57, 0)
    d.wait("the exact shapes", "/convex/.test(document.querySelector('[data-role=\"checks\"]').textContent)", 60)
    snap("workspace")
    press('[data-action="save-pose"]')
    press('[data-add-obstacle="Table"]')
    press('[data-add-obstacle="Post"]')
    put('[data-obstacle="1"][data-field="xyz0"]', 0.62)
    put('[data-obstacle="1"][data-field="xyz1"]', 0.05)
    pose(-0.7, -1.2, 1.5, -1.9, -1.57, 0)
    press('[data-action="save-pose"]')
    pose(0, -1, 1.5, -1.9, -1.57, 0)
    d.wait("the post", "/touches Post/.test(document.querySelector('[data-role=\"checks\"]').textContent)")
    snap("obstacles", 4500)  # the message about the saved pose goes away first
    screen("motion", '[data-form="motion"]')
    put('[name="path"]', "smooth")
    press('[name="avoid"]')
    d.click('[data-form="motion"] button[type="submit"]')
    d.wait("the motion", "document.querySelectorAll('.chart').length >= 3", 60)
    press('[data-action="play"]')
    pause(1300)
    press('[data-action="play"]')
    snap("motion")
    screen("kinematics", '[data-form="ik"] [name="z"]')
    d.wait("the target", "document.querySelector('[data-form=\"ik\"] [name=\"z\"]').value")
    d.click('[data-form="ik"] button[type="submit"]')
    d.wait("an answer", "!!document.querySelector('[data-role=\"ik\"] p')")
    snap("kinematics")
    screen("dynamics", '[data-form="payload"]')
    put('[data-form="payload"] [name="mass"]', 5)
    d.click('[data-form="payload"] button')
    d.wait("the payload", "!!document.querySelector('[data-role=\"payload\"] table')")
    snap("payload")
    screen("analysis", "form")
    d.js("([...document.querySelectorAll('button')].find((b) => b.textContent.trim() === 'Sample workspace').click(), true)")
    snap("analysis", 6000)
    screen("simulation", "form")
    press('main form button[type="submit"]')
    d.wait("the simulation", "document.querySelectorAll('.chart').length >= 1", 60)
    press('[data-action="play"]')
    pause(700)
    press('[data-action="play"]')
    snap("simulation")
    screen("compare", '[data-form="compare"]')
    put('[data-form="compare"] [name="path"]', (ROOT / "robots/abb_irb1200_support/urdf/irb1200_5_90.urdf").as_posix())
    d.click('[data-form="compare"] button[type="submit"]')
    d.wait("the comparison", "document.querySelectorAll('.joint-compare table').length === 2", 60)
    put('[data-form="compare"] [name="path"]', "irb1200_5_90.urdf")  # not this computer's folders
    snap("compare")
    screen("edit", '.edit-table input')
    put('.edit-table input[data-element="elbow_joint"][data-field="z"]', 0.6)
    put('input[data-element="forearm_link"][data-field="mass"]', 3)
    d.click('[data-form="edit"] button[type="submit"]')
    d.wait("the changed copy", "/changed copy/.test(document.querySelector('.notice')?.textContent ?? '')")
    snap("edited", 4500)
    d.window.close()


def pdf(source: Path, markdown: str, title: str, target: Path) -> None:
    from PySide6.QtCore import QEventLoop, QMarginsF, QUrl
    from PySide6.QtGui import QPageLayout, QPageSize
    from PySide6.QtWebEngineCore import QWebEnginePage
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication(sys.argv[:1])
    body = MarkdownIt().enable("table").render(markdown)
    body = body.replace("<p><img", "<figure><img").replace(".png\" alt=\"", ".png\" data-caption=\"")
    script = ("<script>for (const i of document.images) { const c = document.createElement('figcaption'); "
              "c.textContent = i.dataset.caption; i.alt = i.dataset.caption; i.after(c); }</script>")
    page_file = source.with_suffix(".tmp.html")
    page_file.write_text(f"<!doctype html><html lang=en><meta charset=utf-8><title>{title}</title><style>{CSS}</style>"
                         f"{body}{script}", encoding="utf-8")
    try:
        paper = QPageLayout(QPageSize(QPageSize.PageSizeId.A4), QPageLayout.Orientation.Portrait, QMarginsF(18, 18, 18, 18), QPageLayout.Unit.Millimeter)
        page, loop, done = QWebEnginePage(), QEventLoop(), []
        page.loadFinished.connect(lambda ok: page.printToPdf(str(target), paper))
        page.pdfPrintingFinished.connect(lambda path, ok: (done.append(ok), loop.quit()))
        page.load(QUrl.fromLocalFile(str(page_file)))
        loop.exec()
        if done != [True]:
            raise SystemExit("the PDF could not be written")
        page.deleteLater()
        app.processEvents()
    finally:
        page_file.unlink()


# ---- Word: the few parts of the format this manual needs, so no extra package is required.

NS = ('xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
      'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
      'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
      'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
      'xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture"')
HEAD = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
TEXT_WIDTH = 9866  # twentieths of a point: A4 less two margins of 18 mm


def word() -> None:
    from PIL import Image

    relations, media, content, lists = [], [], [], 0

    def link(kind: str, target: str, external: bool = False) -> str:
        relations.append(f'<Relationship Id="rId{len(relations) + 10}" Type="{REL}/{kind}" Target="{escape(target)}"'
                         f'{" TargetMode=" + chr(34) + "External" + chr(34) if external else ""}/>')
        return f"rId{len(relations) + 9}"

    def runs(children, bold: bool = False) -> str:
        out, open_link = "", None
        for t in children:
            if t.type in ("strong_open", "strong_close"):
                bold = t.type == "strong_open"
            elif t.type == "link_open":
                open_link = link("hyperlink", t.attrs["href"], external=True)
                out += f'<w:hyperlink r:id="{open_link}">'
            elif t.type == "link_close":
                out += "</w:hyperlink>"
                open_link = None
            elif t.type == "softbreak":
                out += '<w:r><w:t xml:space="preserve"> </w:t></w:r>'
            elif t.type in ("text", "code_inline") and t.content:
                style = ('<w:rStyle w:val="Hyperlink"/>' if open_link else "") + ('<w:rFonts w:ascii="Consolas" w:hAnsi="Consolas"/>' if t.type == "code_inline" else "") + ("<w:b/>" if bold else "")
                out += f'<w:r><w:rPr>{style}</w:rPr><w:t xml:space="preserve">{escape(t.content)}</w:t></w:r>'
        return out

    def paragraph(inner: str, style: str = "", extra: str = "") -> str:
        named = f'<w:pStyle w:val="{style}"/>' if style else ""
        return f"<w:p><w:pPr>{named}{extra}</w:pPr>{inner}</w:p>"

    def picture(token) -> None:
        file = SOURCE.parent / token.attrs["src"]
        number = len(media) + 1
        media.append(file)
        wide, high = Image.open(file).size
        cx = round(TEXT_WIDTH * 635 * 0.84)
        cy, caption = round(cx * high / wide), escape(token.content, {'"': "&quot;"})
        content.append(paragraph(
            f'<w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="{cx}" cy="{cy}"/>'
            f'<wp:docPr id="{number}" name="Picture {number}" descr="{caption}"/>'
            '<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:pic>'
            f'<pic:nvPicPr><pic:cNvPr id="{number}" name="{file.name}"/><pic:cNvPicPr/></pic:nvPicPr>'
            f'<pic:blipFill><a:blip r:embed="{link("image", "media/" + file.name)}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
            f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr>'
            '</pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r>', extra="<w:keepNext/>"))
        content.append(paragraph(f"<w:r><w:t>{escape(token.content)}</w:t></w:r>", "Caption"))

    style, listing, row, widths, header = "", "", [], [], False
    for token in MarkdownIt().enable("table").parse(text()):
        if token.type == "heading_open":
            style = "Title" if token.tag == "h1" else "Heading1"
        elif token.type in ("bullet_list_open", "ordered_list_open"):
            lists += token.type == "ordered_list_open"
            listing = f'<w:numPr><w:ilvl w:val="0"/><w:numId w:val="{lists + 1 if token.type == "ordered_list_open" else 1}"/></w:numPr>'
        elif token.type in ("bullet_list_close", "ordered_list_close"):
            listing = ""
        elif token.type == "table_open":
            widths = []
        elif token.type == "thead_open":
            header = True
        elif token.type == "thead_close":
            header = False
        elif token.type == "tr_open":
            row = []
        elif token.type == "tr_close":
            if not widths:
                widths = {2: [3600, TEXT_WIDTH - 3600], 3: [2300, 3700, TEXT_WIDTH - 6000]}[len(row)]
                content.append(f'<w:tbl><w:tblPr><w:tblStyle w:val="Lines"/><w:tblW w:w="{TEXT_WIDTH}" w:type="dxa"/><w:tblLayout w:type="fixed"/></w:tblPr>'
                               f'<w:tblGrid>{"".join(f"<w:gridCol w:w={chr(34)}{w}{chr(34)}/>" for w in widths)}</w:tblGrid>')
            cells = "".join(f'<w:tc><w:tcPr><w:tcW w:w="{w}" w:type="dxa"/></w:tcPr>{paragraph(cell, "Cell")}</w:tc>' for w, cell in zip(widths, row))
            content.append(f'<w:tr><w:trPr><w:cantSplit/>{"<w:tblHeader/>" if header else ""}</w:trPr>{cells}</w:tr>')
        elif token.type == "table_close":
            content.append("</w:tbl>" + paragraph("", "Cell"))
            widths, row = [], []
        elif token.type == "th_open" or token.type == "td_open":
            style = "cell"
        elif token.type == "inline":
            if style == "cell":
                row.append(runs(token.children, bold=header))
            elif token.children[0].type == "image":
                picture(token.children[0])
            else:
                content.append(paragraph(runs(token.children), style, listing))
            style = ""

    def named(name: str, title: str, paragraph_style: str, run_style: str, kind: str = "paragraph") -> str:
        based = '<w:basedOn w:val="Normal"/>' if kind == "paragraph" else ""
        spacing = f"<w:pPr>{paragraph_style}</w:pPr>" if kind == "paragraph" else ""
        return f'<w:style w:type="{kind}" w:styleId="{name}"><w:name w:val="{title}"/>{based}<w:qFormat/>{spacing}<w:rPr>{run_style}</w:rPr></w:style>'

    font = '<w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:cs="Calibri"/>'
    line = '="single" w:sz="4" w:space="0" w:color="D0D7DE"/>'
    styles = (f'{HEAD}<w:styles {NS}><w:docDefaults><w:rPrDefault><w:rPr>{font}<w:sz w:val="22"/><w:lang w:val="en-GB"/></w:rPr></w:rPrDefault></w:docDefaults>'
              '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:pPr><w:spacing w:after="140" w:line="276" w:lineRule="auto"/></w:pPr></w:style>'
              + named("Title", "Title", '<w:spacing w:after="80"/>', "<w:b/><w:sz w:val=\"52\"/>")
              + named("Heading1", "heading 1", '<w:keepNext/><w:spacing w:before="360" w:after="120"/><w:outlineLvl w:val="0"/>', '<w:b/><w:sz w:val="30"/>')
              + named("Caption", "caption", '<w:spacing w:after="180"/>', '<w:color w:val="57606A"/><w:sz w:val="18"/>')
              + named("Cell", "Table text", '<w:spacing w:before="40" w:after="40" w:line="252" w:lineRule="auto"/>', '<w:sz w:val="21"/>')
              + named("Hyperlink", "Hyperlink", "", '<w:color w:val="0B5CAD"/><w:u w:val="single"/>', "character")
              + '<w:style w:type="table" w:default="1" w:styleId="TableNormal"><w:name w:val="Normal Table"/><w:tblPr><w:tblCellMar><w:left w:w="60" w:type="dxa"/><w:right w:w="100" w:type="dxa"/></w:tblCellMar></w:tblPr></w:style>'
              + f'<w:style w:type="table" w:styleId="Lines"><w:name w:val="Lines"/><w:basedOn w:val="TableNormal"/><w:tblPr><w:tblBorders><w:bottom w:val{line}<w:insideH w:val{line}</w:tblBorders></w:tblPr></w:style></w:styles>')

    def level(number: int, kind: str, mark: str) -> str:
        return (f'<w:abstractNum w:abstractNumId="{number}"><w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="{kind}"/><w:lvlText w:val="{mark}"/>'
                '<w:pPr><w:spacing w:after="60"/><w:ind w:left="500" w:hanging="300"/></w:pPr></w:lvl></w:abstractNum>')

    numbering = (f'{HEAD}<w:numbering {NS}>' + level(0, "bullet", "•") + "".join(level(i, "decimal", "%1.") for i in range(1, lists + 1))
                 + "".join(f'<w:num w:numId="{i + 1}"><w:abstractNumId w:val="{i}"/></w:num>' for i in range(lists + 1)) + "</w:numbering>")
    document = (f'{HEAD}<w:document {NS}><w:body>{"".join(content)}<w:sectPr><w:pgSz w:w="11906" w:h="16838"/>'
                '<w:pgMar w:top="1020" w:right="1020" w:bottom="1134" w:left="1020" w:header="600" w:footer="600" w:gutter="0"/></w:sectPr></w:body></w:document>')
    package = {
        "[Content_Types].xml": f'{HEAD}<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                               '<Default Extension="png" ContentType="image/png"/>' + "".join(
            f'<Override PartName="/word/{part}.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.{kind}+xml"/>'
            for part, kind in (("document", "document.main"), ("styles", "styles"), ("numbering", "numbering"))) + "</Types>",
        "_rels/.rels": f'{HEAD}<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="{REL}/officeDocument" Target="word/document.xml"/></Relationships>',
        "word/_rels/document.xml.rels": f'{HEAD}<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="{REL}/styles" Target="styles.xml"/>'
                                        f'<Relationship Id="rId2" Type="{REL}/numbering" Target="numbering.xml"/>{"".join(relations)}</Relationships>',
        "word/document.xml": document, "word/styles.xml": styles, "word/numbering.xml": numbering,
    }
    with zipfile.ZipFile(OUT / "URDF2DT_User_Manual.docx", "w", zipfile.ZIP_DEFLATED) as archive:
        for name, value in package.items():
            archive.writestr(name, value)
        for file in media:
            archive.write(file, f"word/media/{file.name}")


if __name__ == "__main__":
    if "--screens" in sys.argv:
        screens()
    pdf(SOURCE, text(), "URDF2DT user manual", OUT / "URDF2DT_User_Manual.pdf")
    plan = ROOT / "docs/REBUILD_PLAN.md"
    pdf(plan, plan.read_text(encoding="utf-8"), "URDF2DT rebuild plan", plan.with_suffix(".pdf"))
    word()
    print("written:", *(p.name for p in sorted(OUT.glob("URDF2DT_User_Manual.*"))))
