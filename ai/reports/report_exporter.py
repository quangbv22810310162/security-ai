import json
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas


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

        y = height - 50

        def line(text, size=11, gap=18):
            nonlocal y

            if y < 70:
                c.showPage()
                y = height - 50

            c.setFont("Helvetica", size)
            c.drawString(50, y, str(text)[:115])
            y -= gap

        line("Security AI - Incident Report", 18, 30)
        line(f"Report ID: {report_id}")
        line(f"Overall Risk: {data.get('overall_risk')}")
        line(f"Summary: {data.get('summary')}")
        line(f"Recommendation: {data.get('recommendation')}", 11, 28)

        snapshot_path = data.get("snapshot_path")

        if snapshot_path and Path(snapshot_path).exists():
            line("Camera Snapshot", 14, 22)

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

        line("Objects", 14, 24)
        for obj in data.get("objects", []):
            line(
                f"ID {obj.get('tracker_id')} | "
                f"{obj.get('object_type')} | "
                f"{obj.get('status')} | "
                f"risk: {obj.get('risk_level')} | "
                f"duration: {obj.get('duration')}s"
            )

        line("Events", 14, 24)
        for event in data.get("events", []):
            line(
                f"ID {event.get('tracker_id')} | "
                f"{event.get('event_type')} | "
                f"{event.get('message')}"
            )

        line("Risks", 14, 24)
        for risk in data.get("risks", []):
            line(
                f"ID {risk.get('tracker_id')} | "
                f"{risk.get('risk_level')} | "
                f"{risk.get('reason')} | "
                f"score: {risk.get('score')}"
            )

        line("Decisions", 14, 24)
        for decision in data.get("decisions", []):
            line(
                f"ID {decision.get('tracker_id')} | "
                f"{decision.get('action')} | "
                f"{decision.get('reason')}"
            )

        c.save()

        return output_path