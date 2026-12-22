"""Chụp ảnh full-height các tab và worker xuất báo cáo (PNG / PDF) trong QThread.

Lưu ý kỹ thuật: việc render ``QWidget`` phải thực hiện trên GUI thread (Qt yêu
cầu), nên ảnh được chụp ở GUI thread dưới dạng PNG bytes; toàn bộ công việc
nặng còn lại (ghi file PNG, dàn trang PDF bằng ReportLab/Pillow) chạy trong
``ExportWorker`` trên QThread riêng để giao diện không bao giờ bị treo.
"""

from __future__ import annotations

import io
import os
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Any

from PySide6.QtCore import QBuffer, QIODevice, QObject, QPoint, QStandardPaths, Signal, Slot
from PySide6.QtGui import QColor, QPainter, QPixmap, QRegion
from PySide6.QtWidgets import QApplication

from . import APP_NAME
from .reporting import (
    MODE_PRO,
    MODE_STANDARD,
    build_text_pdf,
    build_visual_pdf,
)

# (key, tiêu đề tab, tên file PNG)
PAGE_EXPORT_ORDER: list[tuple[str, str, str]] = [
    ("overview", "Tổng quan", "GetInfo_Overview.png"),
    ("cpu", "CPU", "GetInfo_CPU.png"),
    ("mainboard", "Mainboard & BIOS", "GetInfo_Mainboard.png"),
    ("ram", "RAM", "GetInfo_RAM.png"),
    ("gpu", "Card đồ họa (GPU)", "GetInfo_GPU.png"),
    ("storage", "Lưu trữ", "GetInfo_Storage.png"),
    ("os", "Hệ điều hành", "GetInfo_OS.png"),
]

EXPORT_PNG = "png"
EXPORT_VISUAL_PDF = "visual_pdf"
EXPORT_TEXT_PDF = "text_pdf"


def reports_root() -> Path:
    """Thư mục Reports mặc định: Documents/GetInfo/Reports."""
    base = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation) or str(Path.home())
    return Path(base) / APP_NAME / "Reports"


def images_folder_name(moment: datetime | None = None) -> str:
    moment = moment or datetime.now()
    return f"Images_{moment.strftime('%Y%m%d_%H%M%S')}"


def open_in_file_manager(path: str | Path, select_file: bool = False) -> bool:
    """Mở thư mục chứa ``path`` trong Windows Explorer (hoặc trình quản lý tệp mặc định).

    - ``path`` là thư mục → mở thư mục đó.
    - ``path`` là tệp → mở thư mục cha; nếu ``select_file=True`` thì bôi đen tệp trong Explorer.
    """
    target = Path(path)
    try:
        if not target.exists():
            return False
    except OSError:
        return False

    if os.name == "nt":
        try:
            if select_file and target.is_file():
                # Dùng chuỗi lệnh để Explorer hiểu đúng /select,"đường dẫn có khoảng trắng".
                subprocess.Popen(f'explorer /select,"{target}"')
            else:
                folder = target if target.is_dir() else target.parent
                os.startfile(str(folder))  # type: ignore[attr-defined]
            return True
        except Exception:
            pass

    try:
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices

        folder = target if target.is_dir() else target.parent
        return bool(QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder))))
    except Exception:
        return False


def capture_page_png(page: Any, scale: float = 2.0) -> bytes:
    """Chụp toàn bộ chiều cao nội dung của trang (content widget bên trong QScrollArea).

    Không dùng ``page.grab()`` trên viewport hiện tại; thay vào đó resize content
    widget tới ``sizeHint()`` thực và render trực tiếp vào QPixmap full-height.
    """
    content = page.content
    layout = content.layout()
    if layout is not None:
        layout.activate()

    viewport_w = page.viewport().width() if hasattr(page, "viewport") else 0
    width = max(int(viewport_w), int(content.width()), 960)
    original_size = content.size()

    content.resize(width, max(1, content.height()))
    if layout is not None:
        layout.activate()
    hint = content.sizeHint()
    height = max(int(content.height()), int(hint.height()), 240)
    if layout is not None:
        height = max(height, int(layout.sizeHint().height()), int(layout.totalHeightForWidth(width) or 0))
    # Word-wrap label đôi khi cần thêm một vòng layout để chiều cao ổn định.
    content.resize(width, height)
    if layout is not None:
        layout.activate()
        height = max(height, int(layout.sizeHint().height()), int(layout.totalHeightForWidth(width) or 0), int(content.sizeHint().height()))
    height = max(240, min(height, 20000))
    content.resize(width, height)
    if layout is not None:
        layout.activate()

    try:
        pixel_w = max(1, int(round(width * scale)))
        pixel_h = max(1, int(round(height * scale)))
        pixmap = QPixmap(pixel_w, pixel_h)
        pixmap.fill(QColor("#0B1220"))
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        painter.scale(scale, scale)
        content.render(painter, QPoint(0, 0), QRegion(0, 0, width, height))
        painter.end()
        image = pixmap.toImage()
        buffer = QBuffer()
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        image.save(buffer, "PNG")
        data = bytes(buffer.data())
        buffer.close()
        return data
    finally:
        # Trả content về kích thước ban đầu để QScrollArea tiếp tục quản lý bình thường.
        try:
            content.resize(original_size)
            content.updateGeometry()
        except Exception:
            pass


def capture_all_pages(stack: Any, pages: dict[str, Any], progress_cb=None) -> list[tuple[str, str, bytes]]:
    """Chụp lần lượt tất cả các tab theo đúng chế độ hiện tại (GUI thread).

    Trả về danh sách ``(key, tiêu đề, png_bytes)``.

    Lưu ý: KHÔNG được gọi ``setUpdatesEnabled(False)`` trên cửa sổ trong lúc
    render — Qt sẽ bỏ qua việc vẽ và ``QWidget.render()`` trả về ảnh trống chỉ
    có nền (lỗi đã gặp ở bản v1.1.0).
    """
    results: list[tuple[str, str, bytes]] = []
    current = stack.currentWidget()
    total = len(PAGE_EXPORT_ORDER)
    try:
        for idx, (key, title, _filename) in enumerate(PAGE_EXPORT_ORDER, start=1):
            page = pages.get(key)
            if page is None:
                continue
            stack.setCurrentWidget(page)
            QApplication.processEvents()
            page.verticalScrollBar().setValue(0)
            QApplication.processEvents()
            data = capture_page_png(page)
            results.append((key, title, data))
            if progress_cb is not None:
                try:
                    progress_cb(idx, total, title)
                except Exception:
                    pass
    finally:
        if current is not None:
            stack.setCurrentWidget(current)
        QApplication.processEvents()
    return results


class ExportWorker(QObject):
    """Worker chạy trong QThread: ghi PNG / dựng PDF ReportLab."""

    progress = Signal(int, str)
    finished = Signal(dict)
    failed = Signal(str)

    def __init__(self, job: dict[str, Any]) -> None:
        super().__init__()
        self.job = job

    def _emit(self, percent: int, message: str) -> None:
        self.progress.emit(int(percent), str(message))

    @Slot()
    def run(self) -> None:
        try:
            kind = self.job.get("kind")
            data = self.job.get("data") or {}
            mode = self.job.get("mode") or MODE_PRO
            if mode not in (MODE_STANDARD, MODE_PRO):
                mode = MODE_PRO
            if kind == EXPORT_PNG:
                folder = Path(self.job["output_dir"])
                folder.mkdir(parents=True, exist_ok=True)
                images: list[tuple[str, str, bytes]] = self.job.get("images") or []
                total = max(1, len(images))
                for idx, (_key, _title, png_bytes) in enumerate(images, start=1):
                    filename = next((f for k, _t, f in PAGE_EXPORT_ORDER if k == _key), f"GetInfo_{_key}.png")
                    self._emit(35 + int(55 * idx / total), f"Đang lưu ảnh {filename}...")
                    (folder / filename).write_bytes(png_bytes)
                self.finished.emit({
                    "kind": EXPORT_PNG,
                    "path": str(folder),
                    "count": len(images),
                    "mode": mode,
                })
                self._emit(100, "Hoàn tất xuất ảnh PNG")
                return

            if kind == EXPORT_VISUAL_PDF:
                output = Path(self.job["output_path"])
                images = self.job.get("images") or []
                visual_images = [(title, png_bytes) for _key, title, png_bytes in images]
                build_visual_pdf(
                    data, mode, visual_images, output,
                    progress=lambda pct, msg: self._emit(35 + int(60 * pct / 100), msg),
                )
                self.finished.emit({"kind": EXPORT_VISUAL_PDF, "path": str(output), "mode": mode})
                return

            if kind == EXPORT_TEXT_PDF:
                output = Path(self.job["output_path"])
                build_text_pdf(
                    data, mode, output,
                    progress=lambda pct, msg: self._emit(5 + int(90 * pct / 100), msg),
                )
                self.finished.emit({"kind": EXPORT_TEXT_PDF, "path": str(output), "mode": mode})
                return

            self.failed.emit(f"Loại xuất không hỗ trợ: {kind}")
        except Exception as exc:  # pragma: no cover - phòng hờ lỗi I/O / ReportLab
            self.failed.emit(str(exc))
