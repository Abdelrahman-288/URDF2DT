"""Reproducible reports (plan phase 6): HTML and PDF of one pose of one robot, stored in SQLite.

``build_content`` is the single source of the numbers. ``render_html`` and ``render_pdf`` only lay
them out, and ``save_report`` keeps the bytes in a project file.
"""

from urdf2dt.reports.content import ReportContent, Section, Table, Versions, build_content, current_versions
from urdf2dt.reports.html import render_html
from urdf2dt.reports.pdf import render_pdf
from urdf2dt.reports.storage import save_report

__all__ = [
    "ReportContent",
    "Section",
    "Table",
    "Versions",
    "build_content",
    "current_versions",
    "render_html",
    "render_pdf",
    "save_report",
]
