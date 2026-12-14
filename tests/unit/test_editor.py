import hashlib
from pathlib import Path
import tempfile
import threading
import unittest

from PIL import Image
import pymupdf

from pdf_lover.core.cancellation import Cancelled
from pdf_lover.core.document import DocumentError, inspect_document
from pdf_lover.features.editor.service import EditorPlan, ImageInfo, Overlay, edit_pdf, inspect_image


class EditorTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.source = Path(folder.name) / 'original.pdf'
        self.target = self.source.with_name('edited.pdf')
        with pymupdf.open() as doc:
            for index, rotation in enumerate((0, 90, 180, 270)):
                page = doc.new_page(width=300, height=390)
                page.set_cropbox((10, 25, 290, 360))
                page.insert_text((90, 150), f'Original {index}')
                page.set_rotation(rotation)
            page = doc[0]
            page.insert_link({'kind': pymupdf.LINK_GOTO, 'from': pymupdf.Rect(90, 135, 170, 156), 'page': 3})
            widget = pymupdf.Widget()
            widget.field_name = 'preserve'
            widget.field_type = pymupdf.PDF_WIDGET_TYPE_TEXT
            widget.field_value = 'KEEP'
            widget.rect = pymupdf.Rect(80, 190, 160, 212)
            page.add_widget(widget)
            doc.set_toc([[1, 'Chapter', 4]])
            doc.save(self.source)
        self.before = hashlib.sha256(self.source.read_bytes()).digest()
        self.info = inspect_document(self.source)
        self.image = self.source.with_name('alpha.png')
        Image.new('RGBA', (30, 30), (0, 255, 0, 128)).save(self.image)

    def plan(self, overlays, target=None):
        return EditorPlan(self.info, target or self.target, ((1, overlays),))

    def test_native_edits_preserve_rotated_position_and_document_objects(self):
        overlays = (
            Overlay('pen', ((.08, .12), (.23, .12)), '#ff0000', 6),
            Overlay('highlight', ((.08, .23), (.23, .23)), '#0000ff', 10),
            Overlay('fill', ((.30, .06), (.45, .15)), '#ff0000'),
            Overlay('box', ((.30, .18), (.45, .30)), '#ff0000'),
            Overlay('image', ((.73, .70), (.94, .92)), image=inspect_image(self.image)),
            Overlay('text', ((.55, .03), (.96, .19)), '#883366', text='ไทย Hello'),
        )
        plan = EditorPlan(self.info, self.target, tuple((n, overlays) for n in range(1, 5)))
        self.assertEqual(edit_pdf(plan), self.target)
        self.assertEqual(hashlib.sha256(self.source.read_bytes()).digest(), self.before)
        with pymupdf.open(self.target) as doc, pymupdf.open(self.source) as original:
            self.assertEqual(doc.get_toc(), original.get_toc())
            self.assertEqual(doc[0].get_links()[0]['page'], 3)
            self.assertEqual(doc[0].first_widget.field_value, 'KEEP')
            for index, page in enumerate(doc):
                self.assertEqual((page.cropbox, page.rotation), (original[index].cropbox, original[index].rotation))
                self.assertIn(f'Original {index}', page.get_text())
                self.assertIn('Hello', page.get_text())
                pix = page.get_pixmap()

                def pixel(x, y):
                    return pix.pixel(round(x*pix.width), round(y*pix.height))

                self.assertEqual(pixel(.16, .12), (255, 0, 0))
                self.assertGreater(pixel(.16, .23)[0], 120)
                self.assertLess(pixel(.16, .23)[0], 220)
                self.assertEqual(pixel(.37, .10), (255, 0, 0))
                self.assertEqual(pixel(.37, .27), (255, 255, 255))
                red, green, blue = pixel(.84, .81)
                self.assertTrue(120 <= red <= 135 and green >= 250 and abs(red-blue) <= 2,
                                (index, red, green, blue))

    def test_cancel_stale_assets_and_conflicts_preserve_existing_data(self):
        overlays = (Overlay('image', ((.1, .1), (.5, .5)), image=inspect_image(self.image)),)
        cancel = threading.Event()
        with self.assertRaises(Cancelled):
            edit_pdf(self.plan(overlays), lambda *_: cancel.set(), cancel)
        self.assertFalse(self.target.exists())
        self.assertFalse(list(self.target.parent.glob('.pdf-lover-editor-*')))
        with self.assertRaises(DocumentError):
            edit_pdf(self.plan(overlays, target=self.source))
        self.target.write_bytes(b'existing')
        with self.assertRaises(DocumentError):
            edit_pdf(self.plan(overlays))
        self.assertEqual(self.target.read_bytes(), b'existing')
        self.assertEqual(hashlib.sha256(self.source.read_bytes()).digest(), self.before)
        self.target.unlink()
        self.image.write_bytes(b'changed')
        with self.assertRaisesRegex(DocumentError, 'เปลี่ยน'):
            edit_pdf(self.plan(overlays))
        self.assertFalse(self.target.exists())
        self.source.write_bytes(b'changed')
        with self.assertRaisesRegex(DocumentError, 'ต้นฉบับเปลี่ยน'):
            edit_pdf(self.plan(overlays))
        self.assertFalse(self.target.exists())

    def test_invalid_overlays_and_image_budget_are_rejected(self):
        with self.assertRaises(DocumentError):
            edit_pdf(self.plan((Overlay('pen', ((0, 1.1),)),)))
        info = ImageInfo(self.image, (0, 0, 0, 0), (4000, 4000))
        placement = Overlay('image', ((.1, .1), (.5, .5)), image=info)
        with self.assertRaisesRegex(DocumentError, '24'):
            edit_pdf(self.plan((placement, placement)))
        self.assertFalse(self.target.exists())
