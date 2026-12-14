"""A one-page canvas with a retained overlay draft and bounded history."""
from collections import deque
from dataclasses import replace
from itertools import chain
from pathlib import Path
import queue
import threading
import tkinter as tk
from tkinter import colorchooser, filedialog, messagebox, simpledialog

import customtkinter as ctk
from PIL import Image, ImageTk

from pdf_lover.core.cancellation import Cancelled, checkpoint
from pdf_lover.core.document import DocumentError, inspect_document
from pdf_lover.features.base import ToolPage
from pdf_lover.features.editor.service import (
    EditorPlan, MAX_OBJECTS, MAX_PAGE_OBJECTS, MAX_POINTS, MAX_TEXT, Overlay,
    STROKES, check_image_budget, edit_pdf, inspect_image,
)
from pdf_lover.platform.paths import documents_folder
from pdf_lover.ui.navigation import masthead
from pdf_lover.ui.pdf_previews import PreviewWorker
from pdf_lover.ui.theme import COLORS as C, SPACE as S


TOOLS = {
    'select': 'เลือกวัตถุ', 'pen': 'ปากกา', 'highlight': 'ไฮไลต์', 'box': 'กรอบ',
    'fill': 'สี่เหลี่ยมสี', 'text': 'ข้อความ', 'image': 'เลือกรูป…',
}
HINTS = {
    'select': 'ลากวัตถุเพื่อย้าย · ลากมุมขวาล่างเพื่อปรับขนาด',
    'pen': 'คลิกหรือลากเพื่อวาด', 'highlight': 'ลากเพื่อระบายสีโปร่งแสง',
    'box': 'ลากเพื่อวาดกรอบ', 'fill': 'ลากเพื่อวาดสี่เหลี่ยมทึบ',
    'text': 'ลากกรอบข้อความ · ตัวอักษรปรับให้พอดีกับกรอบ',
    'image': 'ลากกำหนดกรอบรูป · รูปจะคงสัดส่วนเดิม',
}
FILE_TYPES = [('PDF', '*.pdf')]


class EditorPage(ToolPage):
    def __init__(self, parent, app):
        super().__init__(parent, app)
        self.controls = []
        self.events = queue.Queue(maxsize=32)
        self.worker = PreviewWorker(app.preview_coordinator)
        self.worker.set_active(False)
        self.status = tk.StringVar(master=self, value='เปิด PDF เพื่อเริ่มแก้ไข')
        self.number = tk.StringVar(master=self, value='1')
        self.info = self.image_info = None
        self.page_number = 1
        self.pages = {}
        self.undo_stack = deque(maxlen=32)
        self.redo_stack = deque(maxlen=32)
        self.dirty = False
        self.tool = 'select'
        self.color = C['accent']
        self.selection = None
        self.gesture = self.paint_timer = None
        self.photo = self.factor = self.pending = self.displayed = self.failed_key = None
        self._build()
        self._refresh()

    def _build(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)
        masthead(self, 'แก้ไข PDF')
        self.masthead_title.configure(font=self.font_bold)
        self.tool_menu.configure(width=148)
        bar = ctk.CTkFrame(self, fg_color=C['surface'], corner_radius=0)
        bar.grid(row=1, column=0, sticky='ew')
        bar.grid_columnconfigure(1, weight=1)
        self.add_button = self.button(bar, 'เปิด PDF…', self.add_files, width=105)
        self.add_button.grid(row=0, column=0, padx=S['sm'], pady=S['sm'])
        self.source = self.label(bar, '', font=self.font_bold)
        self.source.grid(row=0, column=1, sticky='w')
        self.previous = self.button(bar, 'ก่อนหน้า', lambda: self.go_to(self.page_number - 1), width=82)
        self.previous.grid(row=0, column=2, padx=S['xs'])
        self.page_entry = ctk.CTkEntry(bar, width=56, height=36, justify='center',
                                      textvariable=self.number, font=self.font_small)
        self.page_entry.grid(row=0, column=3)
        self.page_entry.bind('<Return>', self._jump)
        self.page_count = self.label(bar, '', font=self.font_small)
        self.page_count.grid(row=0, column=4, padx=S['xs'])
        self.next_page = self.button(bar, 'ถัดไป', lambda: self.go_to(self.page_number + 1), width=82)
        self.next_page.grid(row=0, column=5, padx=(S['xs'], S['sm']))

        work = ctk.CTkFrame(self, fg_color=C['paper'], corner_radius=0)
        work.grid(row=2, column=0, sticky='nsew', padx=S['sm'], pady=S['sm'])
        work.grid_columnconfigure(1, weight=1)
        work.grid_rowconfigure(0, weight=1)
        rail = ctk.CTkFrame(work, fg_color=C['surface'])
        rail.grid(row=0, column=0, sticky='ns', padx=(0, S['sm']))
        rail.grid_columnconfigure((0, 1), weight=1, uniform='tools')
        self.label(rail, 'เครื่องมือ', font=self.font_bold).grid(
            row=0, column=0, columnspan=2, sticky='w', padx=S['sm'], pady=S['sm'])
        self.tool_buttons = {}
        for index, (kind, title) in enumerate(TOOLS.items()):
            command = self.choose_image if kind == 'image' else lambda value=kind: self.use_tool(value)
            button = self.button(rail, title, command, width=94)
            button.configure(font=self.font_small)
            button.grid(row=1+index//2, column=index%2, padx=S['xs'], pady=S['xs'], sticky='ew')
            self.tool_buttons[kind] = button
        self.color_button = self.button(rail, 'เลือกสี…', self.choose_color, width=94)
        self.color_button.configure(font=self.font_small)
        self.color_button.grid(row=4, column=1, padx=S['xs'], pady=S['xs'], sticky='ew')
        self.stroke_width = ctk.CTkOptionMenu(
            rail, values=['2 pt', '4 pt', '8 pt', '16 pt'], width=100, height=36,
            font=self.font_small, fg_color=C['soft'], text_color=C['ink'],
            button_color=C['rule'], dropdown_text_color=C['ink'], dropdown_fg_color=C['surface'],
        )
        self.stroke_width.set('4 pt')
        self.stroke_width.grid(row=5, column=0, padx=S['xs'], pady=S['xs'])
        self.stroke_width._canvas.configure(takefocus=1)
        for key in ('<Return>', '<space>', '<Alt-Down>'):
            self.stroke_width._canvas.bind(key, self._open_width_menu)
        self.swatch = tk.Label(rail, background=self.color, width=4)
        self.swatch.grid(row=5, column=1)
        self.hint = self.label(rail, '', font=self.font_small, wraplength=174, justify='left')
        self.hint.grid(row=6, column=0, columnspan=2, padx=S['sm'], pady=S['sm'], sticky='nw')

        self.canvas = tk.Canvas(work, bg=C['document-desk'], highlightthickness=2,
                                highlightbackground=C['document-desk'], highlightcolor=C['accent'],
                                width=1, height=1, takefocus=True)
        self.canvas.grid(row=0, column=1, sticky='nsew')
        self.canvas.bind('<Configure>', self._resize)
        self.canvas.bind('<ButtonPress-1>', self._press)
        self.canvas.bind('<Double-Button-1>', self._edit_text)
        self.canvas.bind('<B1-Motion>', self._motion)
        self.canvas.bind('<ButtonRelease-1>', self._release)
        self.canvas.bind('<FocusOut>', lambda _: self._cancel_gesture())
        self.canvas.bind('<Control-KeyPress>', self._history_shortcut)
        for key, command in (('<Delete>', self.remove_selected), ('<Escape>', self._cancel_gesture)):
            self.canvas.bind(key, lambda _, fn=command: (fn(), 'break')[1])

        footer = ctk.CTkFrame(self, fg_color=C['surface'], corner_radius=0)
        footer.grid(row=3, column=0, sticky='ew')
        footer.grid_columnconfigure(3, weight=1)
        self.undo_button = self.button(footer, 'ย้อนกลับ', self.history, width=92)
        self.redo_button = self.button(footer, 'ทำซ้ำ', lambda: self.history(redo=True), width=82)
        self.remove_button = self.button(footer, 'ลบวัตถุ', self.remove_selected, width=92)
        for index, button in enumerate((self.undo_button, self.redo_button, self.remove_button)):
            button.grid(row=0, column=index, padx=S['xs'], pady=S['sm'])
        self.save_button = self.button(footer, 'บันทึก PDF ใหม่…', self.start, primary=True, width=164)
        self.save_button.grid(row=0, column=4, padx=S['sm'])
        self.status_label = self.label(footer, textvariable=self.status, font=self.font_small,
                                       justify='left', wraplength=232)
        self.status_label.grid(row=0, column=3, sticky='ew', padx=S['sm'])

    @property
    def overlays(self):
        return self.pages.get(self.page_number, ())

    def _refresh(self):
        enabled = self.info is not None and not self.busy
        for kind, button in self.tool_buttons.items():
            button.configure(state='normal' if enabled else 'disabled',
                             fg_color=C['tint'] if kind == self.tool else C['surface'])
        states = (
            (self.add_button, not self.busy), (self.home_button, not self.busy),
            (self.tool_menu, not self.busy), (self.page_entry, enabled),
            (self.previous, enabled and self.page_number > 1),
            (self.next_page, enabled and self.page_number < self.info.page_count),
            (self.color_button, enabled), (self.stroke_width, enabled),
            (self.undo_button, enabled and self.undo_stack),
            (self.redo_button, enabled and self.redo_stack),
            (self.remove_button, enabled and self.selection is not None),
            (self.save_button, enabled and self.pages),
        )
        for control, available in states:
            control.configure(state='normal' if available else 'disabled')
        self.hint.configure(text=HINTS[self.tool] if self.info else 'เปิดหรือวางไฟล์ PDF')
        self.source.configure(text=self.shorten(self.info.path.name, 36) if self.info else 'ยังไม่เปิดเอกสาร')
        self.page_count.configure(text=f'/ {self.info.page_count}' if self.info else '/ —')
        self.number.set(str(self.page_number))
        self._outline()

    def use_tool(self, kind):
        self._cancel_gesture()
        self.tool = kind
        if kind != 'select':
            self.selection = None
        self._refresh()

    def _open_width_menu(self, _):
        if self.stroke_width.cget('state') == 'normal':
            self.stroke_width._open_dropdown_menu()

    def _history_shortcut(self, event):
        key = event.keysym.lower()
        if key in ('z', 'y') or event.keycode in (90, 89):
            self.history(redo=key == 'y' or event.keycode == 89 or bool(event.state & 1))
            return 'break'
        return None

    def choose_color(self):
        if not self.busy:
            _, color = colorchooser.askcolor(self.color, parent=self.root, title='เลือกสี')
            if color:
                self.color = color
                self.swatch.configure(bg=color)

    def choose_image(self):
        if not self.busy:
            path = filedialog.askopenfilename(parent=self.root, title='เลือกรูป',
                                              filetypes=[('PNG / JPG', '*.png *.jpg *.jpeg')])
            if path:
                self.add_image(path)

    def add_image(self, path):
        if self.info and not self.busy:
            self._run('image', inspect_image, (path,), 'กำลังตรวจรูปภาพ…')

    def add_files(self):
        if not self.busy:
            path = filedialog.askopenfilename(parent=self.root, title='เปิด PDF', filetypes=FILE_TYPES)
            if path:
                self.add_paths([path])

    def add_paths(self, paths):
        if self.busy or not paths:
            return
        if len(paths) != 1 or Path(paths[0]).suffix.lower() != '.pdf':
            self.status.set('เปิด PDF ได้ครั้งละหนึ่งไฟล์')
            return
        if self.pages and self.dirty and not messagebox.askyesno(
                'เปิดเอกสารใหม่', 'ต้องการทิ้งการแก้ไขที่ยังไม่ได้บันทึกหรือไม่?', parent=self.root):
            return
        self._run('document', inspect_document, (paths[0],), 'กำลังเปิด PDF…')

    def start(self):
        if self.busy or not self.pages:
            return
        path = filedialog.asksaveasfilename(
            parent=self.root, title='บันทึก PDF ใหม่', filetypes=FILE_TYPES,
            initialdir=str(documents_folder()), initialfile=self.info.path.stem + '_แก้ไข.pdf',
            defaultextension='.pdf', confirmoverwrite=False,
        )
        if path:
            self.save_to(path)

    def save_to(self, path):
        if self.busy or not self.pages:
            return
        plan = EditorPlan(self.info, Path(path), tuple(sorted(self.pages.items())))
        self._run('saved', edit_pdf, (plan,), 'กำลังบันทึก PDF ใหม่…')

    def set_job_running(self, running, new_job=False):
        super().set_job_running(running, new_job)
        if running:
            self.tool_menu.grid_remove()
        else:
            self.tool_menu.configure(width=148)
            self.tool_menu.grid()

    def _run(self, event, function, args, message):
        self._cancel_gesture()
        self.busy = True
        self.status.set(message)
        self._refresh()

        def work(cancel):
            try:
                checkpoint(cancel)
                if event == 'saved':
                    result = function(*args, progress=lambda n, total: self.events.put(
                        ('progress', f'แก้ไขหน้าที่ {n} จาก {total} หน้า')), cancel=cancel)
                else:
                    result = function(*args)
                    checkpoint(cancel)
                self.events.put((event, result))
            except Cancelled as error:
                self.events.put(('error', str(error)))
            except (DocumentError, OSError) as error:
                self.events.put(('error', str(error)))
            except Exception:
                self.events.put(('error', 'ทำรายการไม่สำเร็จ · ตรวจไฟล์แล้วลองใหม่'))

        threading.Thread(target=work, args=(self.cancel_event,), daemon=True).start()

    def process_events(self):
        for _ in range(32):
            try:
                event, value = self.events.get_nowait()
            except queue.Empty:
                break
            if event == 'progress':
                self.report_progress(value)
                continue
            self.busy = False
            if event == 'document':
                self.info = value
                self.pages.clear()
                self.undo_stack.clear()
                self.redo_stack.clear()
                self.dirty = False
                self.image_info = None
                self.tool = 'select'
                self.go_to(1)
                self.status.set('เลือกเครื่องมือ แล้ววาดหรือลากบนหน้า PDF')
            elif event == 'image':
                self.image_info = value
                self.use_tool('image')
                self.status.set(self.shorten(value.path.name, 42))
            elif event == 'saved':
                self.dirty = False
                self.status.set(f'บันทึกแล้ว · {self.shorten(value.name, 36)}')
            else:
                self.status.set(value)
            self._refresh()
        self._poll_preview()

    def _jump(self, _):
        try:
            self.go_to(int(self.number.get()))
        except ValueError:
            self.number.set(str(self.page_number))
        return 'break'

    def go_to(self, number):
        if not self.info or self.busy:
            return
        self._cancel_gesture()
        self.page_number = min(max(1, number), self.info.page_count)
        self.selection = None
        self._clear_photo()
        self._refresh()

    def _key(self):
        if not self.info:
            return None
        path, sig = self.info.path, self.info.signature
        width = max(64, min(800, self.canvas.winfo_width()-32))
        height = max(64, min(640, self.canvas.winfo_height()-32))
        return path, sig[3], sig[2], self.page_number-1, 0, width, height, 'editor', sig, self.overlays

    def _poll_preview(self):
        if not self.page_visible or not self.info:
            return
        desired = self._key()
        if self.pending:
            try:
                key, payload = self.worker.get_nowait()
            except queue.Empty:
                return
            self.pending = None
            if key == desired or (self.failed_key == desired and key == desired[:-1] + ((),)):
                self.displayed = key
                if payload:
                    width, height, samples, self.factor = payload
                    with Image.frombytes('RGB', (width, height), samples) as page:
                        self.photo = ImageTk.PhotoImage(page, master=self.canvas)
                    self._show_photo()
                else:
                    self.failed_key = desired
                    if not self.busy:
                        self.status.set('แสดงตัวอย่างไม่ได้ · ตรวจไฟล์ต้นฉบับหรือรูปที่เพิ่ม')
                    self._message('ไม่มีภาพตัวอย่าง' if self.photo is None else '')
        if self.busy or self.pending or self.worker.failed:
            if self.worker.failed and not self.busy and self.photo is None:
                self._message('ไม่สามารถเริ่มภาพตัวอย่างได้')
            return
        key = desired
        if self.failed_key == desired and desired[-1]:
            key = desired[:-1] + ((),)
        if key != self.displayed:
            self.worker.set_required((key,))
            if self.worker.submit(key):
                self.pending = key

    def _clear_photo(self):
        self.canvas.delete('all')
        self.photo = self.factor = self.displayed = self.failed_key = None
        self._message('กำลังโหลดหน้า…' if self.info else 'เปิด PDF เพื่อเริ่มแก้ไข')

    def _message(self, text):
        self.canvas.delete('message')
        if text:
            self.canvas.create_text(self.canvas.winfo_width()/2, self.canvas.winfo_height()/2,
                                    text=text, fill=C['accent-ink'], font=self.font_body, tags='message')

    def _show_photo(self):
        self.canvas.delete('sheet', 'message')
        self.canvas.create_image(*self._origin(), image=self.photo, anchor='nw', tags='sheet')
        self.canvas.tag_lower('sheet')
        self._outline()

    def _resize(self, _):
        self._cancel_gesture()
        if self.photo:
            self._show_photo()
        else:
            self._message('กำลังโหลดหน้า…' if self.info else 'เปิด PDF เพื่อเริ่มแก้ไข')

    def _origin(self):
        return ((self.canvas.winfo_width()-self.photo.width())//2,
                (self.canvas.winfo_height()-self.photo.height())//2)

    def _pixels(self, point):
        left, top = self._origin()
        return left + point[0]*self.photo.width(), top + point[1]*self.photo.height()

    def _point(self, event, clamp=False):
        left, top = self._origin()
        x = (event.x-left)/self.photo.width()
        y = (event.y-top)/self.photo.height()
        if clamp:
            return min(1, max(0, x)), min(1, max(0, y))
        if 0 <= x <= 1 and 0 <= y <= 1:
            return x, y
        return None

    def _outline(self):
        self.canvas.delete('selection')
        if self.photo and self.selection is not None:
            obj = self.overlays[self.selection]
            left, top, right, bottom = obj.bounds
            x0, y0 = self._pixels((left, top))
            x1, y1 = self._pixels((right, bottom))
            self.canvas.create_rectangle(x0-3, y0-3, x1+3, y1+3, outline=C['accent'],
                                         dash=(4, 2), width=2, tags='selection')
            if obj.kind not in STROKES:
                self.canvas.create_rectangle(x1-5, y1-5, x1+5, y1+5, outline=C['accent-ink'],
                                             fill=C['accent'], tags='selection')

    def _press(self, event):
        if self.busy or self.photo is None:
            return
        point = self._point(event)
        if point is None:
            self.selection = None
            self._refresh()
            return
        self.canvas.focus_set()
        if self.tool == 'select':
            x, y = point
            dx, dy = 7/self.photo.width(), 7/self.photo.height()
            resize = False
            if self.selection is not None:
                obj = self.overlays[self.selection]
                _, _, right, bottom = obj.bounds
                resize = obj.kind not in STROKES and abs(x-right) <= dx and abs(y-bottom) <= dy
            if not resize:
                self.selection = None
                for idx in range(len(self.overlays)-1, -1, -1):
                    obj = self.overlays[idx]
                    left, top, right, bottom = obj.bounds
                    if left-dx <= x <= right+dx and top-dy <= y <= bottom+dy:
                        self.selection = idx
                        break
                self._refresh()
            if self.selection is None:
                return
            mode = 'resize' if resize else 'move'
        else:
            if len(self.overlays) >= MAX_PAGE_OBJECTS or sum(map(len, self.pages.values())) >= MAX_OBJECTS:
                self.status.set(f'วางได้ {MAX_PAGE_OBJECTS} วัตถุต่อหน้า และ {MAX_OBJECTS} วัตถุต่อเอกสาร')
                return
            mode = self.tool
        self.gesture = (mode, [point])

    def _edit_text(self, event):
        if self.tool != 'select':
            return self._press(event)
        self._press(event)
        if self.busy or self.gesture is None or self.selection is None:
            return
        index = self.selection
        obj = self.overlays[index]
        self._cancel_gesture()
        if obj.kind == 'text':
            edited = self._ask_text(obj)
            if edited:
                self._change(self.overlays[:index] + (edited,) + self.overlays[index+1:])

    def _ask_text(self, obj):
        text = simpledialog.askstring('ข้อความ', 'ข้อความในกรอบ', initialvalue=obj.text, parent=self.root)
        if not text or not text.strip():
            return None
        edited = replace(obj, text=text.strip())
        try:
            edited.validate()
        except DocumentError as error:
            self.status.set(str(error))
            return None
        return edited

    def _motion(self, event):
        if self.gesture is None:
            return
        mode, points = self.gesture
        point = self._point(event, clamp=True)
        if mode in STROKES:
            x, y = self._pixels(points[-1])
            px, py = self._pixels(point)
            if abs(x-px)+abs(y-py) < 2:
                return
            if len(points) == MAX_POINTS:
                self.status.set('เส้นยาวถึงขีดจำกัด · ปล่อยเมาส์แล้วลากเส้นต่อ')
                return
            points.append(point)
        else:
            points[1:] = [point]
        if self.paint_timer is None:
            self.paint_timer = self.after(16, self._paint_gesture)

    def _draft(self):
        mode, points = self.gesture
        first, last = points[0], points[-1]
        if mode in ('move', 'resize'):
            obj = self.overlays[self.selection]
            left, top, right, bottom = obj.bounds
            dx, dy = last[0]-first[0], last[1]-first[1]
            if mode == 'resize':
                return replace(obj, points=((left, top), (min(1, right+dx), min(1, bottom+dy))))
            dx, dy = min(1-right, max(-left, dx)), min(1-bottom, max(-top, dy))
            return replace(obj, points=tuple((min(1, max(0, x+dx)), min(1, max(0, y+dy)))
                                             for x, y in obj.points))
        width = int(self.stroke_width.get().split()[0])
        if mode == 'highlight':
            width *= 2
        return Overlay(mode, tuple(points) if mode in STROKES else (first, last),
                       self.color, width, image=self.image_info if mode == 'image' else None)

    def _paint_gesture(self):
        self.paint_timer = None
        self.canvas.delete('gesture')
        if not self.gesture:
            return
        mode, points = self.gesture
        draft = self._draft()
        left, top, right, bottom = draft.bounds
        if mode in STROKES and len(points) > 1:
            xy = [coord for point in draft.points for coord in self._pixels(point)]
            self.canvas.create_line(*xy, fill=draft.color, width=max(1, draft.width*self.factor),
                                    capstyle='round', joinstyle='round', tags='gesture',
                                    stipple='gray50' if mode == 'highlight' else '')
        else:
            x0, y0 = self._pixels((left, top))
            x1, y1 = self._pixels((right, bottom))
            self.canvas.create_rectangle(x0, y0, x1, y1, outline=draft.color if mode in ('box','fill')
                                         else C['accent'], width=2, dash=(4, 2),
                                         fill=draft.color if mode == 'fill' else '', tags='gesture')

    def _release(self, event):
        if self.gesture is None:
            return
        self._motion(event)
        mode, _ = self.gesture
        draft = self._draft()
        self._cancel_gesture()
        if mode not in STROKES and draft.kind not in STROKES:
            left, top, right, bottom = draft.bounds
            if ((right-left)*self.photo.width() < 6 or (bottom-top)*self.photo.height() < 6
                    or (mode == 'resize' and (draft.points[-1][0] <= left or draft.points[-1][1] <= top))):
                return
        if mode == 'text':
            draft = self._ask_text(draft)
            if draft is None:
                return
        try:
            draft.validate()
            if mode == 'image':
                check_image_budget(chain.from_iterable((*self.pages.values(), (draft,))))
        except DocumentError as error:
            self.status.set(str(error))
            return
        if mode in ('move', 'resize'):
            index = self.selection
            self._change(self.overlays[:index] + (draft,) + self.overlays[index+1:])
        else:
            self._change((*self.overlays, draft))

    def _cancel_gesture(self):
        self.gesture = None
        if self.paint_timer is not None:
            self.after_cancel(self.paint_timer)
            self.paint_timer = None
        self.canvas.delete('gesture')

    def remove_selected(self):
        if not self.busy and self.selection is not None:
            self._cancel_gesture()
            index, self.selection = self.selection, None
            self._change(self.overlays[:index] + self.overlays[index+1:])

    def _change(self, after):
        if self.overlays == after:
            return
        self.undo_stack.append((self.page_number, self.overlays, after))
        self.redo_stack.clear()
        self._set_overlays(self.page_number, after)

    def _set_overlays(self, number, overlays):
        if overlays:
            self.pages[number] = overlays
        else:
            self.pages.pop(number, None)
        self.dirty = True
        self.status.set(f'แก้ไข {len(self.pages)} หน้า · บันทึกเป็น PDF ใหม่ได้')
        self._refresh()

    def history(self, redo=False):
        source, other = (self.redo_stack, self.undo_stack) if redo else (self.undo_stack, self.redo_stack)
        if self.busy or not source:
            return
        number, before, after = edit = source.pop()
        other.append(edit)
        self.go_to(number)
        self._set_overlays(number, after if redo else before)

    def set_active(self, active):
        super().set_active(active)
        self.worker.set_active(active)
        if not active:
            self.pending = None
            self._cancel_gesture()
            self._clear_photo()

    def destroy(self):
        self._cancel_gesture()
        self.worker.close()
        super().destroy()
