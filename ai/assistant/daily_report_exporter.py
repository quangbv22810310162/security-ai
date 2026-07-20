from pathlib import Path
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
import time

from reports.pdf_support import register_vietnamese_fonts, wrap_pdf_text


class DailyReportExporter:

    def export_pdf(self, report_text):
        output_dir = Path(__file__).resolve().parents[2] / "exports"
        output_dir.mkdir(exist_ok=True)

        filename = f"daily_report_{int(time.time())}.pdf"
        output_path = output_dir / filename

        c = canvas.Canvas(str(output_path), pagesize=A4)
        width, height = A4
        regular_font, bold_font = register_vietnamese_fonts()

        y = height - 50

        c.setFont(bold_font, 18)
        c.drawString(50, y, "SECURITY AI - BÁO CÁO AN NINH HẰNG NGÀY")
        y -= 35

        for line in report_text.split("\n"):
            for wrapped_line in wrap_pdf_text(
                line,
                regular_font,
                11,
                width - 100
            ):
                if y < 60:
                    c.showPage()
                    y = height - 50

                c.setFont(regular_font, 11)
                c.drawString(50, y, wrapped_line)
                y -= 18

        c.save()

        return output_path
