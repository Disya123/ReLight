"""Application entry point: build the QApplication and show the main window."""

from __future__ import annotations

import sys
from PySide6.QtWidgets import QApplication
from .ui.main_window import MainWindow
from .ui import theme


def run(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    app = QApplication(argv)
    app.setApplicationName("ReLight")
    app.setStyleSheet(theme.QSS)
    theme._load_fonts()
    win = MainWindow()
    win.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(run())
