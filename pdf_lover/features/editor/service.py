"""Render editable-session overlays into a new PDF without rasterizing its pages."""
from dataclasses import dataclass
import html
from pathlib import Path
import re
import tempfile

import pymupdf

from pdf_lover.core.cancellation import checkpoint
from pdf_lover.core.document import DocumentError, DocumentInfo, signature
from pdf_lover.core.pdf_output import PageOutput, PagePlan, publication_error, publish_staged, validate_targets
from pdf_lover.features.watermark.service import FONT_DIR, ImageInfo, inspect_image

MAX_OBJECTS = 512
MAX_PAGE_OBJECTS = 48
MAX_POINTS = 1024
MAX_TEXT = 160
MAX_PLACED_PIXELS = 24_000_000
MAX_PLACED_BYTES = 40 * 1024 * 1024
STROKES = ('pen', 'highlight')
KINDS = (*STROKES, 'box', 'fill', 'text', 'image')


@dataclass(frozen=True)
class Overlay:
    """Points use fractions of the displayed, rotated page, from the top left."""
    kind: str
    points: tuple
    color: str = '#1741bf'
    width: float = 3
    text: str = ''
    image: ImageInfo | None = None

    @property
    def bounds(self):
        xs, ys = zip(*self.points)
        return min(xs), min(ys), max(xs), max(ys)

    def validate(self):
        if (self.kind not in KINDS or not re.fullmatch(r'#[0-9a-fA-F]{6}', self.color)
                or not 1 <= self.width <= 32 or not 1 <= len(self.points) <= MAX_POINTS
                or any(not (0 <= x <= 1 and 0 <= y <= 1) for x, y in self.points)):
            raise DocumentError('ตำแหน่ง สี หรือขนาดวัตถุไม่ถูกต้อง')
        if self.kind not in STROKES:
            left, top, right, bottom = self.bounds
            if len(self.points) != 2 or right <= left or bottom <= top:
                raise DocumentError('กรอบวัตถุเล็กเกินไป')
        if self.kind == 'text' and (not self.text.strip() or len(self.text) > MAX_TEXT):
            raise DocumentError(f'ใส่ข้อความได้สูงสุด {MAX_TEXT} ตัวอักษรต่อกล่อง')
        if self.kind == 'image' and not isinstance(self.image, ImageInfo):
            raise DocumentError('เลือกภาพ PNG หรือ JPG ก่อน')


@dataclass(frozen=True)
class EditorPlan:
    document: DocumentInfo
    target: Path
    pages: tuple


def check_image_budget(overlays):
    images = [item.image for item in overlays if item.kind == 'image' and item.image]
    if (sum(info.size[0]*info.size[1] for info in images) > MAX_PLACED_PIXELS
            or sum(info.signature[2] for info in images) > MAX_PLACED_BYTES):
        raise DocumentError('รูปที่วางรวมกันได้ไม่เกิน 24 ล้านพิกเซลและ 40 MiB ต่อเอกสาร')


def _paint(sheet, overlay):
    overlay.validate()
    width, height = sheet.rect.width, sheet.rect.height
    points = [pymupdf.Point(x * width, y * height) for x, y in overlay.points]
    color = tuple(int(overlay.color[i:i+2], 16) / 255 for i in (1, 3, 5))
    if overlay.kind in STROKES:
        opacity = 0.32 if overlay.kind == 'highlight' else 1
        shape = sheet.new_shape()
        if len(points) == 1:
            shape.draw_circle(points[0], overlay.width / 2)
            shape.finish(width=0, fill=color, fill_opacity=opacity)
        else:
            shape.draw_polyline(points)
            shape.finish(width=overlay.width, color=color, closePath=False,
                         lineCap=1, lineJoin=1, stroke_opacity=opacity)
        shape.commit()
        return
    rect = pymupdf.Rect(*points).normalize()
    if overlay.kind == 'image':
        info = overlay.image
        if signature(info.path) != info.signature:
            raise DocumentError('ไฟล์ภาพเปลี่ยนหลังเลือก · เลือกภาพใหม่')
        sheet.insert_image(rect, filename=str(info.path), keep_proportion=True)
        if signature(info.path) != info.signature:
            raise DocumentError('ไฟล์ภาพเปลี่ยนระหว่างอ่าน · เลือกภาพใหม่')
    elif overlay.kind == 'text':
        css = (
            '@font-face {font-family: EditorThai; src: url(NotoSansThai.ttf);}'
            f'body {{margin:0;font-family:EditorThai;font-size:24pt;color:{overlay.color};'
            'line-height:1.25;overflow-wrap:anywhere;}'
        )
        spare, _ = sheet.insert_htmlbox(
            rect, html.escape(overlay.text).replace('\n', '<br>'), css=css,
            archive=pymupdf.Archive(str(FONT_DIR)), scale_low=0,
        )
        if spare < 0:
            raise DocumentError('ข้อความไม่พอดีกับกรอบ · ขยายกรอบข้อความ')
    else:
        filled = overlay.kind == 'fill'
        sheet.draw_rect(rect, color=None if filled else color, fill=color if filled else None,
                        width=0 if filled else overlay.width)


def stamp_page(page, overlays, cancel=None):
    """Share the same vector and image composition between preview and export."""
    if not overlays:
        return
    with pymupdf.open() as layer:
        sheet = layer.new_page(width=page.rect.width, height=page.rect.height)
        for overlay in overlays:
            checkpoint(cancel)
            _paint(sheet, overlay)
        rotation = page.rotation
        target = page.rect * page.derotation_matrix
        page.set_rotation(0)
        try:
            page.show_pdf_page(target, layer, 0, rotate=rotation, overlay=True)
        finally:
            page.set_rotation(rotation)


def edit_pdf(plan, progress=None, cancel=None):
    checkpoint(cancel)
    info, target = plan.document, plan.target
    numbers = tuple(number for number, _ in plan.pages)
    if (not numbers or tuple(sorted(set(numbers))) != numbers
            or any(type(number) is not int or not 1 <= number <= info.page_count for number in numbers)
            or any(not 1 <= len(items) <= MAX_PAGE_OBJECTS for _, items in plan.pages)
            or sum(len(items) for _, items in plan.pages) > MAX_OBJECTS):
        raise DocumentError('เลือกวัตถุที่จะแก้ไขก่อนบันทึก · ตรวจจำนวนวัตถุและหน้า')
    check_image_budget(item for _, overlays in plan.pages for item in overlays)
    # Target validation only needs a valid representative page for this single PDF.
    output = PagePlan(info, (PageOutput(target, (numbers[0],)),))
    validate_targets(output)
    published = []
    try:
        if signature(info.path) != info.signature:
            raise DocumentError('ต้นฉบับเปลี่ยนหลังเปิด · เลือกไฟล์ใหม่')
        with tempfile.TemporaryDirectory(prefix='.pdf-lover-editor-', dir=target.parent) as staging:
            temporary = Path(staging) / 'edited.pdf'
            geometry = {}
            with pymupdf.open(info.path) as document:
                if not document.is_pdf or document.needs_pass or document.page_count != info.page_count:
                    raise DocumentError('ต้นฉบับเปลี่ยนหลังเปิด · เลือกไฟล์ใหม่')
                for index, (number, overlay) in enumerate(plan.pages, 1):
                    checkpoint(cancel)
                    page = document[number-1]
                    geometry[number] = (page.rotation, page.cropbox, page.mediabox)
                    stamp_page(page, overlay, cancel)
                    if progress and (index % 20 == 0 or index == len(numbers)):
                        progress(index, len(numbers))
                checkpoint(cancel)
                document.save(temporary, garbage=3, deflate=True)
            checkpoint(cancel)
            with pymupdf.open(temporary) as check:
                if check.page_count != info.page_count:
                    raise DocumentError('ตรวจจำนวนหน้าผลลัพธ์ไม่ผ่าน')
                for number, boxes in geometry.items():
                    checkpoint(cancel)
                    page = check[number-1]
                    if (page.rotation, page.cropbox, page.mediabox) != boxes:
                        raise DocumentError('ตรวจขนาดหน้าผลลัพธ์ไม่ผ่าน')
            if signature(info.path) != info.signature:
                raise DocumentError('ต้นฉบับเปลี่ยนระหว่างบันทึก · เลือกไฟล์ใหม่')
            validate_targets(output)
            publish_staged([(temporary, target, signature(temporary))], published, cancel)
    except Exception as error:
        publication_error(published, error)
    return target
