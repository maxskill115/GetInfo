"""GetInfo v1.1.0 — Ứng dụng desktop quét thông tin phần cứng Windows.

Cài đặt thư viện phụ thuộc:
    pip install PySide6 psutil reportlab pillow

Chạy ứng dụng:
    python main.py
"""

from __future__ import annotations

import atexit
import ctypes
import sys

from getinfo import APP_NAME, MUTEX_NAME, VERSION, WINDOW_TITLE
from getinfo.single_instance import SingleInstanceGuard, bring_existing_to_front


def _configure_windows() -> None:
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            f"{APP_NAME}.HardwareInspector.{VERSION}"
        )
    except Exception:
        pass


def main() -> int:
    _configure_windows()

    # --- Cơ chế Mutex chống chạy trùng (single instance) ---
    guard = SingleInstanceGuard(MUTEX_NAME)
    if not guard.acquire():
        # Đã có GetInfo đang chạy -> đưa cửa sổ cũ lên trước rồi thoát ngay.
        bring_existing_to_front(WINDOW_TITLE)
        return 0
    atexit.register(guard.release)

    try:
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QFont, QGuiApplication
        from PySide6.QtWidgets import QApplication
    except Exception as exc:  # pragma: no cover
        print(
            "GetInfo cần PySide6. Hãy chạy:\n"
            "    pip install PySide6 psutil reportlab pillow\n"
            f"Chi tiết: {exc}",
            file=sys.stderr,
        )
        guard.release()
        return 1

    # Bật HiDPI trước khi tạo QApplication.
    try:
        QGuiApplication.setHighDpiScaleFactorRoundingPolicy(
            Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
        )
    except Exception:
        pass

    from getinfo.main_window import MainWindow
    from getinfo.theme import build_stylesheet, make_app_icon

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(f"{APP_NAME} v{VERSION}")
    app.setOrganizationName(APP_NAME)
    app.setApplicationVersion(VERSION)
    app.setWindowIcon(make_app_icon())
    app.setStyle("Fusion")
    app.setFont(QFont("Segoe UI", 10))
    app.setStyleSheet(build_stylesheet())

    window = MainWindow(instance_guard=guard)
    window.setWindowTitle(WINDOW_TITLE)
    window.show()
    try:
        return app.exec()
    finally:
        guard.release()


if __name__ == "__main__":
    raise SystemExit(main())
