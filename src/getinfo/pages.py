"""Các trang nội dung của GetInfo."""

from __future__ import annotations

from typing import Any, Callable

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from .formatter import (
    UNKNOWN,
    all_volumes,
    find_volume,
    fmt_bool,
    fmt_bytes_auto,
    fmt_cache,
    fmt_date,
    fmt_datetime,
    fmt_ghz,
    fmt_mem,
    fmt_percent,
    fmt_scan_clock,
    fmt_speed,
    gpu_driver_text,
    join_nonempty,
    nz,
    os_full_name,
    primary_gpu,
    system_disk,
    system_volume,
)
from .reporting import MODE_PRO, MODE_STANDARD
from .theme import usage_color
from .widgets import (
    Badge,
    Card,
    Divider,
    Field,
    HeroArt,
    IconBadge,
    InfoBanner,
    StatTile,
    SummaryCard,
    TilesRow,
    UsageBar,
    build_fields_grid,
    card_header,
    make_label,
    section_header,
)


# ---------------------------------------------------------------------------
# Base page
# ---------------------------------------------------------------------------
def _clear_layout(layout) -> None:
    while layout.count():
        item = layout.takeAt(0)
        widget = item.widget()
        child_layout = item.layout()
        if widget is not None:
            widget.setParent(None)
            widget.deleteLater()
        elif child_layout is not None:
            _clear_layout(child_layout)
            child_layout.deleteLater()


class BasePage(QScrollArea):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.content = QWidget()
        self.content.setObjectName("pageContent")
        self.setWidget(self.content)
        self.body = QVBoxLayout(self.content)
        self.body.setContentsMargins(0, 2, 10, 20)
        self.body.setSpacing(16)
        self._data: dict[str, Any] | None = None
        self._mode: str = MODE_PRO

    def update_data(self, data: dict[str, Any], mode: str | None = None) -> None:
        self._data = data
        if mode in (MODE_STANDARD, MODE_PRO):
            self._mode = mode
        self._rebuild()

    def set_mode(self, mode: str) -> None:
        """Đổi chế độ hiển thị và dựng lại nội dung ngay lập tức."""
        if mode not in (MODE_STANDARD, MODE_PRO) or mode == self._mode:
            return
        self._mode = mode
        if self._data is not None:
            self._rebuild()

    def _rebuild(self) -> None:
        if self._data is None:
            return
        _clear_layout(self.body)
        self._build(self._data, self._mode)
        self.body.addStretch(1)
        self.verticalScrollBar().setValue(0)

    def _build(self, data: dict[str, Any], mode: str = MODE_PRO) -> None:  # pragma: no cover - abstract
        raise NotImplementedError


# ---------------------------------------------------------------------------
# Helper dùng chung
# ---------------------------------------------------------------------------
def _tiles_row(definitions: list[dict[str, Any]]) -> TilesRow:
    return TilesRow(definitions)


def _chip(text: str, accent: bool = False) -> QLabel:
    label = QLabel()
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setText(text)
    label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    label.setFixedHeight(28)
    label.setMinimumWidth(40)
    if accent:
        style = (
            "background-color: #0E3346; color: #A5F3FC; border: 1px solid #1F5C74;"
            " border-radius: 8px; padding: 0 8px; font-size: 9.5pt; font-weight: 700;"
        )
    else:
        style = (
            "background-color: #1A283D; color: #D7E3F2; border: 1px solid #2E415C;"
            " border-radius: 8px; padding: 0 8px; font-size: 9.5pt; font-weight: 700;"
        )
    label.setStyleSheet(style)
    label.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
    return label


def _usage_block(title: str, value_text: str, percent: float) -> QWidget:
    container = QWidget()
    layout = QVBoxLayout(container)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(7)
    top = QHBoxLayout()
    top.setContentsMargins(0, 0, 0, 0)
    top.setSpacing(10)
    title_label = make_label(title, "cardSubtitle")
    top.addWidget(title_label, 0, Qt.AlignmentFlag.AlignTop)
    value_label = make_label(value_text, "fieldValue", wrap=True)
    value_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
    top.addWidget(value_label, 1)
    layout.addLayout(top)
    layout.addWidget(UsageBar(percent))
    return container


def _empty_state(icon_name: str, tone: str, title: str, text: str) -> Card:
    card = Card(margins=(26, 34, 26, 34), spacing=10)
    badge = IconBadge(icon_name, tone, 48)
    card.vbox.addWidget(badge, 0, Qt.AlignmentFlag.AlignHCenter)
    title_label = make_label(title, "emptyTitle", wrap=True, align=Qt.AlignmentFlag.AlignHCenter)
    card.vbox.addWidget(title_label)
    text_label = make_label(text, "emptyText", wrap=True, align=Qt.AlignmentFlag.AlignHCenter)
    text_label.setMaximumWidth(560)
    card.vbox.addWidget(text_label, 0, Qt.AlignmentFlag.AlignHCenter)
    return card


def _gpu_tone(gpu: dict[str, Any]) -> str:
    vendor = (gpu.get("vendor") or "").lower()
    if vendor == "nvidia":
        return "green"
    if vendor == "amd":
        return "red"
    if vendor == "intel":
        return "blue"
    return "cyan"


def _gpu_type_badge_tone(gpu_type: str | None) -> str:
    return {
        "discrete": "accent",
        "integrated": "violet",
        "basic": "amber",
        "virtual": "amber",
    }.get(gpu_type or "", "slate")


def _gpu_vram_text(gpu: dict[str, Any]) -> str:
    vram = gpu.get("vram_bytes") or 0
    if vram <= 0:
        return UNKNOWN
    text = fmt_mem(vram)
    if gpu.get("vram_source") == "wmi_capped":
        text += " (WMI)"
    return text


def _module_speed_text(module: dict[str, Any]) -> tuple[str, str]:
    running = fmt_speed(module.get("configured_speed_mhz"))
    rated = fmt_speed(module.get("speed_mhz"))
    return running, rated


def _virt_text(value: Any) -> str:
    if value is True:
        return "Đã bật trong Firmware (Virtualization Enabled)"
    if value is False:
        return "Chưa bật trong Firmware"
    return UNKNOWN


def _boost_text(cpu: dict[str, Any]) -> str:
    boost = cpu.get("boost_clock_mhz")
    if not boost:
        return UNKNOWN
    return f"{fmt_ghz(boost)} (ước tính theo mã CPU)"


def _fmt_poh(hours: Any) -> str:
    if hours is None:
        return UNKNOWN
    try:
        value = int(hours)
    except (TypeError, ValueError):
        return UNKNOWN
    return f"{value:,} giờ (~{value // 24:,} ngày)".replace(",", ".")


def _fmt_temp(temp: Any) -> str:
    if temp is None:
        return UNKNOWN
    try:
        value = float(temp)
    except (TypeError, ValueError):
        return UNKNOWN
    return f"{value:.0f} °C" if value > 0 else UNKNOWN


def _fmt_health_pct(smart: dict[str, Any], fallback_label: str | None) -> str:
    pct = smart.get("health_percent")
    if pct is not None:
        try:
            return f"{float(pct):.1f}%"
        except (TypeError, ValueError):
            pass
    if fallback_label:
        return f"{fallback_label} (không có % Health từ SMART)"
    return UNKNOWN


def _standard_card(title: str, icon_name: str, tone: str, fields: list[dict[str, Any]], badges: list[QWidget] | None = None) -> Card:
    card = Card(margins=(22, 20, 22, 22), spacing=14)
    card.vbox.addWidget(card_header(icon_name, tone, title, badges))
    card.vbox.addWidget(Divider())
    card.vbox.addWidget(build_fields_grid(fields, columns=2))
    return card


# ===========================================================================
# TỔNG QUAN
# ===========================================================================
class OverviewPage(BasePage):
    navigate = Signal(str)

    def _build(self, data: dict[str, Any], mode: str = MODE_PRO) -> None:
        meta = data.get("meta", {})
        system = data.get("system", {})
        cpu = data.get("cpu", {})
        board = data.get("mainboard", {})
        mem = data.get("memory", {})
        gpus = data.get("gpus", [])
        storage = data.get("storage", {})
        os_info = data.get("os", {})

        # --- Hero ---
        hero = QFrame()
        hero.setObjectName("heroCard")
        hero_layout = QHBoxLayout(hero)
        hero_layout.setContentsMargins(26, 22, 22, 22)
        hero_layout.setSpacing(16)
        left = QVBoxLayout()
        left.setContentsMargins(0, 0, 0, 0)
        left.setSpacing(7)
        left.addWidget(make_label("TỔNG QUAN HỆ THỐNG", "heroEyebrow"))
        hostname = nz(meta.get("hostname") or system.get("hostname"))
        left.addWidget(make_label(hostname, "heroTitle", wrap=True))

        board_text = join_nonempty(
            [board.get("manufacturer") or "", board.get("product") or ""]
        ) or "Mainboard không xác định"
        subtitle = f"{os_full_name(os_info)}  •  {board_text}"
        left.addWidget(make_label(subtitle, "heroSubtitle", wrap=True))

        badges_row = QHBoxLayout()
        badges_row.setContentsMargins(0, 4, 0, 0)
        badges_row.setSpacing(8)
        pc_type = system.get("pc_system_type") or board.get("pc_system_type") or "Máy tính Windows"
        badges_row.addWidget(Badge(pc_type, "hero"))
        if cpu.get("architecture"):
            badges_row.addWidget(Badge(cpu.get("architecture"), "hero"))
        if board.get("bios_version"):
            badges_row.addWidget(Badge(f"BIOS {board.get('bios_version')}", "hero"))
        badges_row.addStretch(1)
        left.addLayout(badges_row)

        scan_secs = meta.get("scan_seconds")
        scan_text = f"Cập nhật lúc {fmt_scan_clock(meta.get('scanned_at'))}"
        if scan_secs is not None:
            scan_text += f"  •  {scan_secs:.2f} giây"
        source_text = "WMI / PowerShell" if meta.get("source") == "powershell" else "Dữ liệu dự phòng"
        scan_text += f"  •  Nguồn: {source_text}"
        left.addWidget(make_label(scan_text, "heroMeta", wrap=True))
        hero_layout.addLayout(left, 1)
        hero_layout.addWidget(HeroArt(116), 0, Qt.AlignmentFlag.AlignVCenter)
        self.body.addWidget(hero)

        warnings = meta.get("warnings") or []
        if warnings:
            shown = " • ".join(warnings[:3]) + (" …" if len(warnings) > 3 else "")
            self.body.addWidget(InfoBanner(f"Một số thông tin chưa đọc được đầy đủ: {shown}", "warning"))

        # --- Thẻ tóm tắt 2 x 2 ---
        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(14)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)

        cpu_sub_parts = []
        if cpu.get("cores") is not None or cpu.get("threads") is not None:
            cpu_sub_parts.append(f"{nz(cpu.get('cores'))} nhân / {nz(cpu.get('threads'))} luồng")
        if cpu.get("max_clock_mhz"):
            cpu_sub_parts.append(f"Tối đa {fmt_speed(cpu.get('max_clock_mhz'))}")
        if cpu.get("l3_cache_kb"):
            cpu_sub_parts.append(f"L3 {fmt_cache(cpu.get('l3_cache_kb'))}")
        cpu_card = SummaryCard(
            "cpu", "cyan", "Bộ xử lý (CPU)", nz(cpu.get("name")),
            "  •  ".join(cpu_sub_parts) or "Chưa có thông số chi tiết",
        )
        cpu_card.clicked.connect(lambda: self.navigate.emit("cpu"))
        grid.addWidget(cpu_card, 0, 0)

        ram_value = fmt_mem(mem.get("total_bytes"))
        if mem.get("ram_type"):
            ram_value += f" {mem.get('ram_type')}"
        if mem.get("configured_speed_mhz"):
            ram_value += f"  •  {fmt_speed(mem.get('configured_speed_mhz'))}"
        used = mem.get("slots_used", len(mem.get("modules", [])))
        slots_total = mem.get("slots_total")
        ram_sub_parts = []
        if slots_total:
            ram_sub_parts.append(f"Đang cắm {used}/{slots_total} khe")
        elif mem.get("modules"):
            ram_sub_parts.append(f"Đang cắm {used} thanh")
        if mem.get("max_capacity_bytes"):
            ram_sub_parts.append(f"Hỗ trợ tối đa {fmt_mem(mem.get('max_capacity_bytes'))}")
        if not mem.get("modules"):
            ram_sub_parts.append("Chưa đọc được chi tiết khe cắm")
        ram_card = SummaryCard("ram", "violet", "Bộ nhớ RAM", ram_value, "  •  ".join(ram_sub_parts))
        ram_card.clicked.connect(lambda: self.navigate.emit("ram"))
        grid.addWidget(ram_card, 0, 1)

        gpu = primary_gpu(data)
        if gpu:
            gpu_sub_parts = [nz(gpu.get("type_label")), f"{_gpu_vram_text(gpu)} VRAM"]
            if len(gpus) > 1:
                gpu_sub_parts.append(f"+{len(gpus) - 1} card khác")
            driver_short = gpu.get("vendor_driver_version") or gpu.get("driver_version")
            if driver_short:
                gpu_sub_parts.append(f"Driver {driver_short}")
            gpu_card = SummaryCard(
                "gpu", _gpu_tone(gpu), "Card đồ họa (GPU)", nz(gpu.get("name")), "  •  ".join(gpu_sub_parts)
            )
        else:
            gpu_card = SummaryCard(
                "gpu", "amber", "Card đồ họa (GPU)", "Không có dữ liệu",
                "Không đọc được thông tin card đồ họa từ WMI",
            )
        gpu_card.clicked.connect(lambda: self.navigate.emit("gpu"))
        grid.addWidget(gpu_card, 1, 0)

        disk_count = storage.get("disk_count", 0)
        if disk_count:
            stor_value = f"{disk_count} ổ  •  {fmt_bytes_auto(storage.get('total_disk_bytes'))}"
            stor_sub_parts = [f"{storage.get('ssd_count', 0)} SSD"]
            if storage.get("nvme_count"):
                stor_sub_parts.append(f"{storage.get('nvme_count', 0)} NVMe")
            stor_sub_parts.append(f"{storage.get('hdd_count', 0)} HDD")
            if storage.get("volumes_free_bytes"):
                stor_sub_parts.append(f"Còn trống {fmt_bytes_auto(storage.get('volumes_free_bytes'))}")
            stor_sub = "  •  ".join(stor_sub_parts)
        else:
            stor_value = "Không có dữ liệu"
            stor_sub = "Không đọc được danh sách ổ cứng từ WMI"
        stor_card = SummaryCard("storage", "amber", "Lưu trữ", stor_value, stor_sub)
        stor_card.clicked.connect(lambda: self.navigate.emit("storage"))
        grid.addWidget(stor_card, 1, 1)
        self.body.addLayout(grid)

        # --- Hàng dưới: cấu hình tóm tắt + tài nguyên ---
        bottom = QHBoxLayout()
        bottom.setContentsMargins(0, 0, 0, 0)
        bottom.setSpacing(14)

        summary_card = Card(margins=(20, 18, 20, 18), spacing=12)
        summary_card.vbox.addWidget(card_header("layers", "blue", "Cấu hình tóm tắt"))
        summary_card.vbox.addWidget(Divider())
        ram_short = " ".join(
            p for p in [fmt_mem(mem.get("total_bytes")), mem.get("ram_type") or "", fmt_speed(mem.get("configured_speed_mhz"))] if p
        )
        gpu_short = nz(gpu.get("name")) if gpu else UNKNOWN
        if gpu and len(gpus) > 1:
            gpu_short += f" (+{len(gpus) - 1})"
        os_short = os_full_name(os_info)
        if os_info.get("build_full"):
            os_short += f" (Build {os_info.get('build_full')})"
        board_short = join_nonempty([board.get("manufacturer") or "", board.get("product") or ""]) or UNKNOWN
        storage_short = (
            f"{disk_count} ổ  •  {fmt_bytes_auto(storage.get('total_disk_bytes'))}"
            if disk_count else UNKNOWN
        )
        summary_fields = [
            {"label": "Bộ xử lý", "value": nz(cpu.get("name"))},
            {"label": "Mainboard", "value": board_short},
            {"label": "Bộ nhớ RAM", "value": ram_short or UNKNOWN},
            {"label": "Card đồ họa", "value": gpu_short},
            {"label": "Lưu trữ", "value": storage_short},
            {"label": "Hệ điều hành", "value": os_short},
        ]
        summary_card.vbox.addWidget(build_fields_grid(summary_fields, columns=2))
        bottom.addWidget(summary_card, 1)

        status_card = Card(margins=(20, 18, 20, 18), spacing=12)
        status_card.vbox.addWidget(card_header("shield", "green", "Tài nguyên & trạng thái"))
        status_card.vbox.addWidget(Divider())

        usage = mem.get("usage") or {}
        if usage.get("total_bytes"):
            ram_usage_text = (
                f"{fmt_mem(usage.get('used_bytes'))} / {fmt_mem(usage.get('total_bytes'))} "
                f"({fmt_percent(usage.get('percent'))})"
            )
            status_card.vbox.addWidget(_usage_block("Bộ nhớ RAM đang sử dụng", ram_usage_text, usage.get("percent", 0)))
        else:
            status_card.vbox.addWidget(make_label("Bộ nhớ RAM: Không có dữ liệu mức sử dụng", "cardSubtitle"))

        sys_vol = system_volume(data)
        if sys_vol:
            free_pct = max(0.0, 100.0 - float(sys_vol.get("used_percent", 0.0)))
            vol_text = (
                f"Còn trống {fmt_bytes_auto(sys_vol.get('free_bytes'))} / "
                f"{fmt_bytes_auto(sys_vol.get('size_bytes'))} ({fmt_percent(free_pct)})"
            )
            status_card.vbox.addWidget(
                _usage_block(f"Ổ hệ thống ({sys_vol.get('letter')})", vol_text, sys_vol.get("used_percent", 0))
            )
        else:
            status_card.vbox.addWidget(make_label("Ổ hệ thống: Không tìm thấy phân vùng", "cardSubtitle"))

        status_card.vbox.addWidget(Divider())
        storage_total_text = (
            f"{fmt_bytes_auto(storage.get('total_disk_bytes'))} ({disk_count} ổ)" if disk_count else UNKNOWN
        )
        storage_fields = [
            {"label": "Tổng lưu trữ", "value": storage_total_text},
            {"label": "Thời gian hoạt động", "value": os_info.get("uptime_text") or UNKNOWN},
        ]
        status_card.vbox.addWidget(build_fields_grid(storage_fields, columns=2))
        bottom.addWidget(status_card, 1)
        self.body.addLayout(bottom)


# ===========================================================================
# CPU
# ===========================================================================
class CpuPage(BasePage):
    def _build(self, data: dict[str, Any], mode: str = MODE_PRO) -> None:
        cpu = data.get("cpu", {})
        if mode == MODE_STANDARD:
            card = _standard_card(
                nz(cpu.get("name")), "cpu", "cyan",
                [
                    {"label": "Tên model", "value": nz(cpu.get("name")), "span": 2},
                    {"label": "Nhân / Luồng", "value": f"{nz(cpu.get('cores'))} nhân / {nz(cpu.get('threads'))} luồng"},
                    {"label": "Xung nhịp hiện tại", "value": fmt_speed(cpu.get("current_clock_mhz"))},
                ],
            )
            self.body.addWidget(card)
            return

        self.body.addWidget(_tiles_row([
            dict(icon_name="cpu", tone="cyan", label="Nhân vật lý", value=nz(cpu.get("cores")), sub="Cores"),
            dict(icon_name="layers", tone="violet", label="Luồng xử lý", value=nz(cpu.get("threads")), sub="Threads"),
            dict(
                icon_name="zap", tone="amber", label="Xung nhịp tối đa (WMI)",
                value=fmt_speed(cpu.get("max_clock_mhz")),
                sub=f"Hiện tại: {fmt_speed(cpu.get('current_clock_mhz'))}",
            ),
            dict(
                icon_name="ram", tone="green", label="Bộ nhớ đệm L3",
                value=fmt_cache(cpu.get("l3_cache_kb")),
                sub=f"L2: {fmt_cache(cpu.get('l2_cache_kb'))}",
            ),
        ]))

        card = Card(margins=(22, 20, 22, 22), spacing=14)
        badges = []
        if cpu.get("architecture"):
            badges.append(Badge(cpu.get("architecture"), "accent"))
        if cpu.get("manufacturer"):
            badges.append(Badge(cpu.get("manufacturer"), "slate"))
        if cpu.get("socket"):
            badges.append(Badge(f"Socket {cpu.get('socket')}", "violet"))
        card.vbox.addWidget(card_header("cpu", "cyan", nz(cpu.get("name")), badges))
        card.vbox.addWidget(Divider())

        instruction_sets = cpu.get("instruction_sets") or []
        fields = [
            {"label": "Tên đầy đủ", "value": nz(cpu.get("name")), "span": 2},
            {"label": "Hãng sản xuất", "value": cpu.get("manufacturer")},
            {"label": "Kiến trúc", "value": cpu.get("architecture")},
            {"label": "Mô tả / mã hiệu", "value": cpu.get("description"), "span": 2},
            {
                "label": "Nhân / Luồng",
                "value": f"{nz(cpu.get('cores'))} nhân / {nz(cpu.get('threads'))} luồng",
            },
            {"label": "Socket", "value": cpu.get("socket")},
            {"label": "Xung nhịp cơ bản (WMI)", "value": fmt_speed(cpu.get("base_clock_mhz"))},
            {"label": "Xung nhịp Boost", "value": _boost_text(cpu)},
            {"label": "Xung nhịp hiện tại", "value": fmt_speed(cpu.get("current_clock_mhz"))},
            {"label": "Bộ nhớ đệm L2", "value": fmt_cache(cpu.get("l2_cache_kb"))},
            {"label": "Bộ nhớ đệm L3", "value": fmt_cache(cpu.get("l3_cache_kb"))},
            {"label": "Số CPU vật lý", "value": cpu.get("processors")},
            {
                "label": "Tập lệnh hỗ trợ",
                "value": (", ".join(str(s) for s in instruction_sets) + " (suy luận theo dòng CPU)") if instruction_sets else UNKNOWN,
                "span": 2,
            },
            {"label": "Ảo hóa phần cứng (Firmware)", "value": _virt_text(cpu.get("virtualization"))},
            {"label": "SLAT", "value": fmt_bool(cpu.get("slat"))},
            {"label": "Processor ID", "value": cpu.get("processor_id"), "mono": True},
            {"label": "Phiên bản", "value": cpu.get("version")},
        ]
        card.vbox.addWidget(build_fields_grid(fields, columns=2))
        self.body.addWidget(card)

        self.body.addWidget(InfoBanner(
            "Về xung nhịp: WMI chỉ công bố xung nhịp danh định/tối đa (MaxClockSpeed) và xung nhịp hiện tại. "
            "Xung nhịp Boost và tập lệnh hỗ trợ được ước tính/suy luận từ mã CPU; giá trị thực tế có thể cao hơn "
            "tùy CPU, tản nhiệt và tải xử lý."
        ))


# ===========================================================================
# MAINBOARD & BIOS
# ===========================================================================
class MainboardPage(BasePage):
    def _build(self, data: dict[str, Any], mode: str = MODE_PRO) -> None:
        board = data.get("mainboard", {})
        system = data.get("system", {})
        meta = data.get("meta", {})

        if mode == MODE_STANDARD:
            card = _standard_card(
                nz(board.get("product")), "board", "blue",
                [
                    {"label": "Hãng sản xuất", "value": board.get("manufacturer")},
                    {"label": "Model sản phẩm", "value": board.get("product")},
                ],
            )
            self.body.addWidget(card)
            return

        # --- Bo mạch chủ ---
        board_card = Card(margins=(22, 20, 22, 22), spacing=14)
        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(13)
        header.addWidget(IconBadge("board", "blue", 48), 0, Qt.AlignmentFlag.AlignTop)
        title_col = QVBoxLayout()
        title_col.setContentsMargins(0, 0, 0, 0)
        title_col.setSpacing(3)
        title_col.addWidget(make_label("BO MẠCH CHỦ", "fieldLabel"))
        title_col.addWidget(make_label(nz(board.get("product")), "bigValue", wrap=True))
        title_col.addWidget(make_label(nz(board.get("manufacturer")), "cardSubtitle", wrap=True))
        header.addLayout(title_col, 1)
        if board.get("pc_system_type"):
            header.addWidget(Badge(board.get("pc_system_type"), "accent"), 0, Qt.AlignmentFlag.AlignTop)
        if board.get("version"):
            header.addWidget(Badge(board.get("version"), "slate"), 0, Qt.AlignmentFlag.AlignTop)
        board_card.vbox.addLayout(header)
        board_card.vbox.addWidget(Divider())

        sys_mfg = board.get("system_manufacturer")
        sys_model = board.get("system_model")
        sys_text = join_nonempty([sys_mfg or "", sys_model or ""]) or "Máy tự lắp / OEM (không có thông tin hãng)"
        domain_text = board.get("domain") or system.get("domain")
        fields = [
            {"label": "Hãng sản xuất", "value": board.get("manufacturer")},
            {"label": "Model chính xác", "value": board.get("product")},
            {"label": "Phiên bản bo mạch", "value": board.get("version")},
            {"label": "Loại máy", "value": board.get("pc_system_type") or system.get("pc_system_type")},
            {"label": "Hãng / Model hệ thống", "value": sys_text, "span": 2},
            {"label": "Tên máy (Hostname)", "value": meta.get("hostname") or system.get("hostname")},
            {"label": "Domain / Workgroup", "value": domain_text},
        ]
        board_card.vbox.addWidget(build_fields_grid(fields, columns=2))
        self.body.addWidget(board_card)

        # --- BIOS ---
        bios_card = Card(margins=(22, 20, 22, 22), spacing=14)
        bios_badges: list[QWidget] = []
        age_text = board.get("bios_age_text")
        if age_text:
            age_years = board.get("bios_age_years") or 0
            age_tone = "amber" if age_years >= 5 else ("green" if age_years < 2 else "slate")
            bios_badges.append(Badge(f"Cách đây {age_text}", age_tone))
        bios_card.vbox.addWidget(card_header(
            "file_text", "amber", "BIOS", bios_badges
        ))
        bios_card.vbox.addWidget(Divider())
        bios_fields = [
            {"label": "Phiên bản BIOS", "value": board.get("bios_version")},
            {"label": "Ngày phát hành BIOS (YYYY-MM-DD)", "value": board.get("bios_date")},
            {"label": "Ngày phát hành (định dạng VN)", "value": fmt_date(board.get("bios_date")) if board.get("bios_date") else None},
            {"label": "Hãng BIOS", "value": board.get("bios_vendor")},
            {"label": "Phiên bản SMBIOS", "value": board.get("smbios_version")},
            {"label": "Tên BIOS", "value": board.get("bios_name")},
            {"label": "Phiên bản đầy đủ", "value": board.get("bios_version_raw")},
        ]
        bios_card.vbox.addWidget(build_fields_grid(bios_fields, columns=2))
        self.body.addWidget(bios_card)

        # --- Khuyến nghị nâng cấp (Upgrade Recommendation) ---
        upgrade = board.get("upgrade") or {}
        if upgrade:
            self.body.addWidget(self._upgrade_card(upgrade))

        if board.get("bios_date") and board.get("bios_age_text"):
            self.body.addWidget(InfoBanner(
                f"BIOS hiện tại được phát hành ngày {fmt_date(board.get('bios_date'))}, cách đây {age_text}. "
                "Nếu cần nâng cấp CPU thế hệ mới hơn, hãy kiểm tra danh sách CPU được hỗ trợ và phiên bản BIOS "
                "mới nhất trên trang chủ hãng bo mạch chủ trước khi cập nhật."
            ))

    def _upgrade_card(self, upgrade: dict[str, Any]) -> Card:
        card = Card(margins=(22, 20, 22, 22), spacing=14)
        badges: list[QWidget] = []
        if upgrade.get("chipset"):
            badges.append(Badge(upgrade.get("chipset"), "violet"))
        if upgrade.get("socket"):
            badges.append(Badge(f"Socket {upgrade.get('socket')}", "accent"))
        card.vbox.addWidget(card_header("zap", "amber", "Khuyến nghị nâng cấp (Upgrade Recommendation)", badges))
        card.vbox.addWidget(Divider())

        if not upgrade.get("detected"):
            card.vbox.addWidget(InfoBanner(nz(upgrade.get("summary")), "warning"))
            return card

        fields: list[dict[str, Any]] = [
            {"label": "Chipset", "value": upgrade.get("chipset")},
            {"label": "Nền tảng / Socket", "value": f"{nz(upgrade.get('platform'))} • Socket {nz(upgrade.get('socket'))}"},
            {"label": "Nhận định", "value": upgrade.get("summary"), "span": 2},
        ]
        card.vbox.addWidget(build_fields_grid(fields, columns=2))

        recommendations = upgrade.get("recommendations") or []
        if recommendations:
            card.vbox.addWidget(make_label("CPU ĐỀ XUẤT NÂNG CẤP", "fieldLabel"))
            for idx, rec in enumerate(recommendations, start=1):
                row = QWidget()
                row_layout = QHBoxLayout(row)
                row_layout.setContentsMargins(0, 0, 0, 0)
                row_layout.setSpacing(10)
                row_layout.addWidget(Badge(f"#{idx}", "green"), 0, Qt.AlignmentFlag.AlignTop)
                col = QVBoxLayout()
                col.setContentsMargins(0, 0, 0, 0)
                col.setSpacing(2)
                col.addWidget(make_label(str(rec.get("cpu") or ""), "cardTitle", wrap=True))
                col.addWidget(make_label(str(rec.get("note") or ""), "cardSubtitle", wrap=True))
                row_layout.addLayout(col, 1)
                card.vbox.addWidget(row)

        if upgrade.get("avoid"):
            card.vbox.addWidget(InfoBanner(
                "Nên tránh (VRM/nguồn có thể không đáp ứng): " + "; ".join(upgrade.get("avoid") or []),
                "warning",
            ))
        for warning in upgrade.get("warnings") or []:
            card.vbox.addWidget(InfoBanner(str(warning), "warning"))
        if upgrade.get("psu_recommended_w"):
            card.vbox.addWidget(InfoBanner(
                f"Công suất nguồn (PSU) khuyến nghị cho cấu hình hiện tại: ≥ {upgrade.get('psu_recommended_w')} W. "
                "Đây là ước tính tham khảo theo GPU rời đang lắp; nguồn lâu năm nên chọn công suất cao hơn 10–20%."
            ))
        return card


# ===========================================================================
# RAM
# ===========================================================================
class RamPage(BasePage):
    def _build(self, data: dict[str, Any], mode: str = MODE_PRO) -> None:
        mem = data.get("memory", {})
        usage = mem.get("usage") or {}
        modules = mem.get("modules", [])
        slots_total = mem.get("slots_total")
        slots_used = mem.get("slots_used", len(modules))
        slots_free = max(0, (slots_total or slots_used) - slots_used)

        if mode == MODE_STANDARD:
            slots_value = f"{slots_used}/{slots_total}" if slots_total else str(slots_used)
            self.body.addWidget(_tiles_row([
                dict(icon_name="ram", tone="violet", label="Tổng dung lượng", value=fmt_mem(mem.get("total_bytes")), sub="GB"),
                dict(icon_name="layers", tone="cyan", label="Khe cắm", value=slots_value, sub="slots đang dùng / tổng số khe"),
                dict(
                    icon_name="zap", tone="amber", label="Tốc độ Bus đang chạy",
                    value=fmt_speed(mem.get("configured_speed_mhz")), sub="ConfiguredClockSpeed",
                ),
            ]))
            return

        speed_sub = None
        if mem.get("rated_speed_mhz"):
            speed_sub = f"Danh định: {fmt_speed(mem.get('rated_speed_mhz'))}"
        if not speed_sub and mem.get("ram_type"):
            speed_sub = f"Loại: {mem.get('ram_type')}"

        type_sub_parts = []
        if mem.get("max_capacity_bytes"):
            type_sub_parts.append(f"Hỗ trợ tối đa {fmt_mem(mem.get('max_capacity_bytes'))}")
        ecc = mem.get("ecc")
        if ecc:
            # Dùng khoảng trắng không ngắt để cụm "ECC: Không hỗ trợ" không bị gãy dòng giữa chừng.
            type_sub_parts.append("ECC:\u00a0Không\u00a0hỗ\u00a0trợ" if ecc == "None" else f"ECC:\u00a0{ecc}")

        slots_value = f"{slots_used}/{slots_total}" if slots_total else str(slots_used)
        slots_sub = (
            f"Còn trống {slots_free} khe" if slots_total else "Chưa rõ tổng số khe hỗ trợ"
        )

        self.body.addWidget(_tiles_row([
            dict(
                icon_name="ram", tone="violet", label="Tổng dung lượng",
                value=fmt_mem(mem.get("total_bytes")),
                sub=f"{len(modules)} thanh RAM" if modules else "Chưa rõ chi tiết thanh",
            ),
            dict(icon_name="layers", tone="cyan", label="Khe đang cắm", value=slots_value, sub=slots_sub),
            dict(
                icon_name="zap", tone="amber", label="Tốc độ chạy",
                value=fmt_speed(mem.get("configured_speed_mhz")), sub=speed_sub,
            ),
            dict(
                icon_name="shield", tone="green", label="Loại RAM",
                value=nz(mem.get("ram_type")), sub="  •  ".join(type_sub_parts) or None,
            ),
        ]))

        # --- Mức sử dụng hiện tại ---
        if usage.get("total_bytes"):
            usage_card = Card(margins=(20, 15, 20, 17), spacing=10)
            usage_text = (
                f"{fmt_mem(usage.get('used_bytes'))} / {fmt_mem(usage.get('total_bytes'))} khả dụng "
                f"({fmt_percent(usage.get('percent'))})"
            )
            usage_card.vbox.addWidget(_usage_block("Mức sử dụng RAM hiện tại của hệ điều hành", usage_text, usage.get("percent", 0)))
            self.body.addWidget(usage_card)

        # --- Kênh bộ nhớ, XMP/EXPO, CAS Latency ---
        xmp = mem.get("xmp") or {}
        ecc = mem.get("ecc")
        ecc_text = "Không hỗ trợ (None)" if ecc == "None" else nz(ecc)
        channel_card = Card(margins=(20, 16, 20, 18), spacing=12)
        channel_card.vbox.addWidget(card_header("layers", "violet", "Cấu hình kênh bộ nhớ & hồ sơ XMP / EXPO"))
        channel_card.vbox.addWidget(Divider())
        channel_fields = [
            {"label": "Cấu hình kênh", "value": mem.get("channel"), "span": 2},
            {"label": "Chi tiết kênh", "value": mem.get("channel_detail"), "span": 2},
            {
                "label": "Bus thiết kế / danh định (Speed)",
                "value": fmt_speed(mem.get("rated_speed_mhz")),
            },
            {
                "label": "Bus thực tế đang chạy (ConfiguredClockSpeed)",
                "value": fmt_speed(mem.get("configured_speed_mhz")),
            },
            {"label": "CAS Latency", "value": "Không đọc được qua WMI/SMBIOS (cần đọc SPD trực tiếp)"},
            {"label": "ECC", "value": ecc_text},
            {"label": "Trạng thái XMP / EXPO", "value": xmp.get("text"), "span": 2},
        ]
        channel_card.vbox.addWidget(build_fields_grid(channel_fields, columns=2))
        self.body.addWidget(channel_card)

        # --- Chi tiết khe ---
        right_widget = Badge(
            f"{slots_used}/{slots_total} khe đang cắm" if slots_total else f"{slots_used} khe đang cắm",
            "accent",
        )
        self.body.addWidget(section_header(
            "Chi tiết từng khe cắm",
            "Thông tin đọc từ SPD của thanh RAM qua WMI (Win32_PhysicalMemory)",
            right_widget,
        ))

        if modules or (slots_total and slots_free > 0):
            grid_widget = QWidget()
            grid = QGridLayout(grid_widget)
            grid.setContentsMargins(0, 0, 0, 0)
            grid.setHorizontalSpacing(14)
            grid.setVerticalSpacing(14)
            grid.setColumnStretch(0, 1)
            grid.setColumnStretch(1, 1)

            cards: list[QWidget] = [self._module_card(mod) for mod in modules]
            for empty_index in range(slots_free):
                cards.append(self._empty_slot_card(empty_index + 1))

            for index, widget in enumerate(cards):
                grid.addWidget(widget, index // 2, index % 2)
            self.body.addWidget(grid_widget)
        elif not modules:
            self.body.addWidget(_empty_state(
                "ram", "violet", "Không đọc được chi tiết thanh RAM",
                "WMI không trả về dữ liệu Win32_PhysicalMemory. Hãy thử chạy lại ứng dụng với quyền Administrator.",
            ))

        # --- Ghi chú ---
        notes = []
        if mem.get("max_capacity_bytes"):
            notes.append(f"Bo mạch hỗ trợ tối đa {fmt_mem(mem.get('max_capacity_bytes'))} RAM (theo WMI).")
        if slots_total and slots_free == 0:
            notes.append("Tất cả khe RAM đã được sử dụng; muốn nâng cấp cần thay thế thanh hiện có.")
        elif slots_free > 0:
            notes.append(f"Còn {slots_free} khe trống, có thể lắp thêm RAM để nâng cấp.")
        notes.append(
            "Tốc độ “đang chạy” (ConfiguredClockSpeed) có thể thấp hơn tốc độ danh định của thanh RAM "
            "do giới hạn của CPU/bo mạch chủ."
        )
        if ecc:
            notes.append(
                "ECC: Không hỗ trợ (None)." if ecc == "None" else f"ECC: {ecc}."
            )
        self.body.addWidget(InfoBanner(" ".join(notes)))

    def _module_card(self, mod: dict[str, Any]) -> Card:
        card = Card(margins=(18, 16, 18, 18), spacing=12)
        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(11)
        header.addWidget(IconBadge("ram", "violet", 40), 0, Qt.AlignmentFlag.AlignVCenter)
        title_col = QVBoxLayout()
        title_col.setContentsMargins(0, 0, 0, 0)
        title_col.setSpacing(1)
        title_col.addWidget(make_label("KHE CẮM", "fieldLabel"))
        title_col.addWidget(make_label(nz(mod.get("slot")), "cardTitle"))
        header.addLayout(title_col, 1)
        header.addWidget(Badge(fmt_mem(mod.get("capacity_bytes")), "violet"), 0, Qt.AlignmentFlag.AlignVCenter)
        if mod.get("memory_type"):
            header.addWidget(Badge(mod.get("memory_type"), "accent"), 0, Qt.AlignmentFlag.AlignVCenter)
        card.vbox.addLayout(header)
        card.vbox.addWidget(Divider())

        running, rated = _module_speed_text(mod)
        book = (mod.get("voltage_v") or 0)
        width = mod.get("data_width")
        fields = [
            {"label": "Hãng sản xuất", "value": mod.get("manufacturer")},
            {"label": "Part Number", "value": mod.get("part_number"), "mono": True},
            {"label": "Serial Number", "value": mod.get("serial_number"), "mono": True},
            {"label": "Dung lượng", "value": fmt_mem(mod.get("capacity_bytes"))},
            {"label": "Tốc độ đang chạy", "value": running},
            {"label": "Tốc độ danh định", "value": rated},
            {"label": "Định dạng", "value": mod.get("form_factor_label")},
            {"label": "Điện áp", "value": f"{book:.2f} V" if book else None},
            {"label": "Độ rộng bus", "value": f"{width}-bit" if width else None},
        ]
        card.vbox.addWidget(build_fields_grid(fields, columns=2))
        # Bank label ít quan trọng: hiển thị nhỏ ở chân thẻ nếu có.
        if mod.get("bank"):
            card.vbox.addWidget(make_label(f"Bank: {mod.get('bank')}", "cardSubtitle"))
        return card

    def _empty_slot_card(self, index: int) -> QFrame:
        frame = QFrame()
        frame.setObjectName("emptySlot")
        frame.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        frame.setMinimumHeight(190)
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(18, 22, 18, 22)
        layout.setSpacing(8)
        layout.addStretch(1)
        badge = IconBadge("ram", "slate", 40)
        layout.addWidget(badge, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(make_label(f"Khe trống #{index}", "emptyTitle", align=Qt.AlignmentFlag.AlignHCenter))
        hint = make_label(
            "Có thể lắp thêm thanh RAM để nâng cấp", "emptyText", wrap=True,
            align=Qt.AlignmentFlag.AlignHCenter,
        )
        layout.addWidget(hint)
        layout.addStretch(1)
        return frame


# ===========================================================================
# GPU
# ===========================================================================
class GpuPage(BasePage):
    def _build(self, data: dict[str, Any], mode: str = MODE_PRO) -> None:
        gpus = data.get("gpus", [])
        if not gpus:
            self.body.addWidget(_empty_state(
                "gpu", "slate", "Không tìm thấy card đồ họa",
                "WMI không trả về card đồ họa nào (Win32_VideoController). "
                "Hãy thử quét lại với quyền Administrator hoặc kiểm tra driver đồ họa.",
            ))
            return

        if mode == MODE_STANDARD:
            self.body.addWidget(section_header(
                "Card đồ họa",
                "Tên card đồ họa và dung lượng VRAM",
                Badge(f"{len(gpus)} card", "accent"),
            ))
            for gpu in gpus:
                self.body.addWidget(_standard_card(
                    nz(gpu.get("name")), "gpu", _gpu_tone(gpu),
                    [
                        {"label": "Tên card đồ họa", "value": gpu.get("name"), "span": 2},
                        {"label": "Dung lượng VRAM", "value": _gpu_vram_text(gpu)},
                    ],
                ))
            return

        right_widget = Badge(f"{len(gpus)} card", "accent")
        self.body.addWidget(section_header(
            "Card đồ họa",
            "Hiển thị cả card rời và card onboard (iGPU) nếu hệ thống có",
            right_widget,
        ))
        for gpu in gpus:
            self.body.addWidget(self._gpu_card(gpu))

        self.body.addWidget(InfoBanner(
            "VRAM của card rời được đối chiếu từ registry / nvidia-smi để tránh giới hạn 4 GB của "
            "AdapterRAM (WMI). Card onboard (iGPU) dùng chung bộ nhớ với RAM hệ thống; dung lượng hiển thị "
            "là phần bộ nhớ được cấp riêng nếu driver báo cáo."
        ))

    def _gpu_card(self, gpu: dict[str, Any]) -> Card:
        tone = _gpu_tone(gpu)
        card = Card(margins=(22, 20, 22, 22), spacing=14)
        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(13)
        header.addWidget(IconBadge("gpu", tone, 48), 0, Qt.AlignmentFlag.AlignTop)
        title_col = QVBoxLayout()
        title_col.setContentsMargins(0, 0, 0, 0)
        title_col.setSpacing(3)
        title_col.addWidget(make_label("CARD ĐỒ HỌA", "fieldLabel"))
        title_col.addWidget(make_label(nz(gpu.get("name")), "bigValue", wrap=True))
        subtitle = join_nonempty([
            gpu.get("vendor_raw") or gpu.get("vendor") or "",
            gpu.get("video_processor") if gpu.get("video_processor") != gpu.get("name") else "",
        ], "  •  ")
        if subtitle:
            title_col.addWidget(make_label(subtitle, "cardSubtitle", wrap=True))
        header.addLayout(title_col, 1)
        header.addWidget(
            Badge(nz(gpu.get("type_label")), _gpu_type_badge_tone(gpu.get("type"))),
            0, Qt.AlignmentFlag.AlignTop,
        )
        if gpu.get("vendor"):
            header.addWidget(Badge(gpu.get("vendor"), "slate"), 0, Qt.AlignmentFlag.AlignTop)
        card.vbox.addLayout(header)
        card.vbox.addWidget(Divider())

        vram_text = _gpu_vram_text(gpu)
        fields: list[dict[str, Any]] = [
            {"label": "Dung lượng VRAM", "value": vram_text},
            {"label": "Loại card", "value": gpu.get("type_label")},
            {"label": "Hãng sản xuất", "value": gpu.get("vendor_raw") or gpu.get("vendor")},
            {"label": "Driver Version (WMI)", "value": gpu.get("driver_version"), "mono": True},
        ]
        if gpu.get("vendor_driver_version"):
            fields.append({
                "label": f"Driver hãng ({gpu.get('vendor') or 'vendor'})",
                "value": gpu.get("vendor_driver_version"),
                "mono": True,
            })
        fields.extend([
            {"label": "Ngày phát hành driver", "value": fmt_date(gpu.get("driver_date")) if gpu.get("driver_date") else None},
            {"label": "Trạng thái", "value": gpu.get("status")},
            {"label": "Độ phân giải hiện tại", "value": gpu.get("resolution")},
            {"label": "Tần số quét", "value": f"{gpu.get('refresh_rate_hz')} Hz" if gpu.get("refresh_rate_hz") else None},
            {"label": "Bộ xử lý đồ họa", "value": gpu.get("video_processor"), "span": 2},
            {"label": "PNP Device ID", "value": gpu.get("pnp_device_id"), "mono": True, "span": 2},
        ])
        card.vbox.addWidget(build_fields_grid(fields, columns=2))

        if gpu.get("vram_source") == "wmi_capped":
            card.vbox.addWidget(InfoBanner(
                "WMI báo VRAM khoảng 4 GB và có thể đã bị giới hạn bởi kiểu dữ liệu 32-bit. "
                "Không tìm thấy thông tin VRAM chính xác hơn từ registry hoặc nvidia-smi.",
                "warning",
            ))
        elif gpu.get("type") == "integrated":
            card.vbox.addWidget(InfoBanner(
                "Đây là card đồ họa onboard (iGPU), sử dụng chung bộ nhớ với RAM hệ thống."
            ))
        return card


# ===========================================================================
# LƯU TRỮ
# ===========================================================================
class StoragePage(BasePage):
    def _build(self, data: dict[str, Any], mode: str = MODE_PRO) -> None:
        st = data.get("storage", {})
        os_info = data.get("os", {})
        disks = st.get("disks", [])
        orphans = st.get("orphan_volumes", [])
        sys_drive = str(os_info.get("system_drive") or "C:").upper()
        if not sys_drive.endswith(":"):
            sys_drive += ":"

        volumes = all_volumes(data)
        if mode == MODE_STANDARD:
            if not volumes:
                self.body.addWidget(_empty_state(
                    "storage", "slate", "Không tìm thấy phân vùng ổ đĩa",
                    "WMI không trả về phân vùng ổ đĩa nào có ký tự ổ đĩa. Hãy thử quét lại với quyền Administrator.",
                ))
                return
            self.body.addWidget(section_header(
                "Phân vùng ổ đĩa",
                "Danh sách phân vùng, tổng dung lượng, dung lượng còn trống và % đã dùng",
                Badge(f"{len(volumes)} phân vùng", "amber"),
            ))
            card = Card(margins=(20, 18, 20, 20), spacing=14)
            for index, vol in enumerate(volumes):
                if index:
                    card.vbox.addWidget(Divider())
                card.vbox.addWidget(self._volume_block(vol, vol.get("letter") == sys_drive))
            self.body.addWidget(card)
            return

        vol_total = st.get("volumes_total_bytes", 0)
        vol_used = st.get("volumes_used_bytes", 0)
        vol_free = st.get("volumes_free_bytes", 0)
        used_pct = (vol_used / vol_total * 100.0) if vol_total else 0.0
        free_pct = max(0.0, 100.0 - used_pct)

        if disks:
            count_sub = f"{st.get('ssd_count', 0)} SSD"
            if st.get("nvme_count"):
                count_sub += f" ({st.get('nvme_count', 0)} NVMe)"
            count_sub += f"  •  {st.get('hdd_count', 0)} HDD"
            self.body.addWidget(_tiles_row([
                dict(icon_name="storage", tone="amber", label="Số ổ cứng", value=str(st.get("disk_count", 0)), sub=count_sub),
                dict(
                    icon_name="layers", tone="cyan", label="Dung lượng",
                    value=fmt_bytes_auto(st.get("total_disk_bytes")),
                    sub=f"{len(volumes)} phân vùng có ký tự ổ đĩa",
                ),
                dict(
                    icon_name="zap", tone="violet", label="Đã dùng",
                    value=fmt_bytes_auto(vol_used), sub=f"{fmt_percent(used_pct)} dung lượng phân vùng",
                ),
                dict(
                    icon_name="shield", tone="green", label="Còn trống",
                    value=fmt_bytes_auto(vol_free), sub=f"{fmt_percent(free_pct)} tổng dung lượng",
                ),
            ]))
        elif orphans:
            self.body.addWidget(InfoBanner(
                "Không đọc được danh sách ổ cứng vật lý; bên dưới là thông tin các phân vùng logic.", "warning"
            ))

        self.body.addWidget(section_header(
            "Chi tiết ổ cứng & phân vùng",
            "Model, loại ổ, chuẩn giao tiếp và dung lượng còn trống trên từng phân vùng",
            Badge(f"{len(disks)} ổ", "amber") if disks else None,
        ))

        if disks:
            for disk in disks:
                self.body.addWidget(self._disk_card(disk, sys_drive))
        elif orphans:
            card = Card(margins=(20, 18, 20, 20), spacing=13)
            card.vbox.addWidget(card_header("storage", "amber", "Phân vùng & dung lượng"))
            card.vbox.addWidget(Divider())
            for vol in orphans:
                card.vbox.addWidget(self._volume_block(vol, vol.get("letter") == sys_drive))
            self.body.addWidget(card)
        else:
            self.body.addWidget(_empty_state(
                "storage", "slate", "Không tìm thấy ổ cứng",
                "WMI không trả về ổ cứng vật lý hoặc phân vùng nào. Hãy thử quét lại với quyền Administrator.",
            ))
            return

        self.body.addWidget(InfoBanner(
            "Dung lượng hiển thị theo đơn vị nhị phân giống Windows (1 GB = 1024 MB, 1 TB = 1024 GB). "
            "Dung lượng còn trống được tổng hợp từ các phân vùng có ký tự ổ đĩa."
        ))

    def _disk_card(self, disk: dict[str, Any], sys_drive: str) -> Card:
        is_system_disk = any(v.get("letter") == sys_drive for v in disk.get("volumes", []))
        media = disk.get("media_type") or "Khác"
        media_tone = {"SSD": "accent", "HDD": "amber"}.get(media, "slate")
        bus = disk.get("bus_type") or ""
        bus_tone = "violet" if bus in ("NVMe", "RAID", "SAS") else "slate"
        health = disk.get("health_label") or "Không xác định"
        health_lower = health.lower()
        if health_lower in ("tốt", "healthy", "ok"):
            health_tone = "green"
        elif "cảnh báo" in health_lower or "warning" in health_lower:
            health_tone = "amber"
        elif "lỗi" in health_lower or "unhealthy" in health_lower or "bad" in health_lower:
            health_tone = "red"
        else:
            health_tone = "slate"

        card = Card(margins=(20, 18, 20, 20), spacing=13)
        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(12)
        header.addWidget(IconBadge("storage", "cyan" if media == "SSD" else "amber", 44), 0, Qt.AlignmentFlag.AlignVCenter)
        title_col = QVBoxLayout()
        title_col.setContentsMargins(0, 0, 0, 0)
        title_col.setSpacing(2)
        sub_bits = [f"Ổ #{disk.get('index')}"]
        if is_system_disk:
            sub_bits.append(f"chứa hệ điều hành ({sys_drive})")
        title_col.addWidget(make_label("  •  ".join(sub_bits), "fieldLabel"))
        title_col.addWidget(make_label(nz(disk.get("model")), "cardTitle", wrap=True))
        header.addLayout(title_col, 1)
        header.addWidget(Badge(media, media_tone), 0, Qt.AlignmentFlag.AlignVCenter)
        if disk.get("interface_label"):
            header.addWidget(Badge(disk.get("interface_label"), bus_tone), 0, Qt.AlignmentFlag.AlignVCenter)
        header.addWidget(Badge(f"Sức khỏe: {health}", health_tone), 0, Qt.AlignmentFlag.AlignVCenter)
        card.vbox.addLayout(header)
        card.vbox.addWidget(Divider())

        media_text = media
        if media == "HDD" and disk.get("spindle_speed_rpm"):
            media_text += f"  •  {disk.get('spindle_speed_rpm')} RPM"
        partitions_value = disk.get("partitions_reported")
        if partitions_value is None:
            partitions_value = len(disk.get("volumes", [])) or None
        smart = disk.get("smart") or {}
        fields = [
            {"label": "Dung lượng", "value": fmt_bytes_auto(disk.get("size_bytes"))},
            {"label": "Loại ổ", "value": media_text},
            {"label": "Chuẩn giao tiếp", "value": disk.get("interface_label")},
            {"label": "Sức khỏe", "value": health},
            {"label": "Serial Number", "value": disk.get("serial_number"), "mono": True},
            {"label": "Firmware", "value": disk.get("firmware"), "mono": True},
            {"label": "Số phân vùng", "value": partitions_value},
            {"label": "Power-On Hours", "value": _fmt_poh(smart.get("power_on_hours"))},
            {"label": "Nhiệt độ hiện tại", "value": _fmt_temp(smart.get("temperature_c"))},
        ]
        card.vbox.addWidget(build_fields_grid(fields, columns=3))

        if smart.get("available"):
            card.vbox.addWidget(Divider())
            card.vbox.addWidget(make_label("S.M.A.R.T / ĐỘ TIN CẬY Ổ CỨNG", "fieldLabel"))
            tbw = smart.get("tbw_estimated_tb")
            smart_fields = [
                {"label": "% Health Status", "value": _fmt_health_pct(smart, disk.get("health_label"))},
                {"label": "TBW ước tính (đã ghi)", "value": f"~{tbw:.1f} TB" if tbw is not None else UNKNOWN},
                {"label": "Power-On Hours", "value": _fmt_poh(smart.get("power_on_hours"))},
                {"label": "Nhiệt độ", "value": _fmt_temp(smart.get("temperature_c"))},
                {"label": "Wear (mức mòn)", "value": f"{smart.get('wear_percent'):.1f}%" if smart.get("wear_percent") is not None else UNKNOWN},
                {"label": "Start/Stop Cycles", "value": smart.get("start_stop_cycles")},
                {"label": "Load/Unload Cycles", "value": smart.get("load_unload_cycles")},
                {"label": "Lỗi đọc/ghi chưa sửa", "value": f"{smart.get('read_errors_uncorrected') if smart.get('read_errors_uncorrected') is not None else UNKNOWN} / {smart.get('write_errors_uncorrected') if smart.get('write_errors_uncorrected') is not None else UNKNOWN}"},
            ]
            card.vbox.addWidget(build_fields_grid(smart_fields, columns=4))
        else:
            card.vbox.addWidget(InfoBanner(
                "Không đọc được dữ liệu S.M.A.R.T (Power-On Hours, TBW, nhiệt độ, % Health) cho ổ này. "
                "Hãy thử chạy ứng dụng với quyền Administrator.",
                "warning",
            ))

        volumes = disk.get("volumes", [])
        if volumes:
            card.vbox.addWidget(Divider())
            for vol in volumes:
                card.vbox.addWidget(self._volume_block(vol, vol.get("letter") == sys_drive))
        else:
            card.vbox.addWidget(make_label("Không có phân vùng nào có ký tự ổ đĩa", "cardSubtitle"))
        return card

    def _volume_block(self, vol: dict[str, Any], is_system: bool) -> QWidget:
        block = QWidget()
        row = QHBoxLayout(block)
        row.setContentsMargins(0, 2, 0, 2)
        row.setSpacing(12)
        row.addWidget(_chip(nz(vol.get("letter")), accent=is_system), 0, Qt.AlignmentFlag.AlignTop)

        body = QVBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(7)

        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        top.setSpacing(8)
        label_text = vol.get("label") or ("Ổ hệ thống" if is_system else "Phân vùng không tên")
        name_label = make_label(label_text, "cardTitle")
        top.addWidget(name_label)
        if vol.get("filesystem"):
            top.addWidget(Badge(vol.get("filesystem"), "slate"))
        top.addStretch(1)
        free_text = (
            f"Còn trống {fmt_bytes_auto(vol.get('free_bytes'))} / "
            f"{fmt_bytes_auto(vol.get('size_bytes'))}"
        )
        free_label = make_label(free_text, "fieldValue")
        free_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        top.addWidget(free_label)
        body.addLayout(top)

        used_pct = float(vol.get("used_percent", 0.0))
        free_pct = max(0.0, 100.0 - used_pct)
        body.addWidget(UsageBar(used_pct, height=8))

        detail_row = QHBoxLayout()
        detail_row.setContentsMargins(0, 0, 0, 0)
        detail_row.setSpacing(8)
        detail_row.addWidget(make_label(
            f"Đã dùng {fmt_percent(used_pct)}  •  Còn trống {fmt_percent(free_pct)} "
            f"({fmt_bytes_auto(vol.get('free_bytes'))})",
            "cardSubtitle",
        ))
        detail_row.addStretch(1)
        body.addLayout(detail_row)

        row.addLayout(body, 1)
        return block


# ===========================================================================
# HỆ ĐIỀU HÀNH
# ===========================================================================
class OsPage(BasePage):
    def _build(self, data: dict[str, Any], mode: str = MODE_PRO) -> None:
        os_info = data.get("os", {})
        meta = data.get("meta", {})

        if mode == MODE_STANDARD:
            card = _standard_card(
                os_full_name(os_info), "os", "cyan",
                [
                    {"label": "Phiên bản Windows", "value": os_full_name(os_info), "span": 2},
                    {"label": "Build number", "value": os_info.get("build_full")},
                    {"label": "Kiến trúc", "value": os_info.get("architecture")},
                ],
            )
            self.body.addWidget(card)
            return

        # --- Hero ---
        hero = QFrame()
        hero.setObjectName("osHeroCard")
        layout = QHBoxLayout(hero)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(17)
        layout.addWidget(IconBadge("os", "hero", 72, 38, fg="#BAE6FD", bg="#0E2E4C"), 0, Qt.AlignmentFlag.AlignVCenter)
        col = QVBoxLayout()
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(5)
        col.addWidget(make_label("HỆ ĐIỀU HÀNH", "heroEyebrow"))
        col.addWidget(make_label(os_full_name(os_info), "osHeroName", wrap=True))
        sub_parts = [f"Kiến trúc {nz(os_info.get('architecture'))}"]
        if os_info.get("edition_id"):
            sub_parts.append(f"Ấn bản {os_info.get('edition_id')}")
        if os_info.get("build_full"):
            sub_parts.append(f"Build {os_info.get('build_full')}")
        col.addWidget(make_label("  •  ".join(sub_parts), "heroSubtitle", wrap=True))
        layout.addLayout(col, 1)
        if os_info.get("display_version"):
            layout.addWidget(Badge(f"Phiên bản {os_info.get('display_version')}", "hero"), 0, Qt.AlignmentFlag.AlignTop)
        layout.addWidget(Badge(nz(os_info.get("architecture")), "hero"), 0, Qt.AlignmentFlag.AlignTop)
        self.body.addWidget(hero)

        boot_sub = f"Khởi động {fmt_datetime(os_info.get('last_boot'))}" if os_info.get("last_boot") else None
        self.body.addWidget(_tiles_row([
            dict(
                icon_name="layers", tone="violet", label="Build đầy đủ",
                value=nz(os_info.get("build_full")),
                sub=f"Phiên bản {nz(os_info.get('display_version'))}",
            ),
            dict(
                icon_name="desktop", tone="cyan", label="Kiến trúc",
                value=nz(os_info.get("architecture")),
                sub=os_info.get("installation_type"),
            ),
            dict(
                icon_name="clock", tone="green", label="Thời gian hoạt động",
                value=nz(os_info.get("uptime_text")), sub=boot_sub,
            ),
            dict(
                icon_name="shield", tone="amber", label="Ngày cài đặt",
                value=fmt_date(os_info.get("install_date")) if os_info.get("install_date") else UNKNOWN,
                sub=f"Ấn bản {os_info.get('edition_id')}" if os_info.get("edition_id") else None,
            ),
        ]))

        card = Card(margins=(22, 20, 22, 22), spacing=14)
        card.vbox.addWidget(card_header("os", "cyan", "Thông tin hệ điều hành"))
        card.vbox.addWidget(Divider())
        fields = [
            {"label": "Tên hệ điều hành", "value": os_full_name(os_info)},
            {"label": "Phiên bản (DisplayVersion)", "value": os_info.get("display_version")},
            {"label": "Build đầy đủ", "value": os_info.get("build_full")},
            {"label": "Số hiệu phiên bản", "value": os_info.get("version"), "mono": True},
            {"label": "Kiến trúc", "value": os_info.get("architecture")},
            {"label": "Ấn bản (Edition ID)", "value": os_info.get("edition_id")},
            {"label": "Ngày cài đặt", "value": fmt_date(os_info.get("install_date")) if os_info.get("install_date") else None},
            {"label": "Khởi động gần nhất", "value": fmt_datetime(os_info.get("last_boot")) if os_info.get("last_boot") else None},
            {"label": "Thời gian hoạt động", "value": os_info.get("uptime_text")},
            {"label": "Loại cài đặt", "value": os_info.get("installation_type")},
            {"label": "Thư mục Windows", "value": os_info.get("windows_directory"), "mono": True},
            {"label": "Ổ hệ thống", "value": os_info.get("system_drive")},
            {"label": "Người dùng hiện tại", "value": meta.get("username")},
            {"label": "Tên máy", "value": meta.get("hostname")},
        ]
        card.vbox.addWidget(build_fields_grid(fields, columns=2))
        self.body.addWidget(card)

        self.body.addWidget(InfoBanner(
            "Build đầy đủ được ghép từ BuildNumber và UBR (bản vá tích luỹ) trong registry Windows. "
            "Thời gian hoạt động được tính từ lần khởi động gần nhất (LastBootUpTime)."
        ))


# ---------------------------------------------------------------------------
# Factory
# ---------------------------------------------------------------------------
def create_pages() -> dict[str, BasePage]:
    return {
        "overview": OverviewPage(),
        "cpu": CpuPage(),
        "mainboard": MainboardPage(),
        "ram": RamPage(),
        "gpu": GpuPage(),
        "storage": StoragePage(),
        "os": OsPage(),
    }
