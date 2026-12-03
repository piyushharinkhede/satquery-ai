import base64
from io import BytesIO
from pathlib import Path
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.utils import ImageReader, simpleSplit
from reportlab.pdfgen import canvas
from PIL import Image

from .imaging import load_image


def create_report(filename: str, image_path: Path, result: dict[str, Any]) -> bytes:
    output = BytesIO()
    pdf = canvas.Canvas(output, pagesize=letter)
    page_width, page_height = letter
    pdf.setTitle(f"SatQuery AI report - {filename}")
    pdf.setFont("Helvetica-Bold", 20)
    pdf.drawString(48, page_height - 54, "SatQuery AI Analysis Report")
    pdf.setFont("Helvetica", 10)
    pdf.setFillColor(colors.HexColor("#5b6472"))
    pdf.drawString(48, page_height - 72, f"Source image: {filename}")
    pdf.drawString(48, page_height - 87, f"Analysis ID: {result.get('id', 'unknown')}")

    if image_path.exists():
        image, _ = load_image(image_path)
        image_buffer = BytesIO()
        Image.fromarray(image).save(image_buffer, format="PNG")
        image_buffer.seek(0)
        pdf.drawImage(
            ImageReader(image_buffer),
            48,
            page_height - 335,
            width=320,
            height=230,
            preserveAspectRatio=True,
            anchor="c",
            mask="auto",
        )

    segmentation = result.get("segmentation", {})
    mask_base64 = segmentation.get("mask_base64")
    if segmentation.get("available") and mask_base64:
        mask_buffer = BytesIO(base64.b64decode(mask_base64))
        pdf.setFont("Helvetica-Bold", 8)
        pdf.setFillColor(colors.HexColor("#5b6472"))
        pdf.drawString(390, page_height - 112, "SEGMENTATION MASK")
        pdf.drawImage(
            ImageReader(mask_buffer),
            390,
            page_height - 235,
            width=165,
            height=112,
            preserveAspectRatio=True,
            anchor="c",
            mask="auto",
        )

    y = page_height - 365
    metadata = result.get("metadata", {})
    pdf.setFillColor(colors.black)
    pdf.setFont("Helvetica-Bold", 12)
    pdf.drawString(48, y, "Image metadata")
    y -= 18
    pdf.setFont("Helvetica", 10)
    _line(pdf, f"Dimensions: {metadata.get('width', '?')} × {metadata.get('height', '?')}", y)
    y -= 15
    if metadata.get("crs"):
        _line(pdf, f"Coordinate reference system: {metadata['crs']}", y)
        y -= 15

    y -= 8
    pdf.setFont("Helvetica-Bold", 12)
    pdf.drawString(48, y, "Analysis findings")
    y -= 20
    pdf.setFont("Helvetica", 10)
    detection = result.get("detection", {})
    if detection.get("available"):
        _line(pdf, f"Object detections: {sum(detection.get('counts', {}).values())}", y)
        y -= 16
        for label, count in detection.get("counts", {}).items():
            _line(pdf, f"  {label}: {count}", y)
            y -= 14
    else:
        _line(pdf, f"Object detection unavailable: {detection.get('error', 'not run')}", y)
        y -= 16

    if segmentation.get("available"):
        y -= 4
        pdf.setFont("Helvetica-Bold", 11)
        pdf.drawString(48, y, "Estimated land-cover distribution")
        y -= 18
        for category, values in segmentation.get("distribution", {}).items():
            percentage = values["percentage"]
            _line(pdf, f"{category}: {percentage:.2f}%", y)
            _draw_bar(pdf, 205, y - 2, 240, 8, percentage / 100)
            y -= 16
    else:
        _line(pdf, f"Segmentation unavailable: {segmentation.get('error', 'not run')}", y)
        y -= 18

    change = result.get("change")
    if change:
        y -= 4
        pdf.setFont("Helvetica-Bold", 11)
        pdf.drawString(48, y, "Change analysis")
        y -= 17
        _line(pdf, f"Changed pixels: {change.get('change_percentage', 0):.2f}%", y)
        y -= 15
        _line(pdf, change.get("warning", ""), y)
        y -= 15

    summary_lines = _build_evidence_summary(detection, segmentation, change)
    if y < 100:
        pdf.showPage()
        y = page_height - 55
    y -= 5
    pdf.setFillColor(colors.black)
    pdf.setFont("Helvetica-Bold", 12)
    pdf.drawString(48, y, "Evidence summary")
    y -= 17
    for text in summary_lines:
        for line in simpleSplit(text, "Helvetica", 9, page_width - 96):
            if y < 55:
                pdf.showPage()
                y = page_height - 55
            _line(pdf, line, y, font_size=9)
            y -= 12
    pdf.setFillColor(colors.HexColor("#596579"))
    pdf.setFont("Helvetica-Oblique", 8)
    pdf.drawString(48, 28, "Estimates depend on the selected model and input imagery; review model limitations before operational use.")
    pdf.save()
    return output.getvalue()


def _build_evidence_summary(
    detection: dict[str, Any],
    segmentation: dict[str, Any],
    change: dict[str, Any] | None,
) -> list[str]:
    lines = []
    if detection.get("available"):
        counts = detection.get("counts", {})
        detected = ", ".join(f"{count} {label}" for label, count in counts.items())
        lines.append(f"The detector returned {detected or 'no objects above its threshold'}.")
    else:
        lines.append("Object detector output was unavailable.")
    if segmentation.get("available"):
        ranked = sorted(
            segmentation.get("distribution", {}).items(),
            key=lambda item: item[1]["percentage"],
            reverse=True,
        )[:3]
        classes = ", ".join(f"{name} {values['percentage']:.2f}%" for name, values in ranked)
        lines.append(f"Mapped land-cover estimates: {classes or 'no mapped categories'}.")
    else:
        lines.append("Semantic segmentation output was unavailable.")
    if change:
        lines.append(
            f"Pixel differencing marked {change.get('change_percentage', 0):.2f}% of the comparison as changed."
        )
        semantic = change.get("semantic_change", {})
        if semantic.get("available") and semantic.get("category_changes"):
            deltas = ", ".join(
                f"{item['category']} {item['change_percentage_points']:+.2f} pp"
                for item in semantic["category_changes"]
            )
            lines.append(f"Segmentation category-area estimates changed: {deltas}.")
    return lines or ["No model output was available for this report."]


def _line(pdf: canvas.Canvas, text: str, y: float, font_size: int = 10) -> None:
    pdf.setFillColor(colors.black)
    pdf.setFont("Helvetica", font_size)
    pdf.drawString(48, y, text[:150])


def _draw_bar(pdf: canvas.Canvas, x: float, y: float, width: float, height: float, fraction: float) -> None:
    pdf.setFillColor(colors.HexColor("#e9edf3"))
    pdf.rect(x, y, width, height, stroke=0, fill=1)
    pdf.setFillColor(colors.HexColor("#2583d8"))
    pdf.rect(x, y, width * max(0, min(1, fraction)), height, stroke=0, fill=1)
