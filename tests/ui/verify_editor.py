"""Native editor interactions, preview equivalence and bounded resource use."""
import argparse
import json
import os
from pathlib import Path
import platform
import sys
import tempfile
import time
from tkinter.font import Font
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import customtkinter as ctk
from PIL import Image, ImageTk
import pymupdf

from pdf_lover.app import App
from scripts.benchmark_resources import counters
from verify_merge import capture, dispose, pump
from verify_split import wait


def ready(root, page):
    deadline = time.monotonic()+15
    while page.displayed != page._key() and time.monotonic() < deadline:
        pump(root, .06)
    assert page.photo and page.displayed == page._key(), page.status.get()


def drag(page, points):
    for index, point in enumerate(points):
        x, y = map(round, page._pixels(point))
        button_event = '<ButtonPress-1>' if index == 0 else '<B1-Motion>'
        page.canvas.event_generate(button_event, x=x, y=y)
    page.canvas.event_generate('<ButtonRelease-1>', x=x, y=y)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--record', action='store_true', help='Refresh the reviewed resource evidence')
    args = parser.parse_args()
    metrics = []
    errors = []
    with tempfile.TemporaryDirectory(prefix='editor-test-') as tmp:
        directory = Path(tmp)
        source = directory/'source.pdf'
        photo = directory/'image.png'
        Image.new('RGBA', (480, 320), (26, 125, 206, 155)).save(photo)
        with pymupdf.open() as doc:
            for index in range(240):
                page = doc.new_page(width=420, height=560)
                page.insert_text((80, 275), f'Original document · Page {index+1}', fontsize=16)
                if index == 1:
                    page.set_cropbox((10, 20, 410, 540))
                    page.set_rotation(90)
            doc.save(source)
        before = source.read_bytes()
        ctk.set_appearance_mode('light')
        ctk.set_window_scaling(1)
        for scale in (1, 1.25):
            ctk.set_widget_scaling(scale)
            root = ctk.CTk()
            root.report_callback_exception = lambda kind, error, trace: errors.append(str(error))
            app = App(root)
            root.geometry('920x700+20+20')
            pump(root, .5)
            home = counters(os.getpid())['private_mib']
            try:
                assert app.show_tool('editor')
                page = app.active_page
                page.add_paths([source])
                wait(root, app)
                ready(root, page)
                assert page.worker.coordinator is app.preview_coordinator
                assert page.photo.width() <= 801 and page.photo.height() <= 641
                title = page.masthead_title._label
                assert Font(root=root, font=title.cget('font')).measure(title.cget('text')) <= title.winfo_width()
                assert page.save_button.winfo_rooty()+page.save_button.winfo_height() <= (
                    root.winfo_rooty()+root.winfo_height())
                page.use_tool('pen')
                stroke = [(0.12+i/1300, 0.22+(i % 20)/600) for i in range(220)]
                start = time.perf_counter()
                drag(page, stroke)
                dispatch_ms = (time.perf_counter()-start)*1000
                assert page.overlays[0].kind == 'pen'
                page.use_tool('highlight')
                page.color = '#e9b81a'
                drag(page, [(0.18, 0.53), (0.72, 0.53)])
                page.use_tool('fill')
                page.color = '#3437a3'
                drag(page, [(0.18, 0.61), (0.36, 0.72)])
                page.use_tool('box')
                drag(page, [(0.58, 0.61), (0.74, 0.72)])
                page.use_tool('text')
                with patch('pdf_lover.features.editor.page.simpledialog.askstring', return_value='หมายเหตุ / Notes'):
                    drag(page, [(0.17, 0.10), (0.83, 0.19)])
                page.add_image(photo)
                wait(root, app)
                assert page.tool == 'image'
                drag(page, [(0.26, 0.78), (0.53, 0.93)])
                assert len(page.overlays) == 6
                page.use_tool('select')
                drag(page, [(0.27, 0.67), (0.29, 0.69)])
                moved = page.overlays[2]
                assert moved.bounds[0] > .19, moved
                _, _, right, bottom = moved.bounds
                drag(page, [(right, bottom), (right+.08, bottom+.08)])
                assert page.overlays[2].bounds[2] > right+.06
                page.remove_selected()
                assert len(page.overlays) == 5
                page.history()
                assert len(page.overlays) == 6
                page.history(redo=True)
                assert len(page.overlays) == 5
                page.history()
                ready(root, page)
                capture(root, f'editor-{scale}.png')
                first_preview = page.displayed, page.factor, ImageTk.getimage(page.photo).convert('RGB').tobytes()
                for number in (240, 60, 30, 2):
                    page.go_to(number)
                    page._poll_preview()
                ready(root, page)
                assert page.displayed[3] == 1
                page.use_tool('pen')
                drag(page, [(0.15, .15), (.35, .15)])
                ready(root, page)
                pending = len(app.preview_coordinator.outstanding)
                child = app.preview_coordinator.process
                active = [counters(pid) for pid in (os.getpid(), child.pid)]
                assert pending <= 1
                draft = dict(page.pages)
                assert app.show_home()
                assert page.photo is None and page.pending is None and page.paint_timer is None
                assert app.preview_coordinator.process is None
                hidden = counters(os.getpid())['private_mib']
                assert app.show_tool('editor') and page.pages == draft
                ready(root, page)
                target = directory/f'out-{scale}.pdf'
                page.save_to(target)
                assert app.busy and not app.show_home()
                wait(root, app)
                assert target.exists(), page.status.get()
                with pymupdf.open(target) as doc:
                    assert len(doc) == 240 and doc[1].rotation == 90
                    assert 'Notes' in doc[0].get_text()
                    key, factor, samples = first_preview
                    pix = doc[key[3]].get_pixmap(matrix=pymupdf.Matrix(factor, factor), alpha=False)
                    assert pix.samples == samples
                assert source.read_bytes() == before
                page.save_to(target)
                wait(root, app)
                assert 'มีอยู่แล้ว' in page.status.get()
                metrics.append({
                    'scaling': scale, 'home_private_mib': round(home, 2),
                    'editor_and_preview_private_mib': round(sum(row['private_mib'] for row in active), 2),
                    'private_mib_after_hide': round(hidden, 2),
                    'export_main_peak_working_set_mib': round(counters(os.getpid())['peak_working_set_mib'], 2),
                    '220_pointer_events_dispatch_ms': round(dispatch_ms, 2),
                    'preview_children_visible': 1, 'preview_children_home': 0,
                    'preview_payload_max_bytes': 801*641*3,
                })
            finally:
                app.file_drop.close()
                dispose(root)
                assert app.preview_coordinator.process is None
    assert not errors, errors
    report = {
        'passed': True, 'windows': platform.version(), 'python': platform.python_version(),
        'pymupdf': pymupdf.__version__, 'logical_processors': os.cpu_count(),
        'logical_processors_available': getattr(os, 'process_cpu_count', os.cpu_count)(),
        'workload': 'Mapped 920x700 Tk editor at 100%/125%, synthetic 240-page PDF, six overlays and a 480x320 alpha PNG',
        'results': metrics, 'preview_matches_saved': True, 'source_and_existing_output_preserved': True,
        'limitations': 'Warm development host, single run per scale in one process. Point measurements, not isolated peaks or physical 4 GiB/HDD certification.',
    }
    if args.record:
        (ROOT/'docs/editor-verification.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(report))


if __name__ == '__main__':
    main()
