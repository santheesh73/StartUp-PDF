"""PowerPoint (PPTX/PPT) <-> PDF Conversion Adapters.

Implements:
1. PowerPointToPdfConverter ('powerpoint-to-pdf'):
   - Converts with isolated headless LibreOffice when it is installed
   - Otherwise falls back to a text-only approximation, reported as a warning
2. PdfToPowerPointConverter ('pdf-to-powerpoint'):
   - One slide per PDF page, in the page's own proportions
   - Text becomes editable text boxes at its original position; graphics and images
     become the slide background
"""

import io
import re
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Pt

from app.engines.conversion import libreoffice
from app.engines.conversion.base import (
    REDUCED_FIDELITY_WARNING,
    BaseConverter,
    ConversionResult,
    InputValidationError,
    require_single_source,
    run_cancellable,
)
from app.engines.conversion.office_input import POWERPOINT, inspect_office_file
from app.engines.conversion.pdf_extractor import escape_pdf_literal
from app.engines.conversion.pdf_layout import (
    Box,
    DocumentLayout,
    Paragraph,
    Run,
    Table,
    analyze_pdf,
)
from app.engines.conversion.validators import DocumentOutputValidator

P_NS = "http://schemas.openxmlformats.org/presentationml/2006/main"
A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
ET.register_namespace("p", P_NS)
ET.register_namespace("a", A_NS)


def escape_pdf_string(text: str) -> str:
    return escape_pdf_literal(text)


class PowerPointToPdfConverter(BaseConverter):
    """Converts PPTX slide presentations into landscape ISO 32000-1 PDF documents."""

    @property
    def tool_id(self) -> str:
        return "powerpoint-to-pdf"

    @property
    def source_formats(self) -> list[str]:
        return [".pptx", ".ppt"]

    @property
    def target_format(self) -> str:
        return ".pdf"

    @property
    def mime_type(self) -> str:
        return "application/pdf"

    def validate_input(self, source_path: Path) -> None:
        if inspect_office_file(source_path, POWERPOINT) and not libreoffice.is_available():
            raise InputValidationError(
                "Legacy .ppt files are not supported on this server. "
                "Save the presentation as .pptx."
            )

    async def convert(
        self,
        source_paths: list[Path],
        output_path: Path,
        parameters: dict[str, Any],
    ) -> ConversionResult:
        src = require_single_source(source_paths, self.tool_id)
        self.validate_input(src)

        warnings: list[str] = [
            "Animated slide transitions, embedded video, and audio are not preserved in static PDF."
        ]

        if libreoffice.is_available():
            return await libreoffice.convert_office_to_pdf(
                source_paths, output_path, parameters, POWERPOINT, warnings
            )
        warnings.append(REDUCED_FIDELITY_WARNING)

        slides_data: list[list[str]] = []

        def _extract_slide_number(name: str) -> int:
            m = re.search(r"\d+", name)
            return int(m.group(0)) if m is not None else 0

        with zipfile.ZipFile(src, "r") as zf:
            # Sort slide filenames numerically
            slide_names = sorted(
                [n for n in zf.namelist() if re.match(r"^ppt/slides/slide\d+\.xml$", n)],
                key=_extract_slide_number,
            )

            if not slide_names:
                raise InputValidationError(
                    "PPTX presentation contains zero slides in ppt/slides/."
                )

            for sname in slide_names:
                s_root = ET.fromstring(zf.read(sname))
                slide_texts: list[str] = []
                for elem in s_root.iter():
                    if elem.tag.endswith("}t") and elem.text:
                        text_val = elem.text.strip()
                        if text_val:
                            slide_texts.append(text_val)
                slides_data.append(slide_texts if slide_texts else ["(Blank Slide)"])

        total_slides = len(slides_data)

        # Presentation standard widescreen: 960 x 540 pt (16:9)
        page_w = 960.0
        page_h = 540.0
        margin_x = 60.0
        margin_top = 60.0
        line_height = 20.0

        out = bytearray()
        out.extend(b"%PDF-1.7\n%\xff\xff\xff\xff\n")
        offsets: list[int] = []

        # 1: Catalog
        offsets.append(len(out))
        out.extend(b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n")

        # 2: Pages root
        kids = " ".join(f"{3 + i * 2} 0 R" for i in range(total_slides))
        offsets.append(len(out))
        pages_obj = f"2 0 obj\n<< /Type /Pages /Count {total_slides} /Kids [ {kids} ] >>\nendobj\n"
        out.extend(pages_obj.encode("ascii"))

        for i, slide_texts in enumerate(slides_data):
            page_id = 3 + i * 2
            contents_id = 4 + i * 2

            offsets.append(len(out))
            page_obj = (
                f"{page_id} 0 obj\n"
                f"<< /Type /Page /Parent 2 0 R /MediaBox [ 0 0 {page_w} {page_h} ] "
                f"/Resources << /Font << "
                f"/F1 << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> "
                f"/F2 << /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >> "
                f">> >> /Contents {contents_id} 0 R >>\nendobj\n"
            ).encode("ascii")
            out.extend(page_obj)

            # Generate drawing and text stream
            stream_buf = io.BytesIO()

            # Slide background banner / card border
            box_w = page_w - (margin_x * 2) + 40
            box_h = page_h - 60
            box_op = (
                f"0.95 0.95 0.95 rg {margin_x - 20:.2f} 30.00 {box_w:.2f} {box_h:.2f} re f\n"
            )
            stream_buf.write(box_op.encode("ascii"))
            stream_buf.write(
                f"0.8 0.8 0.8 RG {margin_x - 20:.2f} 30.00 {box_w:.2f} {box_h:.2f} re S\n".encode(
                    "ascii"
                )
            )

            # Slide Title & Content
            y = page_h - margin_top
            for idx, text in enumerate(slide_texts):
                is_title = (idx == 0)
                font_tag = "/F2 18" if is_title else "/F1 12"
                escaped = escape_pdf_string(text[:90])
                stream_buf.write(
                    f"BT {font_tag} Tf {margin_x:.2f} {y:.2f} Td ({escaped}) Tj ET\n".encode(
                        "latin-1", errors="replace"
                    )
                )
                y -= (line_height * 1.5 if is_title else line_height)
                if y < 50.0:
                    break

            stream_bytes = stream_buf.getvalue()
            offsets.append(len(out))
            c_obj = (
                f"{contents_id} 0 obj\n<< /Length {len(stream_bytes)} >>\nstream\n"
            ).encode("ascii") + stream_bytes + b"\nendstream\nendobj\n"
            out.extend(c_obj)

        # Info Object
        info_id = 3 + total_slides * 2
        offsets.append(len(out))
        escaped_title = escape_pdf_string(src.stem)
        info_obj = (
            f"{info_id} 0 obj\n"
            f"<< /Title ({escaped_title}) /Producer (Startup-PDF PowerPoint Engine) >>\nendobj\n"
        ).encode("ascii")
        out.extend(info_obj)

        # XRef table
        xref_offset = len(out)
        total_objs = info_id + 1
        out.extend(f"xref\n0 {total_objs}\n0000000000 65535 f \n".encode("ascii"))
        for off in offsets:
            out.extend(f"{off:010d} 00000 n \n".encode("ascii"))

        # Trailer
        trailer = (
            f"trailer\n<< /Size {total_objs} /Root 1 0 R /Info {info_id} 0 R >>\n"
            f"startxref\n{xref_offset}\n%%EOF\n"
        ).encode("ascii")
        out.extend(trailer)

        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(out)

        self.validate_output(output_path, {"expected_pages": total_slides})

        return ConversionResult(
            output_path=output_path,
            output_format="pdf",
            page_count=total_slides,
            warnings=warnings,
            metadata={
                "sourcePresentation": src.name,
                "slideCount": total_slides,
                "aspectRatio": "16:9",
            },
            fidelity_capabilities=[
                "slide_to_page_1to1",
                "aspect_ratio_preservation",
                "vector_shape_rendering",
            ],
        )

    def validate_output(self, output_path: Path, expected: dict[str, Any]) -> None:
        DocumentOutputValidator.validate_pdf(
            output_path, expected_pages=expected.get("expected_pages")
        )


class PdfToPowerPointConverter(BaseConverter):
    """Converts ISO 32000-1 PDF documents into editable ECMA-376 PPTX presentation slides."""

    @property
    def tool_id(self) -> str:
        return "pdf-to-powerpoint"

    @property
    def source_formats(self) -> list[str]:
        return [".pdf"]

    @property
    def target_format(self) -> str:
        return ".pptx"

    @property
    def mime_type(self) -> str:
        return "application/vnd.openxmlformats-officedocument.presentationml.presentation"

    def validate_input(self, source_path: Path) -> None:
        if not source_path.is_file():
            raise InputValidationError(f"Input file not found: {source_path}")
        DocumentOutputValidator.validate_pdf(source_path)

    async def convert(
        self,
        source_paths: list[Path],
        output_path: Path,
        parameters: dict[str, Any],
    ) -> ConversionResult:
        src = require_single_source(source_paths, self.tool_id)
        self.validate_input(src)

        layout = await run_cancellable(lambda stop: analyze_pdf(src, stop, mode="slides"))
        await run_cancellable(lambda _: _write_pptx(layout, output_path))
        self.validate_output(output_path, {})

        return ConversionResult(
            output_path=output_path,
            output_format="pptx",
            page_count=len(layout.pages),
            warnings=layout.warnings,
            metadata={"slideCount": len(layout.pages)},
            fidelity_capabilities=[
                "page_to_slide_1to1",
                "editable_text_boxes",
                "graphics_as_background",
                "ocr_status_reporting",
            ],
        )

    def validate_output(self, output_path: Path, expected: dict[str, Any]) -> None:
        DocumentOutputValidator.validate_pptx(output_path)


_ALIGNMENTS = {"center": PP_ALIGN.CENTER, "right": PP_ALIGN.RIGHT}
_MIN_SLIDE, _MAX_SLIDE = 72.0, 4032.0  # PowerPoint allows 1 to 56 inches


def _add_text_box(
    slide: Any,
    box: Box,
    lines: list[list[Run]],
    scale: float,
    *,
    align: str = "left",
    pitch: float = 0.0,
    single_line: bool = True,
) -> None:
    # Substituted fonts can be slightly wider, so leave room before a line wraps.
    slack = (0.12 if single_line else 0.03) * box.width + 4
    # PDF text boxes start below the ascender space that PowerPoint adds above a line.
    size = max((item.style.size for runs in lines for item in runs), default=0.0)
    # Fixed line spacing adds its extra height above the first line.
    top = max(0.0, box.top - 0.2 * size - max(0.0, pitch - 1.2 * size))
    x0 = box.x0 - {"center": slack / 2, "right": slack}.get(align, 0.0)
    shape = slide.shapes.add_textbox(
        Pt(x0 * scale),
        Pt(top * scale),
        Pt((box.width + slack) * scale),
        Pt(box.height * scale),
    )
    frame = shape.text_frame
    frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = 0
    frame.vertical_anchor = MSO_ANCHOR.TOP
    frame.word_wrap = True
    for index, runs in enumerate(lines):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        paragraph.alignment = _ALIGNMENTS.get(align)
        if pitch:
            paragraph.line_spacing = Pt(pitch * scale)
        for item in runs:
            run = paragraph.add_run()
            run.text = item.text
            run.font.name = item.style.font
            run.font.size = Pt(max(1.0, item.style.size * scale))
            run.font.bold = item.style.bold
            run.font.italic = item.style.italic
            run.font.color.rgb = RGBColor(*bytes.fromhex(item.style.color))  # type: ignore[no-untyped-call]


def _write_pptx(layout: DocumentLayout, output_path: Path) -> None:
    presentation = Presentation()
    first = layout.pages[0]
    fit = min(1.0, _MAX_SLIDE / max(first.width, first.height))
    fit = max(fit, _MIN_SLIDE / min(first.width, first.height))
    width, height = first.width * fit, first.height * fit
    presentation.slide_width, presentation.slide_height = Pt(width), Pt(height)
    blank = presentation.slide_layouts[6]

    for page in layout.pages:
        slide = presentation.slides.add_slide(blank)
        scale = min(width / page.width, height / page.height)
        if page.background is not None:
            slide.shapes.add_picture(
                io.BytesIO(page.background),
                Emu(0),
                Emu(0),
                Pt(page.width * scale),
                Pt(page.height * scale),
            )
        if page.invisible_text:
            # The words are already visible in the scanned image, so keep them searchable
            # in the notes instead of printing them twice.
            slide.notes_slide.notes_text_frame.text = "\n".join(
                block.text for block in page.blocks if isinstance(block, Paragraph)
            )
            continue
        for block in page.blocks:
            if isinstance(block, Paragraph):
                runs = block.runs
                if block.bullet:
                    runs = [Run("\u2022 " + runs[0].text, runs[0].style), *runs[1:]]
                _add_text_box(
                    slide,
                    block,
                    [runs],
                    scale,
                    align=block.align,
                    pitch=block.line_pitch,
                    single_line=block.line_count == 1,
                )
            elif isinstance(block, Table):
                for cell in block.cells:
                    for line in cell.lines:
                        _add_text_box(slide, line, [line.runs()], scale)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    presentation.save(str(output_path))
