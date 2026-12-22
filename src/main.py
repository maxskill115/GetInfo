"""GetInfo — Ứng dụng desktop quét thông tin phần cứng Windows.

Chạy ứng dụng:
    python main.py
"""

from __future__ import annotations

import ctypes
import sys


def _configure_windows() -> None:
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("GetInfo.HardwareInspector.1")
    except Exception:
        pass


def main() -> int:
    _configure_windows()

    # Bật HiDPI trước khi tạo QApplication.
    try:
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QGuiApplication

        QGuiApplication.setHighDpiScaleFactorRoundingPolicy(
            Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
        )
    except Exception:
        pass

    from PySide6.QtGui import QFont
    from PySide6.QtWidgets import QApplication

    from getinfo import __version__
    from getinfo.main_window import MainWindow
    from getinfo.theme import build_stylesheet, make_app_icon

    app = QApplication(sys.argv)
    app.setApplicationName("GetInfo")
    app.setApplicationDisplayName("GetInfo")
    app.setOrganizationName("GetInfo")
    app.setApplicationVersion(__version__)
    app.setWindowIcon(make_app_icon())
    app.setStyle("Fusion")
    app.setFont(QFont("Segoe UI", 10))
    app.setStyleSheet(build_stylesheet())

    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
