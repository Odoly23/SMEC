"""Write a Report to a PDF or an Excel file."""

import datetime
from pathlib import Path

from django.conf import settings
from django.utils import timezone
from django.utils.translation import gettext as _
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .catalog import format_value

FONT_DIR = Path(__file__).resolve().parent / "fonts"
BRAND = colors.HexColor("#a4041c")  # the logo red used in the navbar
ZEBRA = colors.HexColor("#f5f5f5")
EXCEL_BRAND = "A4041C"


def _register_fonts():
    # DejaVu covers Tetun, Portuguese and Indonesian letters; the core PDF fonts do not cover all of them.
    if "DejaVuSans" not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont("DejaVuSans", str(FONT_DIR / "DejaVuSans.ttf")))
        pdfmetrics.registerFont(TTFont("DejaVuSans-Bold", str(FONT_DIR / "DejaVuSans-Bold.ttf")))


def render_pdf(report, path):
    _register_fonts()
    styles = {
        "title": ParagraphStyle("title", fontName="DejaVuSans-Bold", fontSize=15, leading=19, spaceAfter=2),
        "sub": ParagraphStyle("sub", fontName="DejaVuSans", fontSize=9, leading=12, textColor=colors.HexColor("#555555")),
        "cell": ParagraphStyle("cell", fontName="DejaVuSans", fontSize=7.5, leading=9.5),
        "head": ParagraphStyle("head", fontName="DejaVuSans-Bold", fontSize=7.5, leading=9.5, textColor=colors.white),
        "sum": ParagraphStyle("sum", fontName="DejaVuSans-Bold", fontSize=9, leading=12),
    }
    from xml.sax.saxutils import escape

    def para(text, style):
        return Paragraph(escape(str(text)), styles[style])

    generated = timezone.localtime(timezone.now()).strftime("%Y-%m-%d %H:%M")
    organization = settings.ORGANIZATION["name"]
    footer_text = f"{organization} · {_('Generated')}: {generated}"

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("DejaVuSans", 7.5)
        canvas.setFillColor(colors.HexColor("#555555"))
        canvas.drawString(doc.leftMargin, 8 * mm, footer_text)
        canvas.drawRightString(doc.pagesize[0] - doc.rightMargin, 8 * mm, _("Page %(number)d") % {"number": doc.page})
        canvas.restoreState()

    page = landscape(A4)
    doc = SimpleDocTemplate(
        str(path), pagesize=page, leftMargin=14 * mm, rightMargin=14 * mm, topMargin=14 * mm, bottomMargin=16 * mm,
        title=report.title, author="SMEC",
    )
    story = [para(report.title, "title"), para(report.subtitle, "sub"), Spacer(1, 5 * mm)]

    data = [[para(h, "head") for h in report.headers]]
    for row in report.rows:
        data.append([para(format_value(value), "cell") for value in row])
    if len(data) == 1:
        data.append([para(_("No data for this period."), "cell")] + [""] * (len(report.headers) - 1))
    width = page[0] - doc.leftMargin - doc.rightMargin
    table = Table(data, colWidths=[width / len(report.headers)] * len(report.headers), repeatRows=1)
    style = [
        ("BACKGROUND", (0, 0), (-1, 0), BRAND),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#cccccc")),
        ("TOPPADDING", (0, 0), (-1, -1), 2.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
    ]
    for index in range(1, len(data)):
        if index % 2 == 0:
            style.append(("BACKGROUND", (0, index), (-1, index), ZEBRA))
    table.setStyle(TableStyle(style))
    story.append(table)

    if report.summary:
        story.append(Spacer(1, 6 * mm))
        summary_rows = [[para(label, "sum"), para(format_value(value), "sum")] for label, value in report.summary]
        summary = Table(summary_rows, colWidths=[60 * mm, 40 * mm], hAlign="LEFT")
        summary.setStyle(TableStyle([("LINEBELOW", (0, -1), (-1, -1), 0.5, BRAND)]))
        story.append(summary)

    doc.build(story, onFirstPage=footer, onLaterPages=footer)


def render_xlsx(report, path):
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = report.sheet[:31]  # Excel allows at most 31 characters in a sheet name
    workbook.properties.creator = "SMEC"
    workbook.properties.title = report.title

    sheet["A1"] = report.title
    sheet["A1"].font = Font(bold=True, size=14)
    sheet["A2"] = report.subtitle
    sheet["A2"].font = Font(italic=True, color="555555")

    header_row = 4
    header_fill = PatternFill("solid", fgColor=EXCEL_BRAND)
    for column, header in enumerate(report.headers, start=1):
        cell = sheet.cell(row=header_row, column=column, value=header)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = header_fill
        cell.alignment = Alignment(vertical="center", wrap_text=True)

    for row_index, row in enumerate(report.rows, start=header_row + 1):
        for column, value in enumerate(row, start=1):
            cell = sheet.cell(row=row_index, column=column, value=value)
            if isinstance(value, datetime.datetime):
                cell.number_format = "yyyy-mm-dd hh:mm"
            elif isinstance(value, float):
                cell.number_format = "#,##0.00"

    last_data_row = header_row + len(report.rows)
    for column, header in enumerate(report.headers, start=1):
        longest = max([len(str(header))] + [len(str(r[column - 1] or "")) for r in report.rows[:500]])
        sheet.column_dimensions[get_column_letter(column)].width = min(max(12, longest + 2), 45)
    sheet.freeze_panes = f"A{header_row + 1}"
    sheet.auto_filter.ref = f"A{header_row}:{get_column_letter(len(report.headers))}{max(last_data_row, header_row)}"

    summary_row = last_data_row + 2
    for offset, (label, value) in enumerate(report.summary):
        sheet.cell(row=summary_row + offset, column=1, value=label).font = Font(bold=True)
        value_cell = sheet.cell(row=summary_row + offset, column=2, value=value)
        if isinstance(value, float):
            value_cell.number_format = "#,##0.00"
    workbook.save(path)
