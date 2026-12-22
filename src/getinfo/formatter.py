"""Định dạng dữ liệu phần cứng thành văn bản / JSON và các helper hiển thị."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any

UNKNOWN = "Không xác định"
SEPARATOR = "─" * 52

# ---------------------------------------------------------------------------
# Định dạng số liệu
# ---------------------------------------------------------------------------
def fmt_bytes_auto(num_bytes: Any) -> str:
    """Dung lượng ổ cứng: GB/TB theo quy ước Windows (1 TB = 1024 GB)."""
    try:
        value = float(num_bytes or 0)
    except (TypeError, ValueError):
        return UNKNOWN
    if value <= 0:
        return UNKNOWN
    tib = value / (1024 ** 4)
    gib = value / (1024 ** 3)
    mib = value / (1024 ** 2)
    if tib >= 1:
        return f"{tib:.2f} TB"
    if gib >= 1:
        return f"{gib:.1f} GB"
    if mib >= 1:
        return f"{mib:.0f} MB"
    return f"{int(value)} B"


def fmt_mem(num_bytes: Any) -> str:
    """Dung lượng RAM / VRAM: 16 GB, 512 MB, 15.9 GB..."""
    try:
        value = float(num_bytes or 0)
    except (TypeError, ValueError):
        return UNKNOWN
    if value <= 0:
        return UNKNOWN
    gib = value / (1024 ** 3)
    mib = value / (1024 ** 2)
    if gib >= 1:
        if abs(gib - round(gib)) < 0.005:
            return f"{int(round(gib))} GB"
        return f"{gib:.1f} GB"
    return f"{mib:.0f} MB"


def fmt_speed(mhz: Any) -> str:
    try:
        value = int(mhz)
    except (TypeError, ValueError):
        return UNKNOWN
    if value <= 0:
        return UNKNOWN
    return f"{value} MHz"


def fmt_ghz(mhz: Any) -> str:
    try:
        value = float(mhz)
    except (TypeError, ValueError):
        return UNKNOWN
    if value <= 0:
        return UNKNOWN
    return f"{value / 1000:.2f} GHz"


def fmt_cache(kb: Any) -> str:
    try:
        value = int(kb or 0)
    except (TypeError, ValueError):
        return UNKNOWN
    if value <= 0:
        return UNKNOWN
    if value >= 1024:
        mb = value / 1024
        if abs(mb - round(mb)) < 0.01:
            return f"{int(round(mb))} MB"
        return f"{mb:.1f} MB"
    return f"{value} KB"


def fmt_percent(percent: Any) -> str:
    try:
        value = float(percent)
    except (TypeError, ValueError):
        return UNKNOWN
    return f"{value:.1f}%"


def fmt_date(iso_date: str | None) -> str:
    if not iso_date:
        return UNKNOWN
    try:
        return datetime.strptime(iso_date[:10], "%Y-%m-%d").strftime("%d/%m/%Y")
    except (ValueError, TypeError):
        return str(iso_date)


def fmt_datetime(iso_dt: str | None) -> str:
    if not iso_dt:
        return UNKNOWN
    try:
        dt = datetime.fromisoformat(iso_dt)
        return dt.strftime("%d/%m/%Y %H:%M:%S")
    except (ValueError, TypeError):
        return str(iso_dt)


def fmt_scan_time(iso_dt: str | None) -> str:
    if not iso_dt:
        return UNKNOWN
    try:
        dt = datetime.fromisoformat(iso_dt)
        return dt.astimezone().strftime("%d/%m/%Y %H:%M:%S")
    except (ValueError, TypeError):
        return str(iso_dt)


def fmt_scan_clock(iso_dt: str | None) -> str:
    if not iso_dt:
        return "--:--:--"
    try:
        return datetime.fromisoformat(iso_dt).astimezone().strftime("%H:%M:%S")
    except (ValueError, TypeError):
        return "--:--:--"


def fmt_bool(value: bool | None) -> str:
    if value is True:
        return "Có"
    if value is False:
        return "Không"
    return UNKNOWN


def nz(value: Any, fallback: str = UNKNOWN) -> str:
    if value is None:
        return fallback
    text = str(value).strip()
    return text if text else fallback


def join_nonempty(parts: list[str] | tuple[str, ...], sep: str = " ") -> str:
    return sep.join(p for p in parts if p)


# ---------------------------------------------------------------------------
# Các helper truy vấn dữ liệu
# ---------------------------------------------------------------------------
def all_volumes(data: dict[str, Any]) -> list[dict[str, Any]]:
    vols: list[dict[str, Any]] = []
    for disk in data.get("storage", {}).get("disks", []):
        vols.extend(disk.get("volumes", []))
    if not vols:
        vols = list(data.get("storage", {}).get("orphan_volumes", []))
    return sorted(vols, key=lambda v: v.get("letter", ""))


def find_volume(data: dict[str, Any], letter: str) -> dict[str, Any] | None:
    letter = letter.upper()
    for vol in all_volumes(data):
        if str(vol.get("letter", "")).upper() == letter:
            return vol
    return None


def system_volume(data: dict[str, Any]) -> dict[str, Any] | None:
    drive = str(data.get("os", {}).get("system_drive") or "C:").upper()
    if not drive.endswith(":"):
        drive += ":"
    vol = find_volume(data, drive)
    if vol:
        return vol
    if drive != "C:":
        vol = find_volume(data, "C:")
        if vol:
            return vol
    vols = all_volumes(data)
    return vols[0] if vols else None


def system_disk(data: dict[str, Any]) -> dict[str, Any] | None:
    drive = str(data.get("os", {}).get("system_drive") or "C:").upper()
    if not drive.endswith(":"):
        drive += ":"
    for disk in data.get("storage", {}).get("disks", []):
        if any(v.get("letter", "").upper() in (drive, "C:") for v in disk.get("volumes", [])):
            return disk
    disks = data.get("storage", {}).get("disks", [])
    return disks[0] if disks else None


def primary_gpu(data: dict[str, Any]) -> dict[str, Any] | None:
    gpus = data.get("gpus") or []
    if not gpus:
        return None
    for gpu in gpus:
        if gpu.get("type") == "discrete":
            return gpu
    return gpus[0]


def os_full_name(os_info: dict[str, Any]) -> str:
    name = nz(os_info.get("name"))
    version = os_info.get("display_version")
    return f"{name} {version}".strip() if version else name


def gpu_driver_text(gpu: dict[str, Any]) -> str:
    wmi = nz(gpu.get("driver_version"))
    vendor_ver = gpu.get("vendor_driver_version")
    if vendor_ver:
        vendor = gpu.get("vendor") or "hãng"
        if wmi != UNKNOWN:
            return f"{wmi} ({vendor} {vendor_ver})"
        return f"{vendor} {vendor_ver}"
    return wmi


def storage_summary_line(data: dict[str, Any]) -> str:
    st = data.get("storage", {})
    count = st.get("disk_count", 0)
    if not count:
        return "Không có dữ liệu ổ cứng"
    parts = [f"{st.get('ssd_count', 0)} SSD"]
    if st.get("nvme_count"):
        parts.append(f"{st.get('nvme_count', 0)} NVMe")
    parts.append(f"{st.get('hdd_count', 0)} HDD")
    return f"{count} ổ • {fmt_bytes_auto(st.get('total_disk_bytes'))} • " + " • ".join(parts)


# ---------------------------------------------------------------------------
# Báo cáo văn bản
# ---------------------------------------------------------------------------
def _format_standard_report(data: dict[str, Any]) -> str:
    """Báo cáo văn bản gọn nhẹ cho chế độ Cơ bản (Standard)."""
    from .reporting import MODE_STANDARD, build_report_sections

    meta = data.get("meta", {})
    out: list[str] = [
        "THÔNG TIN CẤU HÌNH MÁY TÍNH (CHẾ ĐỘ CƠ BẢN)",
        f"Máy: {nz(meta.get('hostname'))}",
        f"Người dùng: {nz(meta.get('username'))}",
        f"Thời gian quét: {fmt_scan_time(meta.get('scanned_at'))}",
        f"Ứng dụng: GetInfo {meta.get('app_version', '')}".rstrip(),
    ]
    for section in build_report_sections(data, MODE_STANDARD):
        out.extend(["", SEPARATOR, section["title"].upper(), SEPARATOR])
        for label, value in section["rows"]:
            out.append(f"• {label}: {value}")
    return "\n".join(out).rstrip() + "\n"


def format_report(data: dict[str, Any], mode: str = "pro") -> str:
    """Báo cáo văn bản. ``mode='standard'`` chỉ gồm thông số tóm tắt; mặc định 'pro' đầy đủ."""
    if str(mode).lower() == "standard":
        return _format_standard_report(data)
    meta = data.get("meta", {})
    system = data.get("system", {})
    cpu = data.get("cpu", {})
    board = data.get("mainboard", {})
    mem = data.get("memory", {})
    gpus = data.get("gpus", [])
    st = data.get("storage", {})
    os_info = data.get("os", {})

    out: list[str] = []
    add = out.append

    add("THÔNG TIN CẤU HÌNH MÁY TÍNH")
    add(f"Máy: {nz(meta.get('hostname'))}")
    add(f"Thời gian quét: {fmt_scan_time(meta.get('scanned_at'))}")
    add(f"Ứng dụng: GetInfo {meta.get('app_version', '')}".rstrip())

    # --- CPU ---
    add("")
    add(SEPARATOR)
    add("CPU")
    add(SEPARATOR)
    add(f"• Tên: {nz(cpu.get('name'))}")
    add(f"• Hãng sản xuất: {nz(cpu.get('manufacturer'))}")
    arch = nz(cpu.get("architecture"))
    if cpu.get("description"):
        arch += f" — {cpu.get('description')}"
    add(f"• Kiến trúc: {arch}")
    if cpu.get("cores") is not None or cpu.get("threads") is not None:
        cores = cpu.get("cores") if cpu.get("cores") is not None else UNKNOWN
        threads = cpu.get("threads") if cpu.get("threads") is not None else UNKNOWN
        add(f"• Nhân / Luồng: {cores} nhân / {threads} luồng")
    add(f"• Xung nhịp cơ bản (WMI): {fmt_speed(cpu.get('base_clock_mhz'))}")
    add(f"• Xung nhịp tối đa (WMI): {fmt_speed(cpu.get('max_clock_mhz'))}")
    add(f"• Xung nhịp hiện tại: {fmt_speed(cpu.get('current_clock_mhz'))}")
    if cpu.get("boost_clock_mhz"):
        add(f"• Xung nhịp Boost (ước tính theo mã CPU): {fmt_ghz(cpu.get('boost_clock_mhz'))}")
    if cpu.get("instruction_sets"):
        add(f"• Tập lệnh hỗ trợ (suy luận): {', '.join(str(s) for s in cpu.get('instruction_sets'))}")
    caches = []
    if cpu.get("l2_cache_kb"):
        caches.append(f"L2 {fmt_cache(cpu.get('l2_cache_kb'))}")
    if cpu.get("l3_cache_kb"):
        caches.append(f"L3 {fmt_cache(cpu.get('l3_cache_kb'))}")
    add(f"• Bộ nhớ đệm: {' • '.join(caches) if caches else UNKNOWN}")
    add(f"• Socket: {nz(cpu.get('socket'))}")
    add(f"• Ảo hóa (VT-x / AMD-V): {fmt_bool(cpu.get('virtualization'))} • SLAT: {fmt_bool(cpu.get('slat'))}")
    if cpu.get("processor_id"):
        add(f"• Processor ID: {cpu.get('processor_id')}")
    if cpu.get("version"):
        add(f"• Phiên bản: {cpu.get('version')}")

    # --- Mainboard / BIOS ---
    add("")
    add(SEPARATOR)
    add("MAINBOARD & BIOS")
    add(SEPARATOR)
    add(f"• Hãng bo mạch chủ: {nz(board.get('manufacturer'))}")
    add(f"• Model bo mạch chủ: {nz(board.get('product'))}")
    add(f"• Phiên bản bo mạch: {nz(board.get('version'))}")
    add(f"• Hãng BIOS: {nz(board.get('bios_vendor'))}")
    add(f"• Phiên bản BIOS: {nz(board.get('bios_version'))}")
    bios_date = fmt_date(board.get("bios_date")) if board.get("bios_date") else UNKNOWN
    if board.get("bios_age_text"):
        bios_date += f" (cách đây {board.get('bios_age_text')})"
    add(f"• Ngày phát hành BIOS: {bios_date}")
    if board.get("smbios_version"):
        add(f"• SMBIOS: {board.get('smbios_version')}")
    sys_mfg = board.get("system_manufacturer")
    sys_model = board.get("system_model")
    sys_name = join_nonempty([sys_mfg or "", sys_model or ""]) or "Máy tự lắp / OEM"
    add(f"• Hệ thống: {sys_name} • {nz(board.get('pc_system_type'))}")
    upgrade = board.get("upgrade") or {}
    if upgrade:
        add(f"• Chipset: {nz(upgrade.get('chipset'))} • Nền tảng: {nz(upgrade.get('platform'))} • Socket: {nz(upgrade.get('socket'))}")
        if upgrade.get("summary"):
            add(f"• Khuyến nghị nâng cấp: {upgrade.get('summary')}")
        for rec in upgrade.get("recommendations") or []:
            add(f"  - Đề xuất: {rec.get('cpu')} — {rec.get('note')}")
        if upgrade.get("avoid"):
            add(f"  - Nên tránh: {'; '.join(upgrade.get('avoid'))}")
        for warning in upgrade.get("warnings") or []:
            add(f"  - Cảnh báo: {warning}")

    # --- RAM ---
    add("")
    add(SEPARATOR)
    add("RAM")
    add(SEPARATOR)
    total_text = fmt_mem(mem.get("total_bytes"))
    usage = mem.get("usage") or {}
    if usage.get("total_bytes"):
        total_text += (
            f" (hệ điều hành sử dụng {fmt_mem(usage.get('used_bytes'))} / "
            f"{fmt_mem(usage.get('total_bytes'))} khả dụng — {fmt_percent(usage.get('percent'))})"
        )
    add(f"• Tổng dung lượng: {total_text}")
    slots_total = mem.get("slots_total")
    slots_used = mem.get("slots_used", len(mem.get("modules", [])))
    slots_text = f"{slots_used}/{slots_total} khe đang cắm" if slots_total else f"{slots_used} khe đang cắm (chưa rõ tổng số khe)"
    if slots_total:
        slots_text += f" • còn trống {max(0, slots_total - slots_used)} khe"
    if mem.get("max_capacity_bytes"):
        slots_text += f" • hỗ trợ tối đa {fmt_mem(mem.get('max_capacity_bytes'))}"
    add(f"• Khe cắm: {slots_text}")
    type_text = nz(mem.get("ram_type"))
    speed_bits = []
    if mem.get("configured_speed_mhz"):
        speed_bits.append(f"{fmt_speed(mem.get('configured_speed_mhz'))} (đang chạy)")
    if mem.get("rated_speed_mhz"):
        speed_bits.append(f"{fmt_speed(mem.get('rated_speed_mhz'))} (danh định)")
    add(f"• Loại RAM: {type_text}" + (f" • {' / '.join(speed_bits)}" if speed_bits else ""))
    ecc = mem.get("ecc")
    ecc_text = "Không hỗ trợ (None)" if ecc == "None" else nz(ecc)
    add(f"• ECC: {ecc_text}")
    if mem.get("channel"):
        add(f"• Cấu hình kênh bộ nhớ: {mem.get('channel')}" + (f" — {mem.get('channel_detail')}" if mem.get("channel_detail") else ""))
    xmp = mem.get("xmp") or {}
    if xmp.get("text"):
        add(f"• XMP / EXPO: {xmp.get('text')}")
    add(f"• CAS Latency: {mem.get('cas_latency') if mem.get('cas_latency') else 'Không đọc được qua WMI/SMBIOS'}")
    modules = mem.get("modules", [])
    if modules:
        for mod in modules:
            mfg = nz(mod.get("manufacturer"))
            part = nz(mod.get("part_number"))
            typ = nz(mod.get("memory_type"))
            form = mod.get("form_factor_label") or nz(mod.get("form_factor"))
            speed_text = fmt_speed(mod.get("configured_speed_mhz"))
            if mod.get("speed_mhz") and mod.get("speed_mhz") != mod.get("configured_speed_mhz"):
                speed_text += f" (danh định {fmt_speed(mod.get('speed_mhz'))})"
            extra = [typ, form]
            if mod.get("voltage_v"):
                extra.append(f"{mod.get('voltage_v'):.2f} V")
            serial = f" | SN {mod.get('serial_number')}" if mod.get("serial_number") else ""
            add(
                f"• Khe {mod.get('slot')}: {fmt_mem(mod.get('capacity_bytes'))} | {mfg} | {part}{serial} | "
                f"{speed_text} | {' | '.join(extra)}"
            )
    else:
        add("• Chi tiết từng khe: Không có dữ liệu")

    # --- GPU ---
    add("")
    add(SEPARATOR)
    add(f"GPU / CARD ĐỒ HỌA ({len(gpus)})")
    add(SEPARATOR)
    if not gpus:
        add("• Không có dữ liệu card đồ họa")
    for idx, gpu in enumerate(gpus, start=1):
        add(f"• Card {idx}: {nz(gpu.get('name'))}")
        add(f"  - Loại: {nz(gpu.get('type_label'))} • Hãng: {nz(gpu.get('vendor'))}")
        vram = fmt_mem(gpu.get("vram_bytes"))
        if gpu.get("vram_source") == "wmi_capped":
            vram += " (WMI có thể giới hạn ở 4 GB)"
        add(f"  - VRAM: {vram}")
        driver_text = gpu_driver_text(gpu)
        if gpu.get("driver_date"):
            driver_text += f" • ngày {fmt_date(gpu.get('driver_date'))}"
        add(f"  - Driver: {driver_text}")
        status_bits = []
        if gpu.get("status"):
            status_bits.append(f"Trạng thái: {gpu.get('status')}")
        if gpu.get("resolution"):
            status_bits.append(f"Độ phân giải hiện tại: {gpu.get('resolution')}")
        if gpu.get("refresh_rate_hz"):
            status_bits.append(f"Tần số quét: {gpu.get('refresh_rate_hz')} Hz")
        if status_bits:
            add(f"  - {' • '.join(status_bits)}")
        if gpu.get("pnp_device_id"):
            add(f"  - PNP Device ID: {gpu.get('pnp_device_id')}")

    # --- Storage ---
    add("")
    add(SEPARATOR)
    add("LƯU TRỮ")
    add(SEPARATOR)
    vols = all_volumes(data)
    if st.get("disk_count"):
        vol_used = st.get("volumes_used_bytes", 0)
        vol_total = st.get("volumes_total_bytes", 0)
        used_pct = (vol_used / vol_total * 100.0) if vol_total else 0.0
        add(
            f"• Tổng quan: {st.get('disk_count')} ổ ({st.get('ssd_count', 0)} SSD, "
            f"{st.get('hdd_count', 0)} HDD) • {fmt_bytes_auto(st.get('total_disk_bytes'))} • "
            f"đã dùng {fmt_bytes_auto(vol_used)} ({fmt_percent(used_pct)}), "
            f"còn trống {fmt_bytes_auto(st.get('volumes_free_bytes'))}"
        )
    disks = st.get("disks", [])
    if not disks:
        add("• Không có dữ liệu ổ cứng vật lý")
    sys_disk = system_disk(data)
    for idx, disk in enumerate(disks, start=1):
        marker = " (ổ chứa hệ điều hành)" if sys_disk is disk else ""
        add(f"• Ổ {idx}{marker}: {nz(disk.get('model'))}")
        meta_bits = [
            fmt_bytes_auto(disk.get("size_bytes")),
            nz(disk.get("media_type")),
            nz(disk.get("interface_label")),
        ]
        if disk.get("spindle_speed_rpm"):
            meta_bits.append(f"{disk.get('spindle_speed_rpm')} RPM")
        if disk.get("firmware"):
            meta_bits.append(f"Firmware {disk.get('firmware')}")
        if disk.get("health_label"):
            meta_bits.append(f"Sức khỏe: {disk.get('health_label')}")
        add("  - " + " • ".join(meta_bits))
        if disk.get("serial_number"):
            add(f"  - Serial: {disk.get('serial_number')}")
        smart = disk.get("smart") or {}
        if smart.get("available"):
            poh = smart.get("power_on_hours")
            tbw = smart.get("tbw_estimated_tb")
            health_pct = smart.get("health_percent")
            temp = smart.get("temperature_c")
            smart_bits = [
                f"Power-On Hours: {poh} giờ" if poh is not None else "Power-On Hours: Không xác định",
                f"TBW ước tính: ~{tbw} TB" if tbw is not None else "TBW: Không xác định",
                f"Health: {health_pct}%" if health_pct is not None else "Health: Không xác định",
                f"Nhiệt độ: {temp:.0f} °C" if temp else "Nhiệt độ: Không xác định",
            ]
            add("  - S.M.A.R.T: " + " • ".join(smart_bits))
        if disk.get("volumes"):
            for vol in disk.get("volumes", []):
                label = f" [{vol.get('label')}]" if vol.get("label") else ""
                fs = f" [{vol.get('filesystem')}]" if vol.get("filesystem") else ""
                add(
                    f"  - Phân vùng {vol.get('letter')}{label}{fs}: {fmt_bytes_auto(vol.get('size_bytes'))}, "
                    f"còn trống {fmt_bytes_auto(vol.get('free_bytes'))} "
                    f"({fmt_percent(100.0 - float(vol.get('used_percent', 0.0)))}) • "
                    f"đã dùng {fmt_percent(vol.get('used_percent'))}"
                )
        else:
            add("  - Phân vùng: Không có phân vùng có ký tự ổ đĩa")
    if not disks and vols:
        for vol in vols:
            add(
                f"• Phân vùng {vol.get('letter')} [{nz(vol.get('filesystem'))}]: "
                f"{fmt_bytes_auto(vol.get('size_bytes'))}, còn trống {fmt_bytes_auto(vol.get('free_bytes'))} "
                f"({fmt_percent(100.0 - float(vol.get('used_percent', 0.0)))})"
            )

    # --- OS ---
    add("")
    add(SEPARATOR)
    add("HỆ ĐIỀU HÀNH")
    add(SEPARATOR)
    add(f"• Tên hệ điều hành: {os_full_name(os_info)}")
    add(f"• Phiên bản: {nz(os_info.get('display_version'))} • Ấn bản: {nz(os_info.get('edition_id'))}")
    build_text = nz(os_info.get("build_full"))
    if os_info.get("version"):
        build_text += f" ({os_info.get('version')})"
    add(f"• Build: {build_text}")
    add(f"• Kiến trúc: {nz(os_info.get('architecture'))}")
    add(f"• Ngày cài đặt: {fmt_date(os_info.get('install_date'))}")
    boot_text = fmt_datetime(os_info.get("last_boot"))
    if os_info.get("uptime_text"):
        boot_text += f" (đã hoạt động {os_info.get('uptime_text')})"
    add(f"• Khởi động gần nhất: {boot_text}")
    if os_info.get("windows_directory"):
        add(f"• Thư mục Windows: {os_info.get('windows_directory')}")

    # --- System / meta ---
    add("")
    add(SEPARATOR)
    add("THÔNG TIN MÁY")
    add(SEPARATOR)
    add(f"• Tên máy: {nz(system.get('hostname') or meta.get('hostname'))}")
    sys_text = join_nonempty([system.get("manufacturer") or "", system.get("model") or ""]) or "Máy tự lắp / OEM"
    add(f"• Hãng / Model: {sys_text}")
    add(f"• Loại máy: {nz(system.get('pc_system_type'))}")
    if meta.get("username"):
        add(f"• Người dùng: {meta.get('username')}")
    source_text = "PowerShell / WMI" if meta.get("source") == "powershell" else "Dự phòng (psutil & registry)"
    scan_time = meta.get("scan_seconds")
    if scan_time is not None:
        source_text += f" • thời gian quét {scan_time:.2f} giây"
    add(f"• Nguồn dữ liệu: {source_text}")

    if cpu and cpu.get("max_clock_mhz"):
        add("")
        add(
            "Ghi chú: WMI công bố xung nhịp danh định/tối đa (MaxClockSpeed) và xung nhịp hiện tại; "
            "xung nhịp Boost thực tế có thể cao hơn tùy CPU và điều kiện tải/nhiệt."
        )

    warnings = meta.get("warnings") or []
    if warnings:
        add("")
        add("LƯU Ý KHI QUÉT")
        for warning in warnings:
            add(f"• {warning}")

    return "\n".join(out).rstrip() + "\n"


def format_json(data: dict[str, Any]) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"
