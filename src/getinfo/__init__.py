"""GetInfo - Ứng dụng quét thông tin phần cứng Windows.

Phiên bản 1.1.3:
    pip install PySide6 psutil reportlab pillow

Chạy ứng dụng:
    python main.py
"""

from __future__ import annotations

APP_NAME = "GetInfo"
VERSION = "1.1.3"
__version__ = VERSION
WINDOW_TITLE = f"{APP_NAME} v{VERSION} - Windows Hardware Diagnostic"
MUTEX_NAME = f"Global\\{APP_NAME}_SingleInstance_Mutex"

__all__ = ["APP_NAME", "VERSION", "__version__", "WINDOW_TITLE", "MUTEX_NAME"]
