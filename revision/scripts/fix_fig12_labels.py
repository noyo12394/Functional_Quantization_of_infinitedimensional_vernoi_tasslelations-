from io import BytesIO
from pathlib import Path

from pypdf import PdfReader, PdfWriter
from reportlab.pdfgen import canvas


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "revision" / "archive" / "fig12_exceedance_correlation_latest.pdf"
OUTPUT = ROOT / "paper" / "Final Figures" / "fig12_exceedance_correlation_labels_fixed.pdf"


def main() -> None:
    reader = PdfReader(str(SOURCE))
    page = reader.pages[0]
    width = float(page.mediabox.width)
    height = float(page.mediabox.height)

    buffer = BytesIO()
    overlay = canvas.Canvas(buffer, pagesize=(width, height))
    overlay.setFillColorRGB(1, 1, 1)
    overlay.rect(0, height - 17, width, 17, fill=1, stroke=0)
    overlay.setFillColorRGB(0, 0, 0)
    overlay.setFont("Helvetica", 9)
    centers = (141.5, 396.5, 651.5)
    labels = (
        "(a) Exceedance threshold = 0.2 g",
        "(b) Exceedance threshold = 0.4 g",
        "(c) Exceedance threshold = 0.6 g",
    )
    for x, label in zip(centers, labels):
        overlay.drawCentredString(x, height - 11.5, label)
    overlay.setFillColorRGB(1, 1, 1)
    overlay.rect(0, 243, width, 17, fill=1, stroke=0)
    overlay.setFillColorRGB(0, 0, 0)
    lower_labels = (
        "(d) Spatial correlation decay",
        "(e) Correlation error",
        "(f) Target covariance matrix",
    )
    for x, label in zip(centers, lower_labels):
        overlay.drawCentredString(x, 249, label)
    overlay.save()
    buffer.seek(0)

    page.merge_page(PdfReader(buffer).pages[0])
    writer = PdfWriter()
    writer.add_page(page)
    with OUTPUT.open("wb") as stream:
        writer.write(stream)


if __name__ == "__main__":
    main()
