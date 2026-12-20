"""HTML rendering of report content. Self-contained (no scripts, no external files)."""

from __future__ import annotations

from html import escape

from urdf2dt.reports.content import ReportContent, Section, Table

_STYLE = """
body { font: 14px/1.45 "Segoe UI", system-ui, sans-serif; color: #1b1f24; margin: 2rem auto; max-width: 56rem; padding: 0 1rem; }
h1 { font-size: 1.6rem; margin-bottom: .2rem; }
h2 { font-size: 1.1rem; border-bottom: 1px solid #d0d7de; padding-bottom: .2rem; margin-top: 1.8rem; }
h3 { font-size: .95rem; margin: 1rem 0 .3rem; }
.meta, .note { color: #57606a; font-size: .85rem; }
dl { display: grid; grid-template-columns: max-content 1fr; gap: .2rem 1rem; margin: .4rem 0; }
dt { color: #57606a; }
dd { margin: 0; font-family: Consolas, monospace; }
table { border-collapse: collapse; margin: .3rem 0; font-family: Consolas, monospace; font-size: .85rem; }
th, td { border: 1px solid #d0d7de; padding: .2rem .5rem; text-align: right; }
th:first-child, td:first-child { text-align: left; }
"""


def render_html(content: ReportContent, generated_at: str) -> str:
    """A complete HTML document. ``generated_at`` is the only value that is not part of the content."""
    parts = [
        "<!DOCTYPE html>",
        '<html lang="en"><head><meta charset="utf-8">',
        f"<title>{escape(content.title)}</title>",
        f"<style>{_STYLE}</style></head><body>",
        f"<h1>{escape(content.title)}</h1>",
        f'<p class="meta">Generated {escape(generated_at)} · content SHA-256 <code>{escape(content.digest)}</code></p>',
    ]
    parts += [_section(section) for section in content.sections]
    parts.append("</body></html>")
    return "\n".join(parts) + "\n"


def _section(section: Section) -> str:
    out = [f"<section><h2>{escape(section.title)}</h2>"]
    if section.items:
        out.append("<dl>")
        out += [f"<dt>{escape(label)}</dt><dd>{escape(value)}</dd>" for label, value in section.items]
        out.append("</dl>")
    out += [_table(table) for table in section.tables]
    out += [f'<p class="note">{escape(note)}</p>' for note in section.notes]
    out.append("</section>")
    return "\n".join(out)


def _table(table: Table) -> str:
    head = "".join(f"<th>{escape(h)}</th>" for h in table.headers)
    body = "".join("<tr>" + "".join(f"<td>{escape(c)}</td>" for c in row) + "</tr>" for row in table.rows)
    return f"<h3>{escape(table.title)}</h3><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"
