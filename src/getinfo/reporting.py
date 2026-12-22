"""Xuất báo cáo GetInfo theo đúng chế độ đang xem (Standard / Pro).

Bao gồm:
- ``build_report_sections``: nguồn dữ liệu duy nhất (label -> value) cho cả 2 chế độ.
- ``format_markdown``: nội dung Markdown cho nút "Copy toàn bộ".
- ``build_text_pdf``: PDF văn bản/bảng (ReportLab Platypus) với font tiếng Việt.
- ``build_visual_pdf``: PDF trực quan ghép ảnh chụp full-height từng tab.

Phụ thuộc: ``pip install reportlab pillow``
"""

from __future__ import annotations

import io
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from . import APP_NAME, VERSION
from .formatter import (
    UNKNOWN,
    all_volumes,
    fmt_bool,
    fmt_bytes_auto,
    fmt_cache,
    fmt_date,
    fmt_datetime,
    fmt_ghz,
    fmt_mem,
    fmt_percent,
    fmt_scan_time,
    fmt_speed,
    gpu_driver_text,
    join_nonempty,
    nz,
    os_full_name,
    system_disk,
)

MODE_STANDARD = "standard"
MODE_PRO = "pro"
MODE_LABELS = {
    MODE_STANDARD: "Cơ bản (Standard)",
    MODE_PRO: "Chuyên sâu (Pro)",
}

NAVY = "#1B2A4A"
ROW_ALT = "#F2F4F8"
GRID = "#C9D2E0"

ProgressCallback = Callable[[int, str], None]


# ---------------------------------------------------------------------------
# Helpers định dạng bổ sung
# ---------------------------------------------------------------------------
def _fmt_hours(hours: Any) -> str:
    try:
        value = int(hours)
    except (TypeError, ValueError):
        return UNKNOWN
    if value < 0:
        return UNKNOWN
    days = value // 24
    return f"{value:,} giờ (~{days:,} ngày)".replace(",", ".")


def _fmt_temp(temp: Any) -> str:
    try:
        value = float(temp)
    except (TypeError, ValueError):
        return UNKNOWN
    if value <= 0:
        return UNKNOWN
    return f"{value:.0f} °C"


def _fmt_tbw(tbw: Any) -> str:
    if tbw is None:
        return UNKNOWN
    try:
        return f"~{float(tbw):.1f} TB (ước tính)"
    except (TypeError, ValueError):
        return UNKNOWN


def _fmt_cycles(value: Any) -> str:
    if value is None:
        return UNKNOWN
    try:
        return f"{int(value):,}".replace(",", ".")
    except (TypeError, ValueError):
        return UNKNOWN


def _fmt_wear(wear: Any) -> str:
    if wear is None:
        return UNKNOWN
    try:
        return f"{float(wear):.1f}%"
    except (TypeError, ValueError):
        return UNKNOWN


def _fmt_health_percent(pct: Any, label: str | None = None) -> str:
    if pct is not None:
        try:
            return f"{float(pct):.1f}%"
        except (TypeError, ValueError):
            pass
    return UNKNOWN if not label else f"{label} (không có % Health từ SMART)"


def _fmt_virtualization(value: Any) -> str:
    if value is True:
        return "Đã bật trong Firmware (Virtualization Enabled)"
    if value is False:
        return "Chưa bật trong Firmware"
    return UNKNOWN


def _fmt_instruction_sets(cpu: dict[str, Any]) -> str:
    sets = cpu.get("instruction_sets") or []
    if not sets:
        return UNKNOWN
    return ", ".join(str(s) for s in sets) + " (suy luận theo dòng CPU)"


def _fmt_boost(cpu: dict[str, Any]) -> str:
    boost = cpu.get("boost_clock_mhz")
    if not boost:
        return UNKNOWN
    return f"{fmt_ghz(boost)} (ước tính theo mã CPU)"


def _fmt_slots(mem: dict[str, Any]) -> str:
    used = mem.get("slots_used", len(mem.get("modules", [])))
    total = mem.get("slots_total")
    if total:
        return f"{used}/{total} khe đang cắm (còn trống {max(0, int(total) - int(used))} khe)"
    return f"{used} khe đang cắm (chưa rõ tổng số khe)"


def _fmt_volume_line(vol: dict[str, Any]) -> list[tuple[str, str]]:
    return [
        ("Tổng dung lượng", fmt_bytes_auto(vol.get("size_bytes"))),
        ("Còn trống (Free space)", fmt_bytes_auto(vol.get("free_bytes"))),
        ("Đã dùng", f"{fmt_percent(vol.get('used_percent'))} (thanh tiến trình)"),
    ]


def _fmt_upgrade_rows(upgrade: dict[str, Any]) -> list[tuple[str, str]]:
    if not upgrade:
        return [("Chipset", UNKNOWN), ("Nhận định", "Không có dữ liệu phân tích bo mạch chủ.")]
    rows: list[tuple[str, str]] = []
    rows.append(("Chipset", nz(upgrade.get("chipset"))))
    rows.append(("Nền tảng / Socket", f"{nz(upgrade.get('platform'))} • Socket {nz(upgrade.get('socket'))}"))
    rows.append(("Nhận định", nz(upgrade.get("summary"))))
    for idx, rec in enumerate(upgrade.get("recommendations") or [], start=1):
        rows.append((f"Khuyến nghị CPU #{idx}", f"{rec.get('cpu', '')} — {rec.get('note', '')}".strip(" —")))
    if upgrade.get("avoid"):
        rows.append(("Nên tránh", "; ".join(upgrade["avoid"])))
    for idx, warning in enumerate(upgrade.get("warnings") or [], start=1):
        rows.append((f"Cảnh báo VRM / nguồn #{idx}", warning))
    if upgrade.get("psu_recommended_w"):
        rows.append(("Nguồn (PSU) khuyến nghị", f"≥ {upgrade['psu_recommended_w']} W"))
    return rows


# ---------------------------------------------------------------------------
# Nguồn dữ liệu báo cáo (mode-aware)
# ---------------------------------------------------------------------------
def build_report_sections(data: dict[str, Any], mode: str = MODE_PRO) -> list[dict[str, Any]]:
    """Trả về danh sách section: ``{"title": str, "rows": [(label, value), ...]}``.

    Standard chỉ gồm các trường tóm tắt theo yêu cầu; Pro gồm toàn bộ thông số.
    """
    mode = MODE_PRO if mode == MODE_PRO else MODE_STANDARD
    meta = data.get("meta") or {}
    system = data.get("system") or {}
    cpu = data.get("cpu") or {}
    board = data.get("mainboard") or {}
    mem = data.get("memory") or {}
    gpus = data.get("gpus") or []
    st = data.get("storage") or {}
    os_info = data.get("os") or {}
    sections: list[dict[str, Any]] = []

    # ------------------------------------------------------------------ CPU
    if mode == MODE_STANDARD:
        sections.append({
            "title": "CPU",
            "rows": [
                ("Tên model", nz(cpu.get("name"))),
                ("Nhân / Luồng", f"{nz(cpu.get('cores'))} nhân / {nz(cpu.get('threads'))} luồng"),
                ("Xung nhịp hiện tại", fmt_speed(cpu.get("current_clock_mhz"))),
            ],
        })
    else:
        sections.append({
            "title": "CPU",
            "rows": [
                ("Tên đầy đủ", nz(cpu.get("name"))),
                ("Hãng sản xuất", nz(cpu.get("manufacturer"))),
                ("Kiến trúc", nz(cpu.get("architecture"))),
                ("Mô tả / mã hiệu", nz(cpu.get("description"))),
                ("Nhân / Luồng", f"{nz(cpu.get('cores'))} nhân / {nz(cpu.get('threads'))} luồng"),
                ("Socket", nz(cpu.get("socket"))),
                ("Xung nhịp cơ bản", fmt_speed(cpu.get("base_clock_mhz"))),
                ("Xung nhịp Boost", _fmt_boost(cpu)),
                ("Xung nhịp hiện tại", fmt_speed(cpu.get("current_clock_mhz"))),
                ("Bộ nhớ đệm L2", fmt_cache(cpu.get("l2_cache_kb"))),
                ("Bộ nhớ đệm L3", fmt_cache(cpu.get("l3_cache_kb"))),
                ("Số CPU vật lý", nz(cpu.get("processors"))),
                ("Tập lệnh hỗ trợ", _fmt_instruction_sets(cpu)),
                ("Ảo hóa phần cứng (Firmware)", _fmt_virtualization(cpu.get("virtualization"))),
                ("SLAT", fmt_bool(cpu.get("slat"))),
                ("Processor ID", nz(cpu.get("processor_id"))),
                ("Phiên bản", nz(cpu.get("version"))),
            ],
        })

    # ------------------------------------------------------- Mainboard / BIOS
    if mode == MODE_STANDARD:
        sections.append({
            "title": "Mainboard",
            "rows": [
                ("Hãng sản xuất", nz(board.get("manufacturer"))),
                ("Model sản phẩm", nz(board.get("product"))),
            ],
        })
    else:
        bios_date = board.get("bios_date") or ""
        age = f" (cách đây {board.get('bios_age_text')})" if board.get("bios_age_text") else ""
        sys_name = join_nonempty([board.get("system_manufacturer") or "", board.get("system_model") or ""]) or "Máy tự lắp / OEM"
        sections.append({
            "title": "Mainboard & BIOS",
            "rows": [
                ("Hãng sản xuất", nz(board.get("manufacturer"))),
                ("Model sản phẩm", nz(board.get("product"))),
                ("Phiên bản bo mạch", nz(board.get("version"))),
                ("Loại máy", nz(board.get("pc_system_type"))),
                ("Hãng / Model hệ thống", sys_name),
                ("Tên máy (Hostname)", nz(meta.get("hostname") or system.get("hostname"))),
                ("Domain / Workgroup", nz(board.get("domain") or system.get("domain"))),
                ("Hãng BIOS", nz(board.get("bios_vendor"))),
                ("Phiên bản BIOS", nz(board.get("bios_version"))),
                ("Ngày phát hành BIOS (YYYY-MM-DD)", f"{bios_date}{age}" if bios_date else UNKNOWN),
                ("Phiên bản SMBIOS", nz(board.get("smbios_version"))),
                ("Tên BIOS", nz(board.get("bios_name"))),
                ("Phiên bản đầy đủ", nz(board.get("bios_version_raw"))),
            ],
        })
        sections.append({
            "title": "Khuyến nghị nâng cấp (Upgrade Recommendation)",
            "rows": _fmt_upgrade_rows(board.get("upgrade") or {}),
        })

    # ------------------------------------------------------------------ RAM
    ram_type = nz(mem.get("ram_type"))
    speed_bits = []
    if mem.get("configured_speed_mhz"):
        speed_bits.append(f"{fmt_speed(mem.get('configured_speed_mhz'))} (đang chạy)")
    if mem.get("rated_speed_mhz"):
        speed_bits.append(f"{fmt_speed(mem.get('rated_speed_mhz'))} (danh định)")
    if mode == MODE_STANDARD:
        sections.append({
            "title": "RAM",
            "rows": [
                ("Tổng dung lượng", fmt_mem(mem.get("total_bytes"))),
                ("Khe cắm", _fmt_slots(mem)),
                ("Tốc độ Bus đang chạy", fmt_speed(mem.get("configured_speed_mhz"))),
            ],
        })
    else:
        xmp = mem.get("xmp") or {}
        ecc = mem.get("ecc")
        ecc_text = "Không hỗ trợ (None)" if ecc == "None" else nz(ecc)
        sections.append({
            "title": "RAM",
            "rows": [
                ("Tổng dung lượng", fmt_mem(mem.get("total_bytes"))),
                ("Khe cắm", _fmt_slots(mem)),
                ("Loại RAM", ram_type),
                ("Bus đang chạy (ConfiguredClockSpeed)", fmt_speed(mem.get("configured_speed_mhz"))),
                ("Bus thiết kế / danh định (Speed)", fmt_speed(mem.get("rated_speed_mhz"))),
                ("Cấu hình kênh bộ nhớ", nz(mem.get("channel")) + (f" — {mem.get('channel_detail')}" if mem.get("channel_detail") else "")),
                ("ECC", ecc_text),
                ("CAS Latency", f"{mem.get('cas_latency')} (CL)" if mem.get("cas_latency") else f"{UNKNOWN} — {mem.get('cas_latency_note') or ''}".strip(" —")),
                ("Trạng thái XMP / EXPO", nz(xmp.get("text"))),
                ("Dung lượng tối đa hỗ trợ", fmt_mem(mem.get("max_capacity_bytes"))),
            ],
        })
        modules = mem.get("modules") or []
        if modules:
            for mod in modules:
                rows = [
                    ("Hãng sản xuất", nz(mod.get("manufacturer"))),
                    ("Part Number", nz(mod.get("part_number"))),
                    ("Serial Number", nz(mod.get("serial_number"))),
                    ("Dung lượng", fmt_mem(mod.get("capacity_bytes"))),
                    ("Tốc độ đang chạy", fmt_speed(mod.get("configured_speed_mhz"))),
                    ("Tốc độ danh định", fmt_speed(mod.get("speed_mhz"))),
                    ("Loại RAM", nz(mod.get("memory_type"))),
                    ("Định dạng", nz(mod.get("form_factor_label") or mod.get("form_factor"))),
                    ("Điện áp", f"{mod.get('voltage_v'):.2f} V" if mod.get("voltage_v") else UNKNOWN),
                    ("Độ rộng bus", f"{mod.get('data_width')}-bit" if mod.get("data_width") else UNKNOWN),
                    ("Bank", nz(mod.get("bank"))),
                ]
                sections.append({"title": f"RAM — Khe {mod.get('slot')}", "rows": rows})
        else:
            sections.append({
                "title": "RAM — Chi tiết từng khe",
                "rows": [("Chi tiết khe cắm", "Không đọc được dữ liệu Win32_PhysicalMemory")],
            })

    # ------------------------------------------------------------------ GPU
    if not gpus:
        sections.append({
            "title": "Card đồ họa (GPU)",
            "rows": [("Trạng thái", "Không có dữ liệu card đồ họa")],
        })
    for idx, gpu in enumerate(gpus, start=1):
        if mode == MODE_STANDARD:
            rows = [
                ("Tên card đồ họa", nz(gpu.get("name"))),
                ("Dung lượng VRAM", fmt_mem(gpu.get("vram_bytes"))),
            ]
        else:
            refresh = gpu.get("refresh_rate_hz")
            driver = gpu_driver_text(gpu)
            rows = [
                ("Model GPU", nz(gpu.get("name"))),
                ("Loại card", nz(gpu.get("type_label"))),
                ("Hãng sản xuất", nz(gpu.get("vendor_raw") or gpu.get("vendor"))),
                ("Dung lượng VRAM", fmt_mem(gpu.get("vram_bytes"))),
                ("Driver Version (WMI)", nz(gpu.get("driver_version"))),
                ("Driver hãng", nz(gpu.get("vendor_driver_version"))),
                ("Driver tổng hợp", driver),
                ("Ngày phát hành driver", fmt_date(gpu.get("driver_date")) if gpu.get("driver_date") else UNKNOWN),
                ("Độ phân giải hiện tại", nz(gpu.get("resolution"))),
                ("Tần số quét", f"{refresh} Hz" if refresh else UNKNOWN),
                ("Trạng thái", nz(gpu.get("status"))),
                ("Bộ xử lý đồ họa", nz(gpu.get("video_processor"))),
                ("PNP Device ID", nz(gpu.get("pnp_device_id"))),
            ]
        title = "Card đồ họa (GPU)" if len(gpus) == 1 else f"Card đồ họa (GPU) — Card {idx}"
        sections.append({"title": title, "rows": rows})

    # -------------------------------------------------------------- Storage
    vols = all_volumes(data)
    if mode == MODE_STANDARD:
        if vols:
            for vol in vols:
                label = vol.get("label") or ""
                title = f"Ổ đĩa {vol.get('letter')}" + (f" — {label}" if label else "")
                rows = _fmt_volume_line(vol)
                sections.append({"title": title, "rows": rows})
        else:
            sections.append({"title": "Ổ đĩa & phân vùng", "rows": [("Phân vùng", "Không có dữ liệu phân vùng ổ đĩa")]})
    else:
        summary_rows = [
            ("Số ổ cứng vật lý", f"{st.get('disk_count', 0)} ổ ({st.get('ssd_count', 0)} SSD, {st.get('hdd_count', 0)} HDD, {st.get('nvme_count', 0)} NVMe)"),
            ("Tổng dung lượng ổ", fmt_bytes_auto(st.get("total_disk_bytes"))),
            ("Tổng dung lượng phân vùng", fmt_bytes_auto(st.get("volumes_total_bytes"))),
            ("Đã dùng", fmt_bytes_auto(st.get("volumes_used_bytes"))),
            ("Còn trống", fmt_bytes_auto(st.get("volumes_free_bytes"))),
        ]
        sections.append({"title": "Lưu trữ — Tổng quan", "rows": summary_rows})
        disks = st.get("disks") or []
        if not disks:
            sections.append({"title": "Ổ cứng vật lý", "rows": [("Trạng thái", "Không có dữ liệu ổ cứng vật lý")]})
        sys_disk = system_disk(data)
        for idx, disk in enumerate(disks, start=1):
            smart = disk.get("smart") or {}
            media_text = nz(disk.get("media_type"))
            if disk.get("spindle_speed_rpm"):
                media_text += f" • {disk.get('spindle_speed_rpm')} RPM"
            rows = [
                ("Model", nz(disk.get("model"))),
                ("Dung lượng", fmt_bytes_auto(disk.get("size_bytes"))),
                ("Loại ổ", media_text),
                ("Chuẩn giao tiếp", nz(disk.get("interface_label"))),
                ("Serial Number", nz(disk.get("serial_number"))),
                ("Firmware", nz(disk.get("firmware"))),
                ("Sức khỏe (Health Status)", nz(disk.get("health_label"))),
                ("Số phân vùng", nz(disk.get("partitions_reported") if disk.get("partitions_reported") is not None else len(disk.get("volumes") or []))),
                ("S.M.A.R.T — Power-On Hours", _fmt_hours(smart.get("power_on_hours"))),
                ("S.M.A.R.T — TBW (tổng dung lượng đã ghi)", _fmt_tbw(smart.get("tbw_estimated_tb") if smart.get("tbw_estimated_tb") is not None else disk.get("tbw_estimated_tb"))),
                ("S.M.A.R.T — % Health Status", _fmt_health_percent(smart.get("health_percent"), disk.get("health_label"))),
                ("S.M.A.R.T — Nhiệt độ hoạt động", _fmt_temp(smart.get("temperature_c"))),
                ("S.M.A.R.T — Wear (mức mòn)", _fmt_wear(smart.get("wear_percent"))),
                ("Chu kỳ khởi động / tải đầu đọc", f"{_fmt_cycles(smart.get('start_stop_cycles'))} / {_fmt_cycles(smart.get('load_unload_cycles'))}"),
                ("Lỗi đọc / ghi (chưa sửa)", f"{_fmt_cycles(smart.get('read_errors_uncorrected'))} / {_fmt_cycles(smart.get('write_errors_uncorrected'))}"),
            ]
            for vol in disk.get("volumes") or []:
                label = f" [{vol.get('label')}]" if vol.get("label") else ""
                fs = f" ({vol.get('filesystem')})" if vol.get("filesystem") else ""
                rows.append((
                    f"Phân vùng {vol.get('letter')}{label}{fs}",
                    f"{fmt_bytes_auto(vol.get('size_bytes'))} • còn trống {fmt_bytes_auto(vol.get('free_bytes'))} "
                    f"• đã dùng {fmt_percent(vol.get('used_percent'))}",
                ))
            marker = " (chứa hệ điều hành)" if disk is sys_disk else ""
            sections.append({"title": f"Ổ cứng #{idx}{marker} — {nz(disk.get('model'))}", "rows": rows})
        if not disks and vols:
            for vol in vols:
                sections.append({
                    "title": f"Phân vùng {vol.get('letter')}",
                    "rows": [
                        ("Nhãn", nz(vol.get("label"))),
                        ("Hệ thống tệp", nz(vol.get("filesystem"))),
                        ("Tổng dung lượng", fmt_bytes_auto(vol.get("size_bytes"))),
                        ("Còn trống", fmt_bytes_auto(vol.get("free_bytes"))),
                        ("Đã dùng", fmt_percent(vol.get("used_percent"))),
                    ],
                })

    # ------------------------------------------------------------------- OS
    if mode == MODE_STANDARD:
        sections.append({
            "title": "Hệ điều hành",
            "rows": [
                ("Phiên bản Windows", os_full_name(os_info)),
                ("Build number", nz(os_info.get("build_full"))),
                ("Kiến trúc", nz(os_info.get("architecture"))),
            ],
        })
    else:
        boot_text = fmt_datetime(os_info.get("last_boot"))
        if os_info.get("uptime_text"):
            boot_text += f" (đã hoạt động {os_info.get('uptime_text')})"
        sections.append({
            "title": "Hệ điều hành",
            "rows": [
                ("Tên hệ điều hành", os_full_name(os_info)),
                ("Phiên bản (DisplayVersion)", nz(os_info.get("display_version"))),
                ("Build đầy đủ", nz(os_info.get("build_full"))),
                ("Số hiệu phiên bản", nz(os_info.get("version"))),
                ("Kiến trúc", nz(os_info.get("architecture"))),
                ("Ấn bản (Edition ID)", nz(os_info.get("edition_id"))),
                ("Ngày cài đặt", fmt_date(os_info.get("install_date")) if os_info.get("install_date") else UNKNOWN),
                ("Khởi động gần nhất", boot_text),
                ("Thời gian hoạt động", nz(os_info.get("uptime_text"))),
                ("Loại cài đặt", nz(os_info.get("installation_type"))),
                ("Thư mục Windows", nz(os_info.get("windows_directory"))),
                ("Ổ hệ thống", nz(os_info.get("system_drive"))),
                ("Người dùng hiện tại", nz(meta.get("username"))),
                ("Tên máy", nz(meta.get("hostname"))),
            ],
        })
        source_text = "PowerShell / WMI" if meta.get("source") == "powershell" else "Dự phòng (psutil & registry)"
        machine_rows = [
            ("Tên máy (Computer Name)", nz(system.get("hostname") or meta.get("hostname"))),
            ("Người dùng (User)", nz(meta.get("username"))),
            ("Hãng / Model hệ thống", join_nonempty([system.get("manufacturer") or "", system.get("model") or ""]) or "Máy tự lắp / OEM"),
            ("Loại máy", nz(system.get("pc_system_type") or board.get("pc_system_type"))),
            ("Nguồn dữ liệu", source_text),
            ("Thời gian quét", fmt_scan_time(meta.get("scanned_at"))),
            ("Ứng dụng", f"{APP_NAME} v{VERSION}"),
            ("Chế độ báo cáo", MODE_LABELS[MODE_PRO]),
        ]
        for warning in meta.get("warnings") or []:
            machine_rows.append(("Lưu ý khi quét", str(warning)))
        sections.append({"title": "Thông tin máy", "rows": machine_rows})

    return sections


# ---------------------------------------------------------------------------
# Markdown (Copy toàn bộ)
# ---------------------------------------------------------------------------
def _md_value(value: Any) -> str:
    return str(value if value is not None else UNKNOWN).replace("\n", " ").replace("|", "\\|").strip() or UNKNOWN


def format_markdown(data: dict[str, Any], mode: str = MODE_PRO) -> str:
    meta = data.get("meta") or {}
    mode = MODE_PRO if mode == MODE_PRO else MODE_STANDARD
    lines: list[str] = [
        f"# {APP_NAME} v{VERSION} — Báo cáo cấu hình phần cứng",
        "",
        f"- **Máy tính**: {_md_value(meta.get('hostname'))}",
        f"- **Người dùng**: {_md_value(meta.get('username'))}",
        f"- **Thời gian xuất**: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}",
        f"- **Chế độ báo cáo**: {MODE_LABELS[mode]}",
        f"- **Thời gian quét**: {fmt_scan_time(meta.get('scanned_at'))}",
        "",
    ]
    for section in build_report_sections(data, mode):
        lines.append(f"## {section['title']}")
        lines.append("")
        for label, value in section["rows"]:
            lines.append(f"- **{label}**: {_md_value(value)}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


# ---------------------------------------------------------------------------
# Font tiếng Việt cho ReportLab
# ---------------------------------------------------------------------------
_FONTS_REGISTERED = False
_FONT_REGULAR = "Helvetica"
_FONT_BOLD = "Helvetica-Bold"
_FONT_ITALIC = "Helvetica-Oblique"


def _find_font_file(candidates: list[str]) -> str | None:
    search_dirs = [
        Path(r"C:\Windows\Fonts"),
        Path.home() / "AppData/Local/Microsoft/Windows/Fonts",
        Path("/usr/share/fonts/truetype/dejavu"),
        Path("/usr/share/fonts/truetype/roboto/unhinted/RobotoTTF"),
        Path("/Library/Fonts"),
    ]
    for directory in search_dirs:
        if not directory.exists():
            continue
        for name in candidates:
            path = directory / name
            if path.exists():
                return str(path)
    return None


def register_vietnamese_fonts() -> tuple[str, str, str]:
    """Đăng ký font TTF hỗ trợ tiếng Việt (Arial/Roboto/DejaVu); fallback Helvetica."""
    global _FONTS_REGISTERED, _FONT_REGULAR, _FONT_BOLD, _FONT_ITALIC
    if _FONTS_REGISTERED:
        return _FONT_REGULAR, _FONT_BOLD, _FONT_ITALIC
    _FONTS_REGISTERED = True
    try:
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
    except Exception:
        return _FONT_REGULAR, _FONT_BOLD, _FONT_ITALIC

    families = [
        ("Arial", ["arial.ttf"], ["arialbd.ttf"], ["ariali.ttf"]),
        ("Roboto", ["Roboto-Regular.ttf"], ["Roboto-Bold.ttf"], ["Roboto-Italic.ttf"]),
        ("DejaVu", ["DejaVuSans.ttf"], ["DejaVuSans-Bold.ttf"], ["DejaVuSans-Oblique.ttf"]),
    ]
    for name, regular, bold, italic in families:
        regular_path = _find_font_file(regular)
        if not regular_path:
            continue
        bold_path = _find_font_file(bold)
        italic_path = _find_font_file(italic)
        try:
            pdfmetrics.registerFont(TTFont(name, regular_path))
            bold_name = name
            if bold_path:
                pdfmetrics.registerFont(TTFont(f"{name}-Bold", bold_path))
                bold_name = f"{name}-Bold"
            italic_name = name
            if italic_path:
                pdfmetrics.registerFont(TTFont(f"{name}-Italic", italic_path))
                italic_name = f"{name}-Italic"
            from reportlab.pdfbase.pdfmetrics import registerFontFamily

            registerFontFamily(
                name,
                normal=name,
                bold=bold_name,
                italic=italic_name,
                boldItalic=bold_name,
            )
            _FONT_REGULAR, _FONT_BOLD, _FONT_ITALIC = name, bold_name, italic_name
            return _FONT_REGULAR, _FONT_BOLD, _FONT_ITALIC
        except Exception:
            continue
    return _FONT_REGULAR, _FONT_BOLD, _FONT_ITALIC


def _esc(text: Any) -> str:
    s = str(text if text is not None else UNKNOWN)
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _report_meta_lines(data: dict[str, Any], mode: str) -> list[tuple[str, str]]:
    meta = data.get("meta") or {}
    return [
        ("Máy tính (Computer Name)", nz(meta.get("hostname"))),
        ("Người dùng (User)", nz(meta.get("username"))),
        ("Ngày giờ xuất báo cáo", datetime.now().strftime("%d/%m/%Y %H:%M:%S")),
        ("Chế độ báo cáo", MODE_LABELS[mode]),
        ("Thời gian quét", fmt_scan_time(meta.get("scanned_at"))),
        ("Ứng dụng", f"{APP_NAME} v{VERSION}"),
    ]


# ---------------------------------------------------------------------------
# PDF Văn bản / Bảng (Platypus)
# ---------------------------------------------------------------------------
def build_text_pdf(
    data: dict[str, Any],
    mode: str,
    output_path: str | Path,
    progress: ProgressCallback | None = None,
) -> Path:
    """Xuất PDF văn bản/bảng theo đúng chế độ (Standard hoặc Pro)."""
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_LEFT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    def emit(pct: int, msg: str) -> None:
        if progress:
            try:
                progress(pct, msg)
            except Exception:
                pass

    emit(5, "Đang khởi tạo font tiếng Việt...")
    font_regular, font_bold, _ = register_vietnamese_fonts()
    mode = MODE_PRO if mode == MODE_PRO else MODE_STANDARD
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)

    navy = colors.HexColor(NAVY)
    alt = colors.HexColor(ROW_ALT)
    grid = colors.HexColor(GRID)
    ink = colors.HexColor("#1F2937")
    muted = colors.HexColor("#4B5563")

    title_style = ParagraphStyle("GiTitle", fontName=font_bold, fontSize=19, leading=24, textColor=navy, spaceAfter=2)
    subtitle_style = ParagraphStyle("GiSub", fontName=font_regular, fontSize=10, leading=14, textColor=muted, spaceAfter=10)
    h2_style = ParagraphStyle("GiH2", fontName=font_bold, fontSize=12.5, leading=16, textColor=navy, spaceBefore=12, spaceAfter=5)
    cell_label = ParagraphStyle("GiCellLabel", fontName=font_bold, fontSize=8.6, leading=11.5, textColor=ink, alignment=TA_LEFT)
    cell_value = ParagraphStyle("GiCellValue", fontName=font_regular, fontSize=8.6, leading=11.5, textColor=ink, alignment=TA_LEFT)
    head_style = ParagraphStyle("GiHead", fontName=font_bold, fontSize=9.2, leading=12, textColor=colors.white, alignment=TA_LEFT)
    meta_label = ParagraphStyle("GiMetaLabel", fontName=font_bold, fontSize=9, leading=12.5, textColor=ink)
    meta_value = ParagraphStyle("GiMetaValue", fontName=font_regular, fontSize=9, leading=12.5, textColor=ink)
    footer_style = ParagraphStyle("GiFooter", fontName=font_regular, fontSize=8, leading=10, textColor=muted)

    def _footer(canvas, doc):
        canvas.saveState()
        canvas.setStrokeColor(grid)
        canvas.setLineWidth(0.5)
        canvas.line(15 * mm, 13 * mm, A4[0] - 15 * mm, 13 * mm)
        canvas.setFont(font_regular, 7.5)
        canvas.setFillColor(muted)
        canvas.drawString(15 * mm, 9 * mm, f"{APP_NAME} v{VERSION} • Báo cáo {MODE_LABELS[mode]}")
        canvas.drawRightString(A4[0] - 15 * mm, 9 * mm, f"Trang {doc.page}")
        canvas.restoreState()

    story: list[Any] = []
    story.append(Paragraph(f"{_esc(APP_NAME)} — Báo cáo cấu hình phần cứng", title_style))
    story.append(Paragraph(
        f"Phiên bản {VERSION} • Chế độ: <b>{_esc(MODE_LABELS[mode])}</b> • Xuất lúc "
        f"{datetime.now().strftime('%d/%m/%Y %H:%M:%S')}",
        subtitle_style,
    ))

    # Bảng thông tin đầu báo cáo
    meta_rows = [
        [Paragraph(_esc(k), meta_label), Paragraph(_esc(v), meta_value)]
        for k, v in _report_meta_lines(data, mode)
    ]
    meta_table = Table(meta_rows, colWidths=[52 * mm, 125 * mm])
    meta_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#EEF2F7")),
        ("GRID", (0, 0), (-1, -1), 0.4, grid),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(meta_table)

    sections = build_report_sections(data, mode)
    total = len(sections) or 1
    for idx, section in enumerate(sections, start=1):
        emit(8 + int(87 * idx / total), f"Đang khởi tạo PDF văn bản — {section['title']}...")
        story.append(Paragraph(_esc(section["title"]), h2_style))
        rows: list[list[Any]] = [[
            Paragraph("Thông số", head_style),
            Paragraph("Giá trị", head_style),
        ]]
        for label, value in section["rows"]:
            rows.append([
                Paragraph(_esc(label), cell_label),
                Paragraph(_esc(value), cell_value),
            ])
        table = Table(rows, colWidths=[52 * mm, 125 * mm], repeatRows=1, hAlign="LEFT")
        style = [
            ("BACKGROUND", (0, 0), (-1, 0), navy),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.4, grid),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]
        for row_index in range(1, len(rows)):
            if row_index % 2 == 0:
                style.append(("BACKGROUND", (0, row_index), (-1, row_index), alt))
        table.setStyle(TableStyle(style))
        story.append(table)
        story.append(Spacer(1, 4))

    emit(96, "Đang ghi file PDF văn bản...")
    doc = SimpleDocTemplate(
        str(output),
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=15 * mm,
        bottomMargin=18 * mm,
        title=f"{APP_NAME} v{VERSION} — {MODE_LABELS[mode]}",
        author=APP_NAME,
    )
    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    emit(100, "Hoàn tất PDF văn bản")
    return output


# ---------------------------------------------------------------------------
# PDF Trực quan (Visual PDF)
# ---------------------------------------------------------------------------
def build_visual_pdf(
    data: dict[str, Any],
    mode: str,
    images: list[tuple[str, bytes]],
    output_path: str | Path,
    progress: ProgressCallback | None = None,
) -> Path:
    """Ghép các ảnh PNG full-height (bytes) thành một PDF A4 có trang bìa và số trang."""
    from PIL import Image as PILImage
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen import canvas as pdf_canvas

    def emit(pct: int, msg: str) -> None:
        if progress:
            try:
                progress(pct, msg)
            except Exception:
                pass

    emit(5, "Đang khởi tạo font tiếng Việt...")
    font_regular, font_bold, _ = register_vietnamese_fonts()
    mode = MODE_PRO if mode == MODE_PRO else MODE_STANDARD
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)

    page_w, page_h = A4
    margin_x = 13 * mm
    top_margin = 15 * mm
    bottom_margin = 16 * mm
    content_w = page_w - 2 * margin_x
    footer_y = 9 * mm
    header_h = 9 * mm
    avail_h = page_h - top_margin - bottom_margin - header_h - 2 * mm

    navy = colors.HexColor(NAVY)
    muted = colors.HexColor("#4B5563")
    grid = colors.HexColor(GRID)

    # --- Lên kế hoạch trang: trang bìa + các mảnh ảnh ---
    plan: list[dict[str, Any]] = []  # mỗi phần tử là 1 trang ảnh
    emit(10, "Đang tính toán bố cục trang A4...")
    for tab_title, png_bytes in images:
        try:
            with PILImage.open(io.BytesIO(png_bytes)) as im:
                im = im.convert("RGB")
                img_w, img_h = im.size
                scale = content_w / float(img_w)
                full_h = img_h * scale
                if full_h <= avail_h:
                    buf = io.BytesIO()
                    im.save(buf, format="PNG")
                    plan.append({
                        "title": tab_title, "part": 1, "parts": 1,
                        "bytes": buf.getvalue(), "height": full_h, "width": content_w,
                    })
                else:
                    slice_h_px = max(1, int(avail_h / scale))
                    parts = (img_h + slice_h_px - 1) // slice_h_px
                    for part in range(parts):
                        top = part * slice_h_px
                        bottom = min(img_h, top + slice_h_px)
                        if bottom <= top:
                            continue
                        crop = im.crop((0, top, img_w, bottom))
                        buf = io.BytesIO()
                        crop.save(buf, format="PNG")
                        plan.append({
                            "title": tab_title, "part": part + 1, "parts": parts,
                            "bytes": buf.getvalue(), "height": (bottom - top) * scale, "width": content_w,
                        })
        except Exception as exc:
            emit(10, f"Bỏ qua ảnh {tab_title}: {exc}")

    total_pages = 1 + len(plan)

    def draw_footer(c: Any, page_no: int) -> None:
        c.saveState()
        c.setStrokeColor(grid)
        c.setLineWidth(0.5)
        c.line(margin_x, footer_y + 5 * mm, page_w - margin_x, footer_y + 5 * mm)
        c.setFont(font_regular, 7.5)
        c.setFillColor(muted)
        c.drawString(margin_x, footer_y, f"{APP_NAME} v{VERSION} • {MODE_LABELS[mode]}")
        c.drawRightString(page_w - margin_x, footer_y, f"Trang {page_no} / {total_pages}")
        c.restoreState()

    def draw_page_header(c: Any, title: str) -> None:
        c.saveState()
        c.setFont(font_bold, 8.5)
        c.setFillColor(navy)
        c.drawString(margin_x, page_h - top_margin + 1 * mm, title)
        c.setFont(font_regular, 8)
        c.setFillColor(muted)
        meta = data.get("meta") or {}
        c.drawRightString(
            page_w - margin_x, page_h - top_margin + 1 * mm,
            f"{meta.get('hostname') or ''} • {datetime.now().strftime('%d/%m/%Y %H:%M')}",
        )
        c.restoreState()

    c = pdf_canvas.Canvas(str(output), pagesize=A4)
    c.setTitle(f"{APP_NAME} v{VERSION} — Báo cáo trực quan ({MODE_LABELS[mode]})")
    c.setAuthor(APP_NAME)

    # --- Trang bìa ---
    emit(15, "Đang tạo trang bìa PDF trực quan...")
    c.setFillColor(navy)
    c.rect(0, page_h - 78 * mm, page_w, 78 * mm, stroke=0, fill=1)
    c.setFillColor(colors.HexColor("#22D3EE"))
    c.rect(0, page_h - 80 * mm, page_w, 2 * mm, stroke=0, fill=1)
    c.setFillColor(colors.white)
    c.setFont(font_bold, 28)
    c.drawString(margin_x, page_h - 38 * mm, f"{APP_NAME} v{VERSION}")
    c.setFont(font_regular, 13)
    c.setFillColor(colors.HexColor("#CFFAFE"))
    c.drawString(margin_x, page_h - 49 * mm, "Báo cáo cấu hình phần cứng — Visual Report")
    c.setFont(font_bold, 11)
    c.setFillColor(colors.HexColor("#A5F3FC"))
    c.drawString(margin_x, page_h - 63 * mm, f"Chế độ báo cáo: {MODE_LABELS[mode]}")

    info_rows = _report_meta_lines(data, mode)
    y = page_h - 100 * mm
    c.setFont(font_bold, 10)
    c.setFillColor(navy)
    c.drawString(margin_x, y, "THÔNG TIN BÁO CÁO")
    y -= 7 * mm
    for label, value in info_rows:
        c.setFont(font_bold, 9.5)
        c.setFillColor(colors.HexColor("#374151"))
        c.drawString(margin_x, y, f"{label}:")
        c.setFont(font_regular, 9.5)
        c.setFillColor(colors.HexColor("#111827"))
        c.drawString(margin_x + 62 * mm, y, str(value))
        c.setStrokeColor(colors.HexColor("#E5E7EB"))
        c.setLineWidth(0.4)
        c.line(margin_x, y - 2.5 * mm, page_w - margin_x, y - 2.5 * mm)
        y -= 8 * mm

    y -= 6 * mm
    c.setFont(font_bold, 10)
    c.setFillColor(navy)
    c.drawString(margin_x, y, "NỘI DUNG BÁO CÁO")
    y -= 7 * mm
    seen: list[str] = []
    for item in plan:
        if item["title"] not in seen:
            seen.append(item["title"])
    for idx, title in enumerate(seen, start=1):
        c.setFont(font_regular, 9.5)
        c.setFillColor(colors.HexColor("#374151"))
        c.drawString(margin_x, y, f"{idx:02d}.  {title}")
        y -= 6 * mm
        if y < 30 * mm:
            break
    draw_footer(c, 1)

    # --- Các trang ảnh ---
    for index, item in enumerate(plan, start=1):
        emit(15 + int(75 * index / max(1, len(plan))), f"Đang dàn trang ảnh: {item['title']}...")
        c.showPage()
        header_title = item["title"]
        if item["parts"] > 1:
            header_title += f"  ({item['part']}/{item['parts']})"
        draw_page_header(c, header_title)
        img_y = page_h - top_margin - header_h - item["height"]
        # Viền bo nhẹ quanh ảnh
        try:
            c.setStrokeColor(colors.HexColor("#CBD5E1"))
            c.setLineWidth(0.6)
            c.roundRect(
                margin_x - 1.5, img_y - 1.5, item["width"] + 3, item["height"] + 3, 3, stroke=1, fill=0,
            )
        except Exception:
            pass
        c.drawImage(
            ImageReader(io.BytesIO(item["bytes"])),
            margin_x, img_y, width=item["width"], height=item["height"],
            preserveAspectRatio=True, mask="auto",
        )
        draw_footer(c, index + 1)

    emit(96, "Đang ghi file PDF trực quan...")
    c.showPage()
    c.save()
    emit(100, "Hoàn tất PDF trực quan")
    return output
