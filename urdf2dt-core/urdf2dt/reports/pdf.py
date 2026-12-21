"""PDF rendering of report content with matplotlib (already in the lock). Text pages, A4, monospaced tables.

The PDF has no creation date and no random identifier, so the same content gives the same bytes.
"""

from __future__ import annotations

import io
import textwrap

from urdf2dt.reports.content import ReportContent, Section, Table
from urdf2dt.version import APP_VERSION

PAGE_W, PAGE_H = 8.27, 11.69  # A4 in inches
MARGIN_X, TOP, BOTTOM = 0.7, 0.6, 0.6
LINE_PT = 11.0  # line height in points
BODY_PT = 8.5
MONO_ADVANCE = 0.61  # width of one monospaced character, in em (DejaVu Sans Mono)
TEXT_PT = (PAGE_W - 2 * MARGIN_X) * 72  # width of the text block in points
WRAP = 96  # characters per line on the page


def render_pdf(content: ReportContent, generated_at: str) -> bytes:
    """PDF bytes. ``generated_at`` is printed on the first line, as HTML does."""
    # Imported here: matplotlib takes ~3 s to load and would delay app start for every user.
    from matplotlib.backends.backend_pdf import PdfPages
    from matplotlib.figure import Figure

    lines = _lines(content, generated_at)
    # Wide tables (many joints) shrink the body text so that no line runs past the page edge.
    longest = max(len(text) for _, text in lines)
    body_pt = min(BODY_PT, TEXT_PT / (longest * MONO_ADVANCE))
    buffer = io.BytesIO()
    metadata = {"Title": content.title, "Creator": f"URDF2DT {APP_VERSION}", "Producer": "matplotlib", "CreationDate": None}
    with PdfPages(buffer, metadata=metadata) as pdf:
        per_page = int((PAGE_H - TOP - BOTTOM) * 72 / LINE_PT)
        for start in range(0, len(lines), per_page):
            fig = Figure(figsize=(PAGE_W, PAGE_H))
            y = 1 - TOP / PAGE_H
            for style, text in lines[start:start + per_page]:
                if style == "h1":
                    fig.text(MARGIN_X / PAGE_W, y, text, size=15, weight="bold", va="top")
                elif style == "h2":
                    fig.text(MARGIN_X / PAGE_W, y, text, size=11, weight="bold", va="top")
                elif style == "h3":
                    fig.text(MARGIN_X / PAGE_W, y, text, size=9, weight="bold", va="top")
                elif style == "note":
                    fig.text(MARGIN_X / PAGE_W, y, text, size=BODY_PT - 0.5, color="#57606a", va="top")
                else:
                    fig.text(MARGIN_X / PAGE_W, y, text, size=body_pt, family="DejaVu Sans Mono", va="top")
                y -= LINE_PT / 72 / PAGE_H
            pdf.savefig(fig)
    return buffer.getvalue()


def _lines(content: ReportContent, generated_at: str) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = [("h1", content.title),
                                  ("note", f"Generated {generated_at} · content SHA-256 {content.digest}"), ("", "")]
    for section in content.sections:
        out += _section(section)
    return out


def _section(section: Section) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = [("h2", section.title)]
    width = max((len(label) for label, _ in section.items), default=0)
    for label, value in section.items:
        for i, chunk in enumerate(textwrap.wrap(value, WRAP - width - 4) or [""]):
            out.append(("", f"{label:<{width}}  {chunk}" if i == 0 else f"{'':<{width}}  {chunk}"))
    for table in section.tables:
        out += _table(table)
    out += [("note", line) for note in section.notes for line in textwrap.wrap(note, WRAP)]
    out.append(("", ""))
    return out


def _table(table: Table) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = [("h3", table.title)]
    cells = [list(table.headers)] + [list(row) for row in table.rows]
    widths = [max(len(row[c]) for row in cells) for c in range(len(table.headers))]
    for row in cells:
        out.append(("", "  ".join(cell.ljust(widths[c]) if c == 0 else cell.rjust(widths[c]) for c, cell in enumerate(row))))
    return out
