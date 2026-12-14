"""Checklist PDF (v2).

Uses fpdf2 with HarfBuzz text shaping (uharfbuzz) and the bundled Noto Sans
Devanagari font so Hindi matras and conjuncts render correctly. ReportLab was
tried first but mis-orders the short-i matra (see DECISIONS.md).
"""
from __future__ import annotations

import logging
from datetime import date
from pathlib import Path
from typing import Any

from fpdf import FPDF

from app.services import text as T

log = logging.getLogger(__name__)
FONT_DIR = Path(__file__).resolve().parent.parent / "data" / "fonts"


class _PDF(FPDF):
    def __init__(self, footer_text: str, font: str) -> None:
        super().__init__(format="A4")
        self._footer_text = footer_text
        self._font = font

    def footer(self) -> None:
        self.set_y(-14)
        self.set_font(self._font, size=8)
        self.set_text_color(90, 90, 90)
        self.multi_cell(0, 4, self._footer_text, align="C", new_x="LMARGIN", new_y="NEXT")


def checklist_pdf(checklist: list[dict[str, Any]], cards: list[dict[str, Any]], lang: str) -> bytes:
    """Printable checklist: documents with tick boxes, then each scheme with its official link."""
    reg, bold = FONT_DIR / "NotoSansDevanagari-Regular.ttf", FONT_DIR / "NotoSansDevanagari-Bold.ttf"
    is_hi = T.L(lang) == "hi"
    font = "deva" if reg.exists() else "helvetica"
    pdf = _PDF(T.disclaimer(lang), font)
    if font == "deva":
        pdf.add_font("deva", "", str(reg))
        pdf.add_font("deva", "B", str(bold) if bold.exists() else str(reg))
        try:
            pdf.set_text_shaping(True)
        except Exception as exc:  # noqa: BLE001 - uharfbuzz missing: still render, unshaped
            log.warning("Text shaping unavailable (%s)", exc)
    pdf.set_auto_page_break(auto=True, margin=20)
    pdf.set_margins(16, 16, 16)
    pdf.add_page()
    lab = {
        "title": "सहाय — कागज़ों की सूची" if is_hi else "Sahay — Document checklist",
        "date": ("बनाई गई: " if is_hi else "Created: ") + date.today().isoformat(),
        "docs": "ज़रूरी कागज़" if is_hi else "Documents to collect",
        "needed": "इन योजनाओं के लिए: " if is_hi else "Needed for: ",
        "schemes": "आपकी योजनाएँ और आधिकारिक लिंक" if is_hi else "Your schemes and official links",
        "verified": "जाँच तिथि: " if is_hi else "Last verified: ",
    }
    pdf.set_font(font, "B", 18)
    pdf.multi_cell(0, 10, lab["title"], new_x="LMARGIN", new_y="NEXT")
    pdf.set_font(font, "", 9)
    pdf.set_text_color(80, 80, 80)
    pdf.multi_cell(0, 5, lab["date"], new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)
    pdf.set_text_color(0, 0, 0)
    pdf.set_font(font, "B", 13)
    pdf.multi_cell(0, 8, lab["docs"], new_x="LMARGIN", new_y="NEXT")
    width = pdf.w - pdf.l_margin - pdf.r_margin - 10
    for item in checklist:
        y = pdf.get_y()
        if y > pdf.h - 40:
            pdf.add_page()
            y = pdf.get_y()
        pdf.rect(pdf.l_margin, y + 1.5, 4.5, 4.5)
        pdf.set_x(pdf.l_margin + 10)
        pdf.set_font(font, "B", 11)
        pdf.multi_cell(width, 6, item["name"], new_x="LMARGIN", new_y="NEXT")
        if item.get("tip"):
            pdf.set_x(pdf.l_margin + 10)
            pdf.set_font(font, "", 9)
            pdf.multi_cell(width, 5, item["tip"], new_x="LMARGIN", new_y="NEXT")
        if item.get("schemes"):
            pdf.set_x(pdf.l_margin + 10)
            pdf.set_font(font, "", 8.5)
            pdf.set_text_color(85, 85, 85)
            pdf.multi_cell(width, 4.5, lab["needed"] + ", ".join(item["schemes"]), new_x="LMARGIN", new_y="NEXT")
            pdf.set_text_color(0, 0, 0)
        pdf.set_draw_color(210, 210, 210)
        pdf.line(pdf.l_margin, pdf.get_y() + 1.5, pdf.w - pdf.r_margin, pdf.get_y() + 1.5)
        pdf.set_draw_color(0, 0, 0)
        pdf.ln(4)
    if cards:
        pdf.ln(2)
        pdf.set_font(font, "B", 13)
        pdf.multi_cell(0, 8, lab["schemes"], new_x="LMARGIN", new_y="NEXT")
        for c in cards:
            pdf.set_font(font, "B", 10.5)
            pdf.multi_cell(0, 5.5, f"{c['name']} — {c.get('benefit', '')}", new_x="LMARGIN", new_y="NEXT")
            pdf.set_font(font, "", 8.5)
            pdf.set_text_color(40, 70, 160)
            pdf.multi_cell(0, 4.5, c["apply_url"], link=c["apply_url"], new_x="LMARGIN", new_y="NEXT")
            pdf.set_text_color(85, 85, 85)
            pdf.multi_cell(0, 4.5, lab["verified"] + c.get("last_verified", ""), new_x="LMARGIN", new_y="NEXT")
            pdf.set_text_color(0, 0, 0)
            pdf.ln(2)
    return bytes(pdf.output())
