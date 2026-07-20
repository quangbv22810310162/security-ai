from pathlib import Path

from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont


FONT_CANDIDATES = (
    (
        Path("C:/Windows/Fonts/arial.ttf"),
        Path("C:/Windows/Fonts/arialbd.ttf")
    ),
    (
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")
    ),
    (
        Path("/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf"),
        Path("/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf")
    )
)


def register_vietnamese_fonts():
    for regular_path, bold_path in FONT_CANDIDATES:
        if not regular_path.exists():
            continue

        regular_name = "SecurityAI-Regular"
        bold_name = "SecurityAI-Bold"

        if regular_name not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(regular_name, str(regular_path)))

        if bold_path.exists():
            if bold_name not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont(bold_name, str(bold_path)))
        else:
            bold_name = regular_name

        return regular_name, bold_name

    return "Helvetica", "Helvetica-Bold"


def wrap_pdf_text(text, font_name, font_size, max_width):
    paragraphs = str(text or "").splitlines() or [""]
    lines = []

    for paragraph in paragraphs:
        words = paragraph.split()

        if not words:
            lines.append("")
            continue

        current = words[0]

        for word in words[1:]:
            candidate = f"{current} {word}"

            if pdfmetrics.stringWidth(
                candidate,
                font_name,
                font_size
            ) <= max_width:
                current = candidate
            else:
                lines.append(current)
                current = word

        lines.append(current)

    return lines
