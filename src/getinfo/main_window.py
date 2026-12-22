"""Cửa sổ chính của ứng dụng GetInfo v1.1.3."""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, QSettings, QSize, QStandardPaths, QThread, QTimer, Qt, Signal, Slot
from PySide6.QtGui import QGuiApplication, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QHBoxLayout,
    QMainWindow,
    QMenu,
    QMessageBox,
    QProgressBar,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from . import APP_NAME, VERSION, WINDOW_TITLE
from .collector import collect_hardware_info
from .exporter import (
    EXPORT_PNG,
    EXPORT_TEXT_PDF,
    EXPORT_VISUAL_PDF,
    ExportWorker,
    capture_all_pages,
    images_folder_name,
    open_in_file_manager,
    reports_root,
)
from .formatter import fmt_scan_clock, format_json, format_report
from .pages import create_pages
from .reporting import MODE_LABELS, MODE_PRO, MODE_STANDARD, format_markdown
from .theme import icon, make_app_icon
from .widgets import (
    BrandMark,
    ElidedLabel,
    LoadingPage,
    ModeToggle,
    NavButton,
    StatusCard,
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
    def __init__(self, instance_guard: Any = None) -> None:
        super().__init__()
        self._data: dict[str, Any] | None = None
        self._scanning = False
        self._exporting = False
        self._thread: QThread | None = None
        self._worker: ScanWorker | None = None
        self._export_thread: QThread | None = None
        self._export_worker: ExportWorker | None = None
        self._current_key = "overview"
        self._mode = MODE_PRO
        self._settings = QSettings("GetInfo", "GetInfo")
        saved_mode = str(self._settings.value("mode", MODE_PRO) or MODE_PRO)
        if saved_mode in (MODE_STANDARD, MODE_PRO):
            self._mode = saved_mode
        self.instance_guard = instance_guard
        self.nav_buttons: dict[str, NavButton] = {}
        self.pages = {}
        self._last_export_path: str | None = None

        self.setWindowTitle(WINDOW_TITLE)
        self.setWindowIcon(make_app_icon())
        self.setMinimumSize(1160, 700)

        # Kích thước ban đầu vừa với màn hình hiện tại.
        screen = QApplication.primaryScreen()
        target_w, target_h = 1420, 900
        if screen is not None:
            avail = screen.availableGeometry()
            target_w = max(1160, min(target_w, avail.width() - 60))
            target_h = max(700, min(target_h, avail.height() - 70))
        self.resize(target_w, target_h)

        self._build_ui()
        self._apply_busy_state()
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
        brand_text.addWidget(make_label(APP_NAME, "brandName"))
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

        self.status_card = StatusCard()
        self.status_card.set_state("idle", "Sẵn sàng", detail="Chưa có dữ liệu quét")
        sb.addWidget(self.status_card)
        sb.addSpacing(10)
        version_label = make_label(f"{APP_NAME} v{VERSION}  •  Windows", "brandVersion", align=Qt.AlignmentFlag.AlignHCenter)
        sb.addWidget(version_label)
        root.addWidget(sidebar)

        # ---------------- Main area ----------------
        main = QWidget()
        main.setObjectName("mainArea")
        main_layout = QVBoxLayout(main)
        main_layout.setContentsMargins(28, 20, 24, 18)
        main_layout.setSpacing(10)

        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(8)
        title_col = QVBoxLayout()
        title_col.setContentsMargins(0, 0, 0, 0)
        title_col.setSpacing(2)
        self.page_title = ElidedLabel("Tổng quan hệ thống", "pageTitle")
        self.page_subtitle = ElidedLabel(PAGE_META["overview"][1], "pageSubtitle")
        title_col.addWidget(self.page_title)
        title_col.addWidget(self.page_subtitle)
        header.addLayout(title_col, 1)
        header.addSpacing(4)

        # Toggle Switch Standard / Pro đặt cạnh nút Quét lại
        self.mode_toggle = ModeToggle(checked=self._mode == MODE_PRO)
        self.mode_toggle.toggled.connect(self._on_mode_toggled)
        header.addWidget(self.mode_toggle, 0, Qt.AlignmentFlag.AlignVCenter)

        self.refresh_btn = make_button(
            "Quét lại", "primaryButton", "refresh",
            tooltip="Quét lại toàn bộ thông tin phần cứng (F5)",
        )
        self.copy_btn = make_button(
            "Copy tất cả", "copyButton", "copy",
            tooltip="Copy toàn bộ thông tin dạng Markdown theo đúng chế độ đang xem (Ctrl+Shift+C)",
        )
        self.export_btn = make_button(
            "Xuất báo cáo", "secondaryButton", "download",
            tooltip="Xuất báo cáo theo đúng chế độ đang xem (PNG, PDF trực quan, PDF văn bản, TXT, JSON)",
        )
        self.export_btn.setMinimumWidth(132)
        self.refresh_btn.setMinimumWidth(102)
        self.copy_btn.setMinimumWidth(114)
        self.refresh_btn.clicked.connect(self.start_scan)
        self.copy_btn.clicked.connect(self.copy_all)

        self.export_menu = QMenu(self)
        self._act_png = self.export_menu.addAction(icon("image", "#C7D7EA", 16), "Ảnh PNG theo từng tab (full-height)")
        self._act_visual_pdf = self.export_menu.addAction(icon("file_text", "#C7D7EA", 16), "PDF trực quan (Visual PDF)")
        self._act_text_pdf = self.export_menu.addAction(icon("file_text", "#C7D7EA", 16), "PDF văn bản / bảng biểu (Text PDF)")
        self.export_menu.addSeparator()
        self._act_txt = self.export_menu.addAction(icon("file_text", "#C7D7EA", 16), "Văn bản TXT")
        self._act_json = self.export_menu.addAction(icon("braces", "#C7D7EA", 16), "Dữ liệu JSON")
        self.export_menu.addSeparator()
        self._act_open_reports = self.export_menu.addAction(
            icon("folder", "#C7D7EA", 16), "Mở thư mục báo cáo (Reports)"
        )
        self._act_png.triggered.connect(self.export_images_png)
        self._act_visual_pdf.triggered.connect(self.export_visual_pdf)
        self._act_text_pdf.triggered.connect(self.export_text_pdf)
        self._act_txt.triggered.connect(self.export_txt)
        self._act_json.triggered.connect(self.export_json)
        self._act_open_reports.triggered.connect(self.open_reports_folder)
        self.export_btn.setMenu(self.export_menu)

        for button in (self.refresh_btn, self.copy_btn, self.export_btn):
            header.addWidget(button, 0, Qt.AlignmentFlag.AlignVCenter)
        main_layout.addLayout(header)

        # --- Thanh tiến trình + thông báo trạng thái từng bước ---
        self.progress_row = QWidget()
        progress_layout = QHBoxLayout(self.progress_row)
        progress_layout.setContentsMargins(0, 0, 0, 2)
        progress_layout.setSpacing(10)
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setFixedHeight(6)
        self.progress_bar.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.progress_label = make_label("", "sectionHint")
        self.progress_label.setMinimumWidth(280)
        self.progress_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        progress_layout.addWidget(self.progress_bar, 1)
        progress_layout.addWidget(self.progress_label, 0)
        self.progress_row.hide()
        main_layout.addWidget(self.progress_row)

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
            ("Ctrl+Shift+I", self.export_images_png),
            ("Ctrl+Shift+P", self.export_visual_pdf),
            ("Ctrl+Shift+T", self.export_text_pdf),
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
    # Chế độ Standard / Pro
    # ------------------------------------------------------------------
    @Slot(bool)
    def _on_mode_toggled(self, is_pro: bool) -> None:
        mode = MODE_PRO if is_pro else MODE_STANDARD
        if mode == self._mode:
            return
        self._mode = mode
        try:
            self._settings.setValue("mode", mode)
        except Exception:
            pass
        if self._data is not None:
            for page in self.pages.values():
                page.set_mode(mode)
            self.show_page(self._current_key)
        self.toast.show_message(f"Đã chuyển sang chế độ {MODE_LABELS[mode]}", "info", 2200)

    # ------------------------------------------------------------------
    # Trạng thái & quét dữ liệu
    # ------------------------------------------------------------------
    def _set_status(
        self,
        kind: str,
        title: str,
        rows: list[tuple] | None = None,
        detail: str = "",
        *,
        tooltip: str = "",
        action_text: str | None = None,
        action_callback=None,
    ) -> None:
        self.status_card.set_state(
            kind,
            title,
            rows=rows,
            detail=detail,
            tooltip=tooltip,
            action_text=action_text,
            action_callback=action_callback,
        )

    def _set_progress(self, percent: int, message: str | None = None) -> None:
        self.progress_bar.setValue(max(0, min(100, int(percent))))
        if message is not None:
            self.progress_label.setText(message)

    def _show_progress(self, visible: bool, message: str | None = None) -> None:
        self.progress_row.setVisible(visible)
        if message is not None:
            self.progress_label.setText(message)
        if visible:
            self.progress_bar.setValue(0)

    def _apply_busy_state(self) -> None:
        busy = self._scanning or self._exporting
        has_data = self._data is not None
        self.refresh_btn.setEnabled(not busy)
        self.refresh_btn.setText("Đang quét..." if self._scanning else "Quét lại")
        self.mode_toggle.setEnabled(not busy)
        self.copy_btn.setEnabled(has_data and not busy)
        self.export_btn.setEnabled(has_data and not busy)
        for button in self.nav_buttons.values():
            button.setEnabled(has_data)

    def start_scan(self) -> None:
        if self._scanning or self._exporting:
            return
        if self._thread is not None and self._thread.isRunning():
            return
        self._scanning = True
        self.toast.dismiss()
        self._apply_busy_state()
        self._show_progress(True, "Đang khởi tạo bộ thu thập thông tin...")
        self._set_progress(0, "Đang khởi tạo bộ thu thập thông tin...")
        self._set_status("scan", "Đang quét...", [("Tiến độ", "0%")], "Đang đọc thông tin phần cứng...")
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
        self._set_progress(percent, f"{percent}% • {message}")
        if self._scanning:
            self.status_card.update_row("Tiến độ", f"{percent}%")
            self.status_card.set_detail(message)

    @Slot(dict)
    def _on_scan_finished(self, data: dict) -> None:
        self._data = data
        for page in self.pages.values():
            page.update_data(data, self._mode)
        self.loading_page.spinner.stop()

        meta = data.get("meta", {})
        scan_clock = fmt_scan_clock(meta.get("scanned_at"))
        scan_secs = meta.get("scan_seconds")
        rows: list[tuple] = []
        if scan_clock:
            rows.append(("Lần quét", scan_clock))
        if scan_secs is not None:
            rows.append(("Thời gian", f"{scan_secs:.2f} giây"))
        self._set_status("ready", "Sẵn sàng", rows)
        self._set_progress(100, "Hoàn tất quét phần cứng")
        self.progress_row.setVisible(False)

        if self.stack.currentIndex() == 0:
            self.show_page("overview")
        else:
            self.show_page(self._current_key)

    @Slot(str)
    def _on_scan_failed(self, message: str) -> None:
        self.loading_page.show_error(message or "Đã xảy ra lỗi không xác định khi quét phần cứng.")
        self._set_status("error", "Quét thất bại", detail="Không thể hoàn tất quét phần cứng. Nhấn “Thử lại” để quét lại.")
        self.progress_row.setVisible(False)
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
        self._apply_busy_state()

    # ------------------------------------------------------------------
    # Copy (Markdown theo chế độ đang xem)
    # ------------------------------------------------------------------
    def copy_all(self) -> None:
        if not self._data:
            return
        try:
            report = format_markdown(self._data, self._mode)
            clipboard = QGuiApplication.clipboard()
            clipboard.setText(report)
            self.toast.show_message(f"Đã copy Markdown ({MODE_LABELS[self._mode]}) vào clipboard")
        except Exception as exc:
            self.toast.show_message(f"Không thể copy: {exc}", "error", 3600)

    # ------------------------------------------------------------------
    # Xuất file
    # ------------------------------------------------------------------
    def _safe_hostname(self) -> str:
        meta = (self._data or {}).get("meta", {})
        return re.sub(r"[^A-Za-z0-9._-]+", "-", str(meta.get("hostname") or "may-tinh")).strip("-") or "may-tinh"

    def _default_export_path(self, extension: str, prefix: str = "cau-hinh") -> str:
        meta = (self._data or {}).get("meta", {})
        hostname = self._safe_hostname()
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        try:
            stamp = datetime.fromisoformat(meta.get("scanned_at", "")).strftime("%Y%m%d-%H%M%S")
        except (ValueError, TypeError):
            pass
        base_dir = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation) or str(Path.home())
        return str(Path(base_dir) / f"{prefix}-{hostname}-{stamp}.{extension}")

    def _default_pdf_path(self, kind: str) -> str:
        hostname = self._safe_hostname()
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        tag = "Visual" if kind == EXPORT_VISUAL_PDF else "Text"
        return str(reports_root() / f"{APP_NAME}_{tag}_{hostname}_{self._mode}_{stamp}.pdf")

    def export_txt(self) -> None:
        if not self._data or self._scanning or self._exporting:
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
            target.write_text(format_report(self._data, self._mode), encoding="utf-8-sig")
        except OSError as exc:
            QMessageBox.critical(self, "Lỗi xuất file", f"Không thể ghi file:\n{exc}")
            self.toast.show_message("Xuất file TXT thất bại", "error")
            return
        self._last_export_path = str(target)
        self.toast.show_message(
            f"Đã xuất TXT: {target.name}", "success", 3400,
            action_text="Mở thư mục",
            action_callback=lambda p=str(target): open_in_file_manager(p, select_file=True),
        )

    def export_json(self) -> None:
        if not self._data or self._scanning or self._exporting:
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
        self._last_export_path = str(target)
        self.toast.show_message(
            f"Đã xuất JSON: {target.name}", "success", 3400,
            action_text="Mở thư mục",
            action_callback=lambda p=str(target): open_in_file_manager(p, select_file=True),
        )

    def export_images_png(self) -> None:
        if not self._data or self._scanning or self._exporting:
            return
        self._start_export(EXPORT_PNG)

    def export_visual_pdf(self) -> None:
        if not self._data or self._scanning or self._exporting:
            return
        try:
            reports_root().mkdir(parents=True, exist_ok=True)
        except OSError:
            pass
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Xuất PDF trực quan",
            self._default_pdf_path(EXPORT_VISUAL_PDF),
            "Tệp PDF (*.pdf)",
        )
        if not path:
            return
        target = Path(path)
        if not str(target).lower().endswith(".pdf"):
            target = Path(str(target) + ".pdf")
        self._start_export(EXPORT_VISUAL_PDF, str(target))

    def export_text_pdf(self) -> None:
        if not self._data or self._scanning or self._exporting:
            return
        try:
            reports_root().mkdir(parents=True, exist_ok=True)
        except OSError:
            pass
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Xuất PDF văn bản / bảng biểu",
            self._default_pdf_path(EXPORT_TEXT_PDF),
            "Tệp PDF (*.pdf)",
        )
        if not path:
            return
        target = Path(path)
        if not str(target).lower().endswith(".pdf"):
            target = Path(str(target) + ".pdf")
        self._start_export(EXPORT_TEXT_PDF, str(target))

    def _start_export(self, kind: str, output_path: str | None = None) -> None:
        if not self._data or self._scanning or self._exporting:
            return
        self._exporting = True
        self._apply_busy_state()
        self.toast.dismiss()
        self._show_progress(True, "Đang chuẩn bị xuất báo cáo...")
        self._set_progress(1, "Đang chuẩn bị xuất báo cáo...")
        self._set_status(
            "scan",
            "Đang xuất báo cáo...",
            [("Chế độ", MODE_LABELS[self._mode]), ("Tiến độ", "0%")],
            "Đang chuẩn bị dữ liệu...",
        )

        images: list[tuple[str, str, bytes]] = []
        if kind in (EXPORT_PNG, EXPORT_VISUAL_PDF):
            self._set_progress(2, "Đang chụp ảnh full-height các tab...")
            QApplication.processEvents()
            try:
                images = capture_all_pages(self.stack, self.pages, progress_cb=self._on_capture_progress)
            except Exception as exc:
                self._exporting = False
                self._apply_busy_state()
                self.progress_row.setVisible(False)
                self.toast.show_message(f"Không thể chụp ảnh giao diện: {exc}", "error", 4000)
                self._set_status("error", "Xuất thất bại", detail=f"Không thể chụp ảnh giao diện. {exc}", tooltip=str(exc))
                return
            self._set_progress(33, "Đang khởi tạo tệp xuất...")

        job: dict[str, Any] = {
            "kind": kind,
            "data": self._data,
            "mode": self._mode,
            "images": images,
        }
        if kind == EXPORT_PNG:
            try:
                reports_root().mkdir(parents=True, exist_ok=True)
            except OSError:
                pass
            job["output_dir"] = str(reports_root() / images_folder_name(datetime.now()))
        else:
            job["output_path"] = str(output_path)

        self._export_thread = QThread(self)
        self._export_worker = ExportWorker(job)
        self._export_worker.moveToThread(self._export_thread)
        self._export_thread.started.connect(self._export_worker.run)
        self._export_worker.progress.connect(self._on_export_progress)
        self._export_worker.finished.connect(self._on_export_finished)
        self._export_worker.failed.connect(self._on_export_failed)
        self._export_worker.finished.connect(self._export_thread.quit)
        self._export_worker.failed.connect(self._export_thread.quit)
        self._export_worker.finished.connect(self._export_worker.deleteLater)
        self._export_worker.failed.connect(self._export_worker.deleteLater)
        self._export_thread.finished.connect(self._on_export_thread_finished)
        self._export_thread.finished.connect(self._export_thread.deleteLater)
        self._export_thread.start()

    def open_reports_folder(self) -> None:
        """Mở thư mục Reports (tạo nếu chưa có) trong Windows Explorer."""
        try:
            folder = reports_root()
            folder.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            self.toast.show_message(f"Không thể mở thư mục báo cáo: {exc}", "error", 4000)
            return
        if not open_in_file_manager(folder):
            self.toast.show_message(f"Không thể mở thư mục: {folder}", "error", 3600)

    def _on_capture_progress(self, index: int, total: int, title: str) -> None:
        self._set_progress(2 + int(29 * index / max(1, total)), f"Đang chụp tab {title} ({index}/{total})...")
        QApplication.processEvents()

    @Slot(int, str)
    def _on_export_progress(self, percent: int, message: str) -> None:
        self._set_progress(percent, message)
        if self._exporting:
            self.status_card.update_row("Tiến độ", f"{percent}%")
            self.status_card.set_detail(message)

    @Slot(dict)
    def _on_export_finished(self, result: dict) -> None:
        kind = result.get("kind")
        path = str(result.get("path") or "")
        self._last_export_path = path
        mode_label = MODE_LABELS.get(result.get("mode") or self._mode, "")
        if kind == EXPORT_PNG:
            count = result.get("count", 0)
            self._set_progress(100, "Hoàn tất xuất ảnh PNG")
            self._set_status(
                "ready",
                "Xuất PNG thành công",
                [
                    ("Chế độ", mode_label),
                    ("Số ảnh", f"{count} ảnh"),
                    ("Thư mục", Path(path).name, path),
                ],
                tooltip=path,
                action_text="Mở thư mục",
                action_callback=lambda p=path: open_in_file_manager(p),
            )
            self.toast.show_message(
                f"Đã xuất {count} ảnh PNG vào {Path(path).name}", "success", 3600,
                action_text="Mở thư mục",
                action_callback=lambda p=path: open_in_file_manager(p),
            )
        else:
            name = Path(path).name
            self._set_progress(100, "Hoàn tất xuất PDF")
            self._set_status(
                "ready",
                "Xuất PDF thành công",
                [
                    ("Chế độ", mode_label),
                    ("Tệp", name, path, "middle"),
                ],
                tooltip=path,
                action_text="Mở thư mục",
                action_callback=lambda p=path: open_in_file_manager(p, select_file=True),
            )
            self.toast.show_message(
                f"Đã xuất PDF: {name}", "success", 3600,
                action_text="Mở thư mục",
                action_callback=lambda p=path: open_in_file_manager(p, select_file=True),
            )

    @Slot(str)
    def _on_export_failed(self, message: str) -> None:
        self._set_status("error", "Xuất báo cáo thất bại", detail=f"Không thể tạo tệp xuất. {message}", tooltip=message)
        self.toast.show_message(f"Xuất báo cáo thất bại: {message}", "error", 4200)

    @Slot()
    def _on_export_thread_finished(self) -> None:
        self._exporting = False
        self._export_thread = None
        self._export_worker = None
        self._apply_busy_state()
        self.progress_row.setVisible(False)

    # ------------------------------------------------------------------
    # Sự kiện cửa sổ
    # ------------------------------------------------------------------
    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        if hasattr(self, "toast"):
            self.toast.reposition()

    def closeEvent(self, event) -> None:  # noqa: N802
        for attr_thread in ("_thread", "_export_thread"):
            thread = getattr(self, attr_thread, None)
            if thread is not None and thread.isRunning():
                thread.quit()
                if not thread.wait(8000):
                    try:
                        thread.terminate()
                        thread.wait(1000)
                    except Exception:
                        pass
        guard = getattr(self, "instance_guard", None)
        if guard is not None:
            try:
                guard.release()
            except Exception:
                pass
            self.instance_guard = None
        super().closeEvent(event)
