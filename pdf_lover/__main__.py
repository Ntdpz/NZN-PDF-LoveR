"""Module entrypoint. Divert frozen workers before importing Tk."""
import multiprocessing
import sys


def main():
    multiprocessing.freeze_support()
    args = sys.argv[1:]
    tool = None
    self_test_report = None
    if len(args) == 2 and args[0] == "--self-test":
        self_test_report = args[1]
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
        window.mainloop()


if __name__ == "__main__":
    main()
