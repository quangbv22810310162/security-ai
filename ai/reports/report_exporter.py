import json
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from localization.vietnamese import (
    action_label,
    event_label,
    object_label,
    risk_label,
    status_label,
    translate_legacy_text
)
from reports.pdf_support import register_vietnamese_fonts, wrap_pdf_text


class ReportExporter:

    def export_pdf(self, report_row):
        report_id = report_row[0]
        report_json = report_row[5]

        data = json.loads(report_json)

        output_dir = Path(__file__).resolve().parents[2] / "exports"
        output_dir.mkdir(exist_ok=True)

        output_path = output_dir / f"incident_report_{report_id}.pdf"

        c = canvas.Canvas(str(output_path), pagesize=A4)
        width, height = A4
        regular_font, bold_font = register_vietnamese_fonts()

        y = height - 50

        def line(text, size=11, gap=18, bold=False):
            nonlocal y

            font_name = bold_font if bold else regular_font

            for wrapped_line in wrap_pdf_text(
                text,
                font_name,
                size,
                width - 100
            ):
                if y < 70:
                    c.showPage()
                    y = height - 50

                c.setFont(font_name, size)
                c.drawString(50, y, wrapped_line)
                y -= gap

        line("SECURITY AI - BÁO CÁO SỰ CỐ AN NINH", 18, 30, True)
        line(f"Mã báo cáo: {report_id}")
        line(f"Mức rủi ro tổng thể: {risk_label(data.get('overall_risk'))}")
        line(
            f"Tóm tắt: {translate_legacy_text(data.get('summary'))}"
        )
        line(
            "Khuyến nghị: "
            f"{translate_legacy_text(data.get('recommendation'))}",
            11,
            20
        )

        snapshot_path = data.get("snapshot_path")

        if snapshot_path and Path(snapshot_path).exists():
            line("ẢNH HIỆN TRƯỜNG", 14, 22, True)

            if y < 280:
                c.showPage()
                y = height - 50

            img_width = 420
            img_height = 240

            c.drawImage(
                snapshot_path,
                50,
                y - img_height,
                width=img_width,
                height=img_height,
                preserveAspectRatio=True,
                anchor="nw"
            )

            y -= img_height + 30

        line("ĐỐI TƯỢNG", 14, 24, True)
        for obj in data.get("objects", []):
            line(
                f"ID {obj.get('tracker_id')} | "
                f"{object_label(obj.get('object_type'))} | "
                f"{status_label(obj.get('status'))} | "
                f"rủi ro: {risk_label(obj.get('risk_level'))} | "
                f"thời lượng: {obj.get('duration')} giây"
            )

        line("SỰ KIỆN", 14, 24, True)
        for event in data.get("events", []):
            line(
                f"ID {event.get('tracker_id')} | "
                f"{event_label(event.get('event_type'))} | "
                f"{translate_legacy_text(event.get('message'))}"
            )

        line("RỦI RO", 14, 24, True)
        for risk in data.get("risks", []):
            line(
                f"ID {risk.get('tracker_id')} | "
                f"{risk_label(risk.get('risk_level'))} | "
                f"{translate_legacy_text(risk.get('reason'))} | "
                f"điểm: {risk.get('score')}"
            )

        line("QUYẾT ĐỊNH", 14, 24, True)
        for decision in data.get("decisions", []):
            line(
                f"ID {decision.get('tracker_id')} | "
                f"{action_label(decision.get('action'))} | "
                f"{translate_legacy_text(decision.get('reason'))}"
            )

        c.save()

        return output_path
