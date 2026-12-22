"""Cửa sổ chính của ứng dụng GetInfo."""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QObject, QSize, QStandardPaths, QThread, QTimer, Qt, Signal, Slot
from PySide6.QtGui import QGuiApplication, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from .collector import APP_VERSION, collect_hardware_info
from .formatter import fmt_scan_clock, format_json, format_report
from .pages import create_pages
from .theme import GREEN, RED, AMBER, build_stylesheet, make_app_icon
from .widgets import (
    BrandMark,
    ElidedLabel,
    LoadingPage,
    NavButton,
    Toast,
    make_button,
    make_label,
)

PAGE_ORDER = ["overview", "cpu", "mainboard", "ram", "gpu", "storage", "os"]

NAV_ITEMS = [
    ("overview", "Tổng quan", "overview"),
    ("cpu", "CPU", "cpu"),
    ("mainboard", "Mainboard", "board"),
    ("ram", "RAM", "ram"),
    ("gpu", "Card đồ họa", "gpu"),
    ("storage", "Lưu trữ", "storage"),
    ("os", "Hệ điều hành", "os"),
]

PAGE_META = {
    "overview": (
        "Tổng quan hệ thống",
        "Thông tin phần cứng chi tiết, sẵn sàng cho việc nâng cấp & định giá máy",
    ),
    "cpu": (
        "Bộ xử lý (CPU)",
        "Tên, kiến trúc, nhân / luồng, xung nhịp và bộ nhớ đệm",
    ),
    "mainboard": (
        "Mainboard & BIOS",
        "Hãng sản xuất, model bo mạch chủ, phiên bản và ngày phát hành BIOS",
    ),
    "ram": (
        "Bộ nhớ RAM",
        "Tổng dung lượng, chi tiết từng khe cắm và khả năng nâng cấp",
    ),
    "gpu": (
        "Card đồ họa (GPU)",
        "Card rời và card onboard: VRAM, driver và độ phân giải hiện tại",
    ),
    "storage": (
        "Ổ cứng & lưu trữ",
        "Model, chuẩn giao tiếp, loại ổ và dung lượng còn trống từng phân vùng",
    ),
    "os": (
        "Hệ điều hành",
        "Tên hệ điều hành, phiên bản, build, kiến trúc và thời gian hoạt động",
    ),
}

STATUS_COLORS = {
    "ready": GREEN,
    "scan": AMBER,
    "error": RED,
    "idle": "#64748B",
}


class ScanWorker(QObject):
    """Chạy quét phần cứng trong QThread để giao diện không bị treo."""

    progress = Signal(int, str)
    finished = Signal(dict)
    failed = Signal(str)

    @Slot()
    def run(self) -> None:
        try:
            data = collect_hardware_info(lambda percent, message: self.progress.emit(int(percent), str(message)))
            self.finished.emit(data)
        except Exception as exc:  # pragma: no cover - phòng hờ lỗi ngoài dự kiến
            self.failed.emit(str(exc))


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self._data: dict | None = None
        self._scanning = False
        self._thread: QThread | None = None
        self._worker: ScanWorker | None = None
        self._current_key = "overview"
        self.nav_buttons: dict[str, NavButton] = {}
        self.pages = {}

        self.setWindowTitle("GetInfo — Thông tin phần cứng máy tính")
        self.setWindowIcon(make_app_icon())
        self.setMinimumSize(1120, 680)

        # Kích thước ban đầu vừa với màn hình hiện tại.
        screen = QApplication.primaryScreen()
        target_w, target_h = 1380, 880
        if screen is not None:
            avail = screen.availableGeometry()
            target_w = max(1120, min(target_w, avail.width() - 60))
            target_h = max(680, min(target_h, avail.height() - 70))
        self.resize(target_w, target_h)

        self._build_ui()
        self._apply_scanning_state(False)
        QTimer.singleShot(80, self.start_scan)

    # ------------------------------------------------------------------
    # UI
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        central = QWidget()
        central.setObjectName("root")
        self.setCentralWidget(central)
        self._central = central
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ---------------- Sidebar ----------------
        sidebar = QWidget()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(238)
        sb = QVBoxLayout(sidebar)
        sb.setContentsMargins(16, 22, 16, 16)
        sb.setSpacing(4)

        brand_row = QHBoxLayout()
        brand_row.setContentsMargins(4, 0, 0, 0)
        brand_row.setSpacing(11)
        brand_row.addWidget(BrandMark(42), 0, Qt.AlignmentFlag.AlignVCenter)
        brand_text = QVBoxLayout()
        brand_text.setContentsMargins(0, 0, 0, 0)
        brand_text.setSpacing(0)
        brand_text.addWidget(make_label("GetInfo", "brandName"))
        brand_text.addWidget(make_label("HARDWARE INSPECTOR", "brandSub"))
        brand_row.addLayout(brand_text, 1)
        sb.addLayout(brand_row)
        sb.addSpacing(22)
        sb.addWidget(make_label("PHẦN CỨNG", "navSection"))
        sb.addSpacing(4)

        for key, label, icon_name in NAV_ITEMS:
            button = NavButton(label, icon_name)
            button.clicked.connect(lambda checked=False, k=key: self.show_page(k))
            self.nav_buttons[key] = button
            sb.addWidget(button)

        sb.addStretch(1)

        status_box = QFrame()
        status_box.setObjectName("statusBox")
        status_layout = QVBoxLayout(status_box)
        status_layout.setContentsMargins(12, 10, 12, 11)
        status_layout.setSpacing(3)
        status_top = QHBoxLayout()
        status_top.setContentsMargins(0, 0, 0, 0)
        status_top.setSpacing(6)
        self.status_dot = QLabel("●")
        self.status_dot.setStyleSheet("color: #64748B; font-size: 12pt;")
        self.status_dot.setFixedWidth(14)
        status_top.addWidget(self.status_dot)
        self.status_title = make_label("Sẵn sàng", "statusTitle")
        status_top.addWidget(self.status_title, 1)
        status_layout.addLayout(status_top)
        self.status_line1 = make_label("Chưa quét", "statusDetail", wrap=True)
        self.status_line2 = make_label("", "statusDetail", wrap=True)
        status_layout.addWidget(self.status_line1)
        status_layout.addWidget(self.status_line2)
        sb.addWidget(status_box)
        sb.addSpacing(8)
        version_label = make_label(f"GetInfo v{APP_VERSION}  •  Windows", "brandVersion", align=Qt.AlignmentFlag.AlignHCenter)
        sb.addWidget(version_label)
        root.addWidget(sidebar)

        # ---------------- Main area ----------------
        main = QWidget()
        main.setObjectName("mainArea")
        main_layout = QVBoxLayout(main)
        main_layout.setContentsMargins(28, 20, 24, 18)
        main_layout.setSpacing(14)

        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(10)
        title_col = QVBoxLayout()
        title_col.setContentsMargins(0, 0, 0, 0)
        title_col.setSpacing(2)
        self.page_title = ElidedLabel("Tổng quan hệ thống", "pageTitle")
        self.page_subtitle = ElidedLabel(PAGE_META["overview"][1], "pageSubtitle")
        title_col.addWidget(self.page_title)
        title_col.addWidget(self.page_subtitle)
        header.addLayout(title_col, 1)
        header.addSpacing(4)

        self.refresh_btn = make_button(
            "Quét lại", "primaryButton", "refresh",
            tooltip="Quét lại toàn bộ thông tin phần cứng (F5)",
        )
        self.copy_btn = make_button(
            "Copy tất cả", "copyButton", "copy",
            tooltip="Copy toàn bộ thông tin dạng văn bản để gửi cho người khác (Ctrl+Shift+C)",
        )
        self.txt_btn = make_button(
            "Xuất TXT", "secondaryButton", "file_text",
            tooltip="Lưu báo cáo văn bản (.txt) (Ctrl+S)",
        )
        self.json_btn = make_button(
            "Xuất JSON", "secondaryButton", "braces",
            tooltip="Lưu toàn bộ dữ liệu chi tiết (.json) (Ctrl+Shift+S)",
        )
        self.refresh_btn.setMinimumWidth(112)
        self.copy_btn.setMinimumWidth(132)
        self.txt_btn.setMinimumWidth(110)
        self.json_btn.setMinimumWidth(114)
        self.refresh_btn.clicked.connect(self.start_scan)
        self.copy_btn.clicked.connect(self.copy_all)
        self.txt_btn.clicked.connect(self.export_txt)
        self.json_btn.clicked.connect(self.export_json)
        for button in (self.refresh_btn, self.copy_btn, self.txt_btn, self.json_btn):
            header.addWidget(button, 0, Qt.AlignmentFlag.AlignVCenter)
        main_layout.addLayout(header)

        self.stack = QStackedWidget()
        self.loading_page = LoadingPage()
        self.loading_page.retry_clicked.connect(self.start_scan)
        self.stack.addWidget(self.loading_page)

        self.pages = create_pages()
        for key in PAGE_ORDER:
            self.stack.addWidget(self.pages[key])
        self.pages["overview"].navigate.connect(self.show_page)
        main_layout.addWidget(self.stack, 1)
        root.addWidget(main, 1)

        # Toast phủ lên nội dung, nằm giữa mép dưới cửa sổ.
        self.toast = Toast(central)

        # Phím tắt
        self._shortcuts: list[QShortcut] = []
        for sequence, callback in (
            ("F5", self.start_scan),
            ("Ctrl+Shift+C", self.copy_all),
            ("Ctrl+S", self.export_txt),
            ("Ctrl+Shift+S", self.export_json),
        ):
            shortcut = QShortcut(QKeySequence(sequence), self)
            shortcut.setContext(Qt.ShortcutContext.ApplicationShortcut)
            shortcut.activated.connect(callback)
            self._shortcuts.append(shortcut)

        self._update_header("overview")
        self._central.setFocus()

    # ------------------------------------------------------------------
    # Điều hướng
    # ------------------------------------------------------------------
    def show_page(self, key: str) -> None:
        if key not in self.pages:
            return
        self._current_key = key
        self._update_header(key)
        if self._data is not None:
            self.stack.setCurrentIndex(1 + PAGE_ORDER.index(key))
            page = self.pages[key]
            QTimer.singleShot(0, lambda p=page: p.verticalScrollBar().setValue(0))

    def _update_header(self, key: str) -> None:
        title, subtitle = PAGE_META.get(key, ("", ""))
        self.page_title.set_full_text(title)
        self.page_subtitle.set_full_text(subtitle)
        for nav_key, button in self.nav_buttons.items():
            button.setChecked(nav_key == key)

    # ------------------------------------------------------------------
    # Trạng thái & quét dữ liệu
    # ------------------------------------------------------------------
    def _set_status(self, kind: str, title: str, line1: str | None = None, line2: str | None = None) -> None:
        color = STATUS_COLORS.get(kind, STATUS_COLORS["idle"])
        self.status_dot.setStyleSheet(f"color: {color}; font-size: 12pt;")
        self.status_title.setText(title)
        if line1 is not None:
            self.status_line1.setText(line1)
        if line2 is not None:
            self.status_line2.setText(line2)

    def _apply_scanning_state(self, scanning: bool) -> None:
        has_data = self._data is not None
        self.refresh_btn.setEnabled(not scanning)
        self.refresh_btn.setText("Đang quét..." if scanning else "Quét lại")
        self.copy_btn.setEnabled(has_data and not scanning)
        self.txt_btn.setEnabled(has_data and not scanning)
        self.json_btn.setEnabled(has_data and not scanning)
        for button in self.nav_buttons.values():
            button.setEnabled(has_data)

    def start_scan(self) -> None:
        if self._scanning:
            return
        if self._thread is not None and self._thread.isRunning():
            return
        self._scanning = True
        self.toast.dismiss()
        self._apply_scanning_state(True)
        self._set_status("scan", "Đang quét...", "Đang đọc thông tin phần cứng...", "Vui lòng đợi trong giây lát")
        if self._data is None:
            self.loading_page.reset_loading()
            self.stack.setCurrentIndex(0)

        self._thread = QThread(self)
        self._worker = ScanWorker()
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.progress.connect(self._on_progress)
        self._worker.finished.connect(self._on_scan_finished)
        self._worker.failed.connect(self._on_scan_failed)
        self._worker.finished.connect(self._thread.quit)
        self._worker.failed.connect(self._thread.quit)
        self._worker.finished.connect(self._worker.deleteLater)
        self._worker.failed.connect(self._worker.deleteLater)
        self._thread.finished.connect(self._on_thread_finished)
        self._thread.finished.connect(self._thread.deleteLater)
        self._thread.start()

    @Slot(int, str)
    def _on_progress(self, percent: int, message: str) -> None:
        self.loading_page.set_progress(percent, message)
        if self._scanning:
            self.status_line1.setText(f"{percent}%  •  {message}")

    @Slot(dict)
    def _on_scan_finished(self, data: dict) -> None:
        self._data = data
        for page in self.pages.values():
            page.update_data(data)
        self.loading_page.spinner.stop()

        meta = data.get("meta", {})
        scan_clock = fmt_scan_clock(meta.get("scanned_at"))
        scan_secs = meta.get("scan_seconds")
        time_text = f"Thời gian: {scan_secs:.2f} giây" if scan_secs is not None else ""
        self._set_status("ready", "Sẵn sàng", f"Quét lúc {scan_clock}", time_text)

        if self.stack.currentIndex() == 0:
            self.show_page("overview")
        else:
            self.show_page(self._current_key)

    @Slot(str)
    def _on_scan_failed(self, message: str) -> None:
        self.loading_page.show_error(message or "Đã xảy ra lỗi không xác định khi quét phần cứng.")
        self._set_status("error", "Quét thất bại", "Không thể hoàn tất quét phần cứng", "Nhấn “Thử lại” để quét lại")
        if self._data is None:
            self.toast.dismiss()
            self._current_key = "overview"
            self._update_header("overview")
            self.stack.setCurrentIndex(0)
        else:
            self.toast.show_message("Quét lại thất bại, đang hiển thị dữ liệu cũ", "error")

    @Slot()
    def _on_thread_finished(self) -> None:
        self._scanning = False
        self._thread = None
        self._worker = None
        self._apply_scanning_state(False)

    # ------------------------------------------------------------------
    # Copy & xuất file
    # ------------------------------------------------------------------
    def copy_all(self) -> None:
        if not self._data:
            return
        try:
            report = format_report(self._data)
            clipboard = QGuiApplication.clipboard()
            clipboard.setText(report)
            self.toast.show_message("Đã copy toàn bộ thông tin vào clipboard")
        except Exception as exc:
            self.toast.show_message(f"Không thể copy: {exc}", "error", 3600)

    def _default_export_path(self, extension: str) -> str:
        meta = (self._data or {}).get("meta", {})
        hostname = re.sub(r"[^A-Za-z0-9._-]+", "-", str(meta.get("hostname") or "may-tinh")).strip("-") or "may-tinh"
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        try:
            stamp = datetime.fromisoformat(meta.get("scanned_at", "")).strftime("%Y%m%d-%H%M%S")
        except (ValueError, TypeError):
            pass
        base_dir = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation) or str(Path.home())
        return str(Path(base_dir) / f"cau-hinh-{hostname}-{stamp}.{extension}")

    def export_txt(self) -> None:
        if not self._data:
            return
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Xuất báo cáo TXT",
            self._default_export_path("txt"),
            "Tệp văn bản (*.txt)",
        )
        if not path:
            return
        target = Path(path)
        if not str(target).lower().endswith(".txt"):
            target = Path(str(target) + ".txt")
        try:
            target.write_text(format_report(self._data), encoding="utf-8-sig")
        except OSError as exc:
            QMessageBox.critical(self, "Lỗi xuất file", f"Không thể ghi file:\n{exc}")
            self.toast.show_message("Xuất file TXT thất bại", "error")
            return
        self.toast.show_message(f"Đã xuất TXT: {target.name}", "success", 3400)

    def export_json(self) -> None:
        if not self._data:
            return
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Xuất dữ liệu JSON",
            self._default_export_path("json"),
            "Tệp JSON (*.json)",
        )
        if not path:
            return
        target = Path(path)
        if not str(target).lower().endswith(".json"):
            target = Path(str(target) + ".json")
        try:
            target.write_text(format_json(self._data), encoding="utf-8")
        except OSError as exc:
            QMessageBox.critical(self, "Lỗi xuất file", f"Không thể ghi file:\n{exc}")
            self.toast.show_message("Xuất file JSON thất bại", "error")
            return
        self.toast.show_message(f"Đã xuất JSON: {target.name}", "success", 3400)

    # ------------------------------------------------------------------
    # Sự kiện cửa sổ
    # ------------------------------------------------------------------
    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        if hasattr(self, "toast"):
            self.toast.reposition()

    def closeEvent(self, event) -> None:  # noqa: N802
        thread = self._thread
        if thread is not None and thread.isRunning():
            thread.quit()
            thread.wait(8000)
        super().closeEvent(event)
