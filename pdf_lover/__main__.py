"""Module entrypoint. Divert frozen workers before importing Tk."""
import multiprocessing
import sys


def main():
    multiprocessing.freeze_support()
    args = sys.argv[1:]
    tool = None
    self_test_report = None
    update_ready = None
    if len(args) == 2 and args[0] == "--self-test":
        self_test_report = args[1]
    elif len(args) == 2 and args[0] == "--update-ready":
        from pathlib import Path

        update_ready = Path(args[1])
    elif args:
        from argparse import ArgumentParser
        from pdf_lover.features.registry import PAGE_FACTORIES

        parser = ArgumentParser(prog="pdf-lover")
        parser.add_argument("--tool", choices=PAGE_FACTORIES, help="Open a tool directly")
        tool = parser.parse_args(args).tool

    import customtkinter as ctk
    from pdf_lover.app import App
    ctk.set_appearance_mode("light")
    window = ctk.CTk()
    if self_test_report is not None:
        from pdf_lover.diagnostics.self_test import run
        run(window, App, self_test_report)
    else:
        App(window, initial_tool=tool)
        if update_ready is not None:
            from pdf_lover.version import VERSION

            def confirm_startup():
                if window.winfo_viewable():
                    # Publish only after the UI has entered its event loop and is visible.
                    temporary = update_ready.with_suffix(".tmp")
                    temporary.write_text(VERSION, encoding="ascii")
                    temporary.replace(update_ready)
                else:
                    window.after(500, confirm_startup)

            window.after(1500, confirm_startup)
        window.mainloop()


if __name__ == "__main__":
    main()
