from pathlib import Path
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
import time


class DailyReportExporter:

    def export_pdf(self, report_text):
        output_dir = Path(__file__).resolve().parents[2] / "exports"
        output_dir.mkdir(exist_ok=True)

        filename = f"daily_report_{int(time.time())}.pdf"
        output_path = output_dir / filename

        c = canvas.Canvas(str(output_path), pagesize=A4)
        width, height = A4

        y = height - 50

        c.setFont("Helvetica-Bold", 18)
        c.drawString(50, y, "Security AI - Daily Report")
        y -= 35

        c.setFont("Helvetica", 11)

        for line in report_text.split("\n"):
            if y < 60:
                c.showPage()
                y = height - 50
                c.setFont("Helvetica", 11)

            c.drawString(50, y, line[:110])
            y -= 18

        c.save()

        return output_path