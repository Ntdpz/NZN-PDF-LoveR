"""Home screen update flow. Network and staging work stay off the Tk thread."""
from queue import Empty, Queue
import shutil
from threading import Thread
from tkinter import messagebox

import customtkinter as ctk

from pdf_lover.platform import updates
from pdf_lover.ui.theme import COLORS as C, SPACE as S
from pdf_lover.version import APP_NAME, VERSION


class UpdateControls:
    def __init__(self, home):
        self.home = home
        self.app = home.app
        self.button = self.app.button(home.sidebar, "Check for updates", self.check, width=155)

    def run(self, work, finished, failed):
        results = Queue(maxsize=1)

        def worker():
            try:
                results.put((finished, work()))
            except Exception as error:
                results.put((failed, str(error)))

        def poll():
            try:
                callback, value = results.get_nowait()
            except Empty:
                self.home.after(100, poll)
            else:
                callback(value)

        Thread(target=worker, daemon=True).start()
        self.home.after(100, poll)

    def check(self):
        kind = updates.current_distribution()
        if kind is None:
            messagebox.showinfo(APP_NAME, "ระบบอัปเดตใช้ได้ในแอป Windows แบบ Installer หรือ Portable",
                                parent=self.app.root)
            return
        self.button.configure(state="disabled", text="Checking…")
        self.run(lambda: updates.check(kind), self.checked, self.check_failed)

    def check_failed(self, error):
        self.button.configure(state="normal", text="Check for updates")
        messagebox.showerror(APP_NAME, f"ตรวจอัปเดตไม่สำเร็จ\n{error}", parent=self.app.root)

    def checked(self, update):
        self.button.configure(state="normal", text="Check for updates")
        if update is None:
            messagebox.showinfo(APP_NAME, f"v{VERSION} เป็นเวอร์ชันล่าสุดแล้ว", parent=self.app.root)
        else:
            self.offer(update)

    def offer(self, update):
        root = self.app.root
        dialog = ctk.CTkToplevel(root)
        dialog.withdraw()
        dialog.title(f"{APP_NAME} · Update available")
        dialog.configure(fg_color=C["surface"])
        dialog.resizable(False, False)
        dialog.transient(root)
        self.app.label(dialog, "มีอัปเดตใหม่", font=self.app.font_title).pack(
            anchor="w", padx=S["xl"], pady=(S["xl"], S["sm"])
        )
        versions = ctk.CTkFrame(dialog, fg_color=C["tint"])
        versions.pack(fill="x", padx=S["xl"])
        for column, (caption, value) in enumerate((("เวอร์ชันปัจจุบัน", VERSION), ("เวอร์ชันใหม่", update.version))):
            versions.grid_columnconfigure(column, weight=1, uniform="version")
            self.app.label(versions, caption, color="muted").grid(
                row=0, column=column, padx=S["lg"], pady=(S["sm"], 0)
            )
            self.app.label(versions, f"v{value}", font=self.app.font_bold).grid(
                row=1, column=column, padx=S["lg"], pady=(0, S["sm"])
            )
        status = self.app.label(dialog, "", color="muted", wraplength=330, justify="left")
        status.pack(anchor="w", padx=S["xl"], pady=(S["sm"], 0))
        footer = ctk.CTkFrame(dialog, fg_color="transparent")
        footer.pack(fill="x", padx=S["xl"], pady=(S["sm"], S["lg"]))

        def close(_=None):
            if not self.app.update_in_progress:
                dialog.destroy()

        def failed(error):
            self.app.update_in_progress = False
            cancel.configure(state="normal")
            apply.configure(state="normal")
            status.configure(text=f"อัปเดตไม่สำเร็จ\n{error}")

        def ready(staging):
            try:
                if self.app.busy:
                    raise RuntimeError("กรุณารอให้งาน PDF เสร็จก่อน")
                updates.hand_off(staging)
            except Exception as error:
                shutil.rmtree(staging, ignore_errors=True)
                failed(str(error))
            else:
                self.app.update_in_progress = False
                self.app.close()

        def start():
            if self.app.busy:
                status.configure(text="กรุณารอให้งาน PDF เสร็จก่อน")
                return
            self.app.update_in_progress = True
            apply.configure(state="disabled")
            cancel.configure(state="disabled")
            status.configure(text="กำลังดาวน์โหลดและตรวจ SHA-256…")
            self.run(lambda: updates.stage(update), ready, failed)

        apply = self.app.button(footer, "Update & restart", start, primary=True, width=165)
        apply.pack(side="right")
        cancel = self.app.button(footer, "ภายหลัง", close, width=100)
        cancel.pack(side="right", padx=(0, S["sm"]))
        dialog.protocol("WM_DELETE_WINDOW", close)
        dialog.bind("<Escape>", close)
        dialog.update_idletasks()
        x = root.winfo_rootx() + (root.winfo_width() - dialog.winfo_reqwidth()) // 2
        y = root.winfo_rooty() + (root.winfo_height() - dialog.winfo_reqheight()) // 2
        dialog.geometry(f"+{max(0, x)}+{max(0, y)}")
        dialog.deiconify()
        dialog.wait_visibility()
        dialog.grab_set()
        apply._canvas.focus_set()
