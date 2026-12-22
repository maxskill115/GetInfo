"""Thu thập và chuẩn hoá thông tin phần cứng Windows.

Nguồn chính: PowerShell (CIM/WMI + registry + storage reliability) thông qua
``collector.ps1``. Nguồn dự phòng: psutil / registry / platform (thông tin cơ bản)
để ứng dụng vẫn hoạt động nếu PowerShell gặp sự cố.

Phụ thuộc (v1.1.1): ``pip install PySide6 psutil reportlab pillow``
"""

from __future__ import annotations

import getpass
import json
import os
import platform
import re
import shutil
import socket
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

try:  # psutil là dependency chính thức nhưng vẫn cho phép thiếu để dễ debug.
    import psutil  # type: ignore
except Exception:  # pragma: no cover - chỉ xảy ra khi thiếu package
    psutil = None  # type: ignore

from . import APP_NAME, VERSION
from .cpu_features import infer_boost_clock_mhz, infer_instruction_sets
from .upgrade import recommend_upgrade

APP_VERSION = VERSION
IS_WINDOWS = sys.platform == "win32"
CREATE_NO_WINDOW = 0x08000000 if IS_WINDOWS else 0

ProgressCallback = Callable[[int, str], None]

# ---------------------------------------------------------------------------
# Bảng ánh xạ mã WMI / SMBIOS
# ---------------------------------------------------------------------------
ARCHITECTURES = {
    0: "x86 (32-bit)",
    1: "MIPS",
    2: "Alpha",
    3: "PowerPC",
    5: "ARM",
    6: "IA-64",
    9: "x64 (64-bit)",
    12: "ARM64",
}

SMBIOS_MEMORY_TYPES = {
    1: "Other", 2: "Unknown", 3: "DRAM", 4: "EDRAM", 5: "VRAM", 6: "SRAM",
    7: "RAM", 8: "ROM", 9: "FLASH", 10: "EEPROM", 11: "FEPROM", 12: "EPROM",
    13: "CDRAM", 14: "3DRAM", 15: "SDRAM", 16: "SGRAM", 17: "RDRAM", 18: "DDR",
    19: "DDR2", 20: "DDR2 FB-DIMM", 24: "DDR3", 25: "FBD2", 26: "DDR4",
    27: "LPDDR", 28: "LPDDR2", 29: "LPDDR3", 30: "LPDDR4", 31: "Logical non-volatile device",
    32: "HBM", 33: "HBM2", 34: "DDR5", 35: "LPDDR5", 36: "HBM3",
}

MEMORY_TYPES_LEGACY = {
    0: "Unknown", 1: "Other", 2: "DRAM", 3: "Synchronous DRAM", 4: "Cache DRAM",
    5: "EDO", 6: "EDRAM", 7: "VRAM", 8: "SRAM", 9: "RAM", 10: "ROM", 11: "Flash",
    12: "EEPROM", 13: "FEPROM", 14: "EPROM", 15: "CDRAM", 16: "3DRAM", 17: "SDRAM",
    18: "SGRAM", 19: "RDRAM", 20: "DDR", 21: "DDR2", 22: "DDR2 FB-DIMM", 24: "DDR3",
    25: "FBD2",
}

FORM_FACTORS = {
    1: "Other", 2: "Unknown", 3: "SIMM", 4: "SIP", 5: "Chip", 6: "DIP", 7: "ZIP",
    8: "DIMM", 9: "TSOP", 10: "PGA", 11: "RIMM", 12: "SODIMM", 13: "SRIMM",
    14: "SMD", 15: "SSMP", 16: "QFP", 17: "TQFP", 18: "SOJ", 19: "LCC", 20: "PLCC",
    21: "BGA", 22: "FPBGA", 23: "LGA",
}

ECC_MODES = {
    1: "Other", 2: "Unknown", 3: "None", 4: "Parity", 5: "Single-bit ECC",
    6: "Multi-bit ECC", 7: "CRC",
}

PC_SYSTEM_TYPES = {
    1: "Máy để bàn (Desktop)",
    2: "Laptop / Máy di động",
    3: "Máy trạm (Workstation)",
    4: "Máy chủ (Server)",
    5: "Máy chủ (SOHO Server)",
    6: "Thiết bị chuyên dụng (Appliance PC)",
    7: "Máy chủ hiệu năng cao",
    8: "Máy tính bảng (Slate)",
}

BUS_LABELS = {
    "NVMe": "NVMe (PCIe)",
    "SATA": "SATA",
    "SAS": "SAS",
    "USB": "USB",
    "RAID": "RAID",
    "iSCSI": "iSCSI",
    "SCSI": "SCSI",
    "ATA": "ATA / IDE",
    "ATAPI": "ATAPI",
    "Virtual": "Virtual",
    "File Backed Virtual": "File Backed Virtual",
    "Storage Spaces": "Storage Spaces",
    "MMC": "MMC",
    "SD": "SD",
    "UFS": "UFS",
    "IDE": "IDE / SATA (WMI)",
}

PCI_VENDORS = {
    "10DE": ("NVIDIA", "nvidia"),
    "1002": ("AMD", "amd"),
    "1022": ("AMD", "amd"),
    "8086": ("Intel", "intel"),
    "1414": ("Microsoft", "microsoft"),
    "15AD": ("VMware", "virtual"),
    "80EE": ("VirtualBox", "virtual"),
    "1234": ("QEMU", "virtual"),
    "1B36": ("Red Hat", "virtual"),
    "1AF4": ("Red Hat", "virtual"),
    "1AB8": ("Parallels", "virtual"),
}

GENERIC_OEM_VALUES = {
    "", "unknown", "none", "n/a", "na", "not specified", "not available",
    "to be filled by o.e.m.", "to be filled by oem", "default string",
    "system manufacturer", "system product name", "system version",
    "system serial number", "o.e.m.", "oem", "filled by oem", "invalid",
    "not applicable", "x.x", "base board product", "base board version",
}

UNKNOWN_VENDOR_VALUES = {
    "", "unknown", "none", "n/a", "na", "not specified", "0000", "00000",
    "00000000", "not available", "default string", "oem", "no dimm", "empty",
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _as_list(value: Any) -> list:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def _to_int(value: Any, default: int = 0) -> int:
    if value is None or value == "":
        return default
    try:
        if isinstance(value, bool):
            return int(value)
        return int(float(str(value).strip()))
    except (TypeError, ValueError):
        return default


def _to_float(value: Any, default: float = 0.0) -> float:
    if value is None or value == "":
        return default
    try:
        return float(str(value).strip())
    except (TypeError, ValueError):
        return default


def _to_bool(value: Any) -> bool | None:
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    if text in ("true", "1", "yes", "có"):
        return True
    if text in ("false", "0", "no", "không"):
        return False
    return None


def _clean(value: Any) -> str | None:
    """Chuẩn hoá chuỗi; trả về None nếu rỗng hoặc là giá trị rác."""
    if value is None:
        return None
    text = re.sub(r"\s+", " ", str(value)).strip()
    if not text:
        return None
    if text.lower() in GENERIC_OEM_VALUES:
        return None
    return text


def _clean_vendor(value: Any) -> str | None:
    if value is None:
        return None
    text = re.sub(r"\s+", " ", str(value)).strip()
    if text.lower() in UNKNOWN_VENDOR_VALUES:
        return None
    return text


def _clean_oem(value: Any) -> str | None:
    """Loại bỏ các giá trị OEM chung chung nhưng giữ nguyên tên thật."""
    if value is None:
        return None
    text = re.sub(r"\s+", " ", str(value)).strip()
    if text.lower() in GENERIC_OEM_VALUES:
        return None
    return text


def _fmt_uptime(seconds: float) -> str:
    seconds = max(0, int(seconds))
    days, rem = divmod(seconds, 86400)
    hours, rem = divmod(rem, 3600)
    minutes = rem // 60
    if days > 0:
        return f"{days} ngày {hours} giờ {minutes} phút"
    if hours > 0:
        return f"{hours} giờ {minutes} phút"
    if minutes > 0:
        return f"{minutes} phút"
    return "dưới 1 phút"


def _format_duration_vn(start_date: datetime, end_date: datetime) -> str:
    """Khoảng thời gian dạng '6 năm 5 tháng' cho ngày phát hành BIOS."""
    if start_date > end_date:
        return "0 tháng"
    months = (end_date.year - start_date.year) * 12 + (end_date.month - start_date.month)
    if end_date.day < start_date.day:
        months -= 1
    months = max(0, months)
    years, rem_months = divmod(months, 12)
    parts = []
    if years:
        parts.append(f"{years} năm")
    if rem_months:
        parts.append(f"{rem_months} tháng")
    if not parts:
        days = max(0, (end_date - start_date).days)
        if days >= 1:
            return f"{days} ngày"
        return "trong tháng này"
    return " ".join(parts)


def _emit(callback: ProgressCallback | None, percent: int, message: str) -> None:
    if callback is None:
        return
    try:
        callback(percent, message)
    except Exception:
        pass


def _decode_output(data: bytes | None) -> str:
    if not data:
        return ""
    for encoding in ("utf-8-sig", "utf-8", "cp1258", "cp1252"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def _script_path() -> Path:
    here = Path(__file__).resolve().parent
    candidates = [
        Path(getattr(sys, "_MEIPASS", here)) / "collector.ps1",
        Path(getattr(sys, "_MEIPASS", here)) / "getinfo" / "collector.ps1",
        here / "collector.ps1",
    ]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    raise FileNotFoundError("Không tìm thấy collector.ps1")


# ---------------------------------------------------------------------------
# PowerShell runner
# ---------------------------------------------------------------------------
def _run_powershell_collector(timeout: int = 60) -> dict[str, Any]:
    script = _script_path()
    exe = shutil.which("powershell.exe") or shutil.which("powershell") or shutil.which("pwsh.exe") or shutil.which("pwsh")
    if not exe:
        raise RuntimeError("Không tìm thấy PowerShell trên hệ thống")
    cmd = [
        exe,
        "-NoLogo",
        "-NoProfile",
        "-NonInteractive",
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        str(script),
    ]
    completed = subprocess.run(
        cmd,
        capture_output=True,
        timeout=timeout,
        creationflags=CREATE_NO_WINDOW,
        check=False,
    )
    stdout = _decode_output(completed.stdout).strip()
    stderr = _decode_output(completed.stderr).strip()
    if not stdout:
        detail = stderr.splitlines()[0] if stderr else f"mã thoát {completed.returncode}"
        raise RuntimeError(f"PowerShell không trả về dữ liệu ({detail})")
    try:
        data = json.loads(stdout)
    except json.JSONDecodeError:
        start, end = stdout.find("{"), stdout.rfind("}")
        if start == -1 or end <= start:
            raise RuntimeError(f"Không đọc được kết quả PowerShell: {stdout[:160]}")
        try:
            data = json.loads(stdout[start : end + 1])
        except json.JSONDecodeError as exc:
            raise RuntimeError(f"JSON từ PowerShell không hợp lệ: {exc}") from exc
    if not isinstance(data, dict):
        raise RuntimeError("Kết quả PowerShell không đúng định dạng")
    return data


# ---------------------------------------------------------------------------
# Chuẩn hoá từng phần
# ---------------------------------------------------------------------------
def _normalize_cpu(raw: dict[str, Any], raw_cpu: dict[str, Any]) -> dict[str, Any]:
    name = _clean(raw_cpu.get("name")) or "Không xác định"
    mfg_raw = _clean(raw_cpu.get("manufacturer")) or ""
    mfg_map = {
        "authenticamd": "AMD", "amd": "AMD", "genuineintel": "Intel", "intel": "Intel",
        "hygongenuine": "Hygon", "centaurhauls": "Centaur", "arm": "ARM",
    }
    manufacturer = mfg_map.get(mfg_raw.lower(), mfg_raw or None)
    arch_code = _to_int(raw_cpu.get("architecture"), -1)
    arch_label = ARCHITECTURES.get(arch_code, "Không xác định")
    max_clock = _to_int(raw_cpu.get("max_clock_speed"))
    current_clock = _to_int(raw_cpu.get("current_clock_speed"))
    cores = _to_int(raw_cpu.get("number_of_cores"))
    threads = _to_int(raw_cpu.get("number_of_logical_processors"))
    l2 = _to_int(raw_cpu.get("l2_cache_size"))
    l3 = _to_int(raw_cpu.get("l3_cache_size"))
    description = _clean(raw_cpu.get("description"))
    socket = _clean(raw_cpu.get("socket_designation"))
    processors = _to_int((raw.get("computer") or {}).get("number_of_processors"), 1) or 1
    virtualization = _to_bool(raw_cpu.get("virtualization_firmware_enabled"))
    slat = _to_bool(raw_cpu.get("second_level_address_translation_extensions"))
    family_model = re.search(r"Family\s+(\d+)\s+Model\s+(\d+)", description or "", re.IGNORECASE)
    family_code = _to_int(family_model.group(1), -1) if family_model else -1
    model_code = _to_int(family_model.group(2), -1) if family_model else -1
    instruction_sets = infer_instruction_sets(manufacturer, description, name)
    boost_clock = infer_boost_clock_mhz(name, description)
    return {
        "name": name,
        "manufacturer": manufacturer,
        "manufacturer_raw": mfg_raw or None,
        "architecture": arch_label,
        "architecture_code": arch_code if arch_code >= 0 else None,
        "address_width": _to_int(raw_cpu.get("address_width")) or None,
        "description": description,
        "cores": cores,
        "threads": threads,
        "base_clock_mhz": max_clock or None,
        "max_clock_mhz": max_clock or None,
        "boost_clock_mhz": boost_clock,
        "boost_clock_estimated": boost_clock is not None,
        "current_clock_mhz": current_clock or None,
        "l2_cache_kb": l2 or None,
        "l3_cache_kb": l3 or None,
        "socket": socket,
        "processors": processors,
        "virtualization": virtualization,
        "slat": slat,
        "instruction_sets": instruction_sets,
        "processor_id": _clean(raw_cpu.get("processor_id")),
        "version": _clean(raw_cpu.get("version")),
        "family": raw_cpu.get("family"),
        "family_code": family_code if family_code >= 0 else None,
        "model_code": model_code if model_code >= 0 else None,
        "stepping": raw_cpu.get("stepping"),
        "revision": raw_cpu.get("revision"),
        "status": _clean(raw_cpu.get("status")),
    }


def _infer_ram_type(smbios_code: int, legacy_code: int, part_number: str | None, voltage_mv: float) -> str | None:
    for mapping, code in ((SMBIOS_MEMORY_TYPES, smbios_code), (MEMORY_TYPES_LEGACY, legacy_code)):
        label = mapping.get(code)
        if label and label.lower() not in ("unknown", "other", "ram") and ("DDR" in label or "LPDDR" in label or "SDRAM" in label):
            return label
    part = (part_number or "").upper()
    for token in ("LPDDR5X", "LPDDR5", "DDR5", "LPDDR4", "DDR4", "LPDDR3", "DDR3"):
        if token in part:
            return token
    if voltage_mv:
        if 1050 <= voltage_mv <= 1150:
            return "DDR5"
        if 1170 <= voltage_mv <= 1260:
            return "DDR4"
        if 1300 <= voltage_mv <= 1600:
            return "DDR3"
    return None


# Các mức bus DDR/DDR5 phổ biến (MHz) để lọc số suy luận từ Part Number,
# tránh nhầm mã số sản phẩm / năm / dung lượng với tốc độ bus.
_DDR_BUS_SPEEDS_MHZ = frozenset({
    1066, 1333, 1600, 1866, 2133, 2400, 2666, 2667, 2800, 2933, 3000,
    3200, 3333, 3466, 3600, 3733, 3866, 4000, 4133, 4266, 4400, 4600,
    4800, 5000, 5200, 5400, 5600, 6000, 6200, 6400, 6600, 6800, 7000,
    7200, 7600, 8000,
})


def _nearest_ddr_bus(value: int) -> int | None:
    """Làm tròn về mức bus DDR hợp lệ gần nhất (vd 2667 -> 2666)."""
    if value <= 0:
        return None
    if value in _DDR_BUS_SPEEDS_MHZ:
        return 2666 if value == 2667 else value
    nearest = min(_DDR_BUS_SPEEDS_MHZ, key=lambda s: abs(s - value))
    if abs(nearest - value) <= 20:
        return 2666 if nearest == 2667 else nearest
    return None


def infer_part_number_speed_mhz(part_number: str | None) -> int | None:
    """Suy luận bus thiết kế của thanh RAM từ Part Number (vd 'DDR4 3000' -> 3000).

    Chỉ nhận các mức bus DDR phổ biến để tránh đọc nhầm mã số trong Part Number.
    Trả về None nếu Part Number không ghi rõ tốc độ (vd 'M378A1K43CB2-CTD').
    """
    text = (part_number or "").upper().strip()
    if not text:
        return None
    # 1) Dạng "DDR4 3000" / "DDR4-3200" / "DDR5 5600"
    match = re.search(r"DDR\s*\d?\s*[-_\s]*(\d{4})", text)
    if match:
        found = _nearest_ddr_bus(int(match.group(1)))
        if found:
            return found
    # 2) Dạng "PC4-24000" / "PC3-12800" / "PC5-44800" (băng thông MB/s = bus * 8)
    match = re.search(r"PC[345]\s*[-_]?\s*(\d{5})", text)
    if match:
        found = _nearest_ddr_bus(round(int(match.group(1)) / 8))
        if found:
            return found
    # 3) Token 4 chữ số đứng riêng trùng mức bus phổ biến (vd "F4-3000C15", "CMK16GX4M2D3600C18")
    for token in re.findall(r"(?<!\d)(\d{4})(?!\d)", text):
        found = _nearest_ddr_bus(int(token))
        if found:
            return found
    return None


def _detect_memory_channel(modules: list[dict[str, Any]]) -> tuple[str | None, str | None]:
    """Suy luận cấu hình kênh bộ nhớ (Single/Dual/Triple/Quad-Channel) từ tên khe."""
    if not modules:
        return None, None
    channels: dict[str, list[str]] = {}
    for mod in modules:
        slot = str(mod.get("slot") or "").strip().upper()
        match = re.search(r"(?:DIMM|CHANNEL|CH)?[\s_\-]*([A-D])\s*[_\-\s]?\d", slot)
        if not match:
            match = re.search(r"([A-D])$", slot)
        letter = match.group(1) if match else "?"
        channels.setdefault(letter, []).append(str(mod.get("slot") or "?"))
    known = [letter for letter in channels if letter != "?"]
    if len(known) >= 2:
        count = len(known)
        label = {2: "Dual-Channel", 3: "Triple-Channel", 4: "Quad-Channel"}.get(count, f"{count}-Channel")
        detail = "Các kênh: " + ", ".join(
            f"{letter} ({', '.join(channels[letter])})" for letter in sorted(known)
        )
        return label, detail
    if len(known) == 1 and len(modules) >= 2:
        return "Single-Channel", f"Các thanh cùng nằm trên kênh {known[0]}: {', '.join(channels[known[0]])}"
    # Không đọc được tên khe theo kênh: suy luận theo số thanh đang cắm.
    count = len(modules)
    if count >= 4:
        return "Dual-Channel (2 thanh/kênh)", f"{count} thanh RAM đang cắm"
    if count >= 2:
        return "Dual-Channel (suy luận)", f"{count} thanh RAM đang cắm — tên khe không thể hiện rõ kênh"
    return "Single-Channel", "Chỉ có 1 thanh RAM đang cắm"


def _detect_xmp_status(modules: list[dict[str, Any]], ram_type: str | None) -> dict[str, Any]:
    """Xác định trạng thái XMP/EXPO dựa trên tốc độ danh định (Speed) và tốc độ chạy thực tế."""
    result: dict[str, Any] = {
        "available": None,
        "enabled": None,
        "rated_mhz": None,
        "configured_mhz": None,
        "text": "Không có dữ liệu thanh RAM để xác định XMP/EXPO.",
    }
    if not modules:
        return result
    # Ưu tiên bus thiết kế suy từ Part Number (vd "DDR4 3000"), lùi về WMI Speed.
    rated = [m.get("design_speed_mhz") or m.get("speed_mhz") for m in modules
             if (m.get("design_speed_mhz") or m.get("speed_mhz"))]
    configured = [m.get("configured_speed_mhz") for m in modules if m.get("configured_speed_mhz")]
    if not rated or not configured:
        return result
    max_rated = max(rated)
    max_conf = max(configured)
    result["rated_mhz"] = max_rated
    result["configured_mhz"] = max_conf
    if max_rated > max_conf:
        result["available"] = True
        result["enabled"] = False
        result["text"] = (
            f"Có hồ sơ XMP/EXPO (danh định {max_rated} MHz) nhưng đang chạy {max_conf} MHz "
            "— chưa bật trong BIOS."
        )
        return result
    # Tốc độ danh định bằng tốc độ đang chạy: xem có vượt mức JEDEC cơ bản không.
    jedec_base = 3200 if (ram_type or "").startswith("DDR4") else (4800 if (ram_type or "").startswith("DDR5") else 0)
    if jedec_base and max_conf > jedec_base:
        result["available"] = True
        result["enabled"] = True
        result["text"] = (
            f"Đang chạy {max_conf} MHz (cao hơn mức JEDEC cơ bản {jedec_base} MHz) "
            "— nhiều khả năng XMP/EXPO đã được bật."
        )
    elif max_conf >= 3000 and (ram_type or "").startswith("DDR4"):
        result["available"] = True
        result["enabled"] = True
        result["text"] = f"Đang chạy {max_conf} MHz — nhiều khả năng đã bật XMP/EXPO (hoặc profile JEDEC cao)."
    else:
        result["available"] = False
        result["enabled"] = False
        result["text"] = f"Chạy ở tốc độ JEDEC mặc định ({max_conf} MHz); không phát hiện hồ sơ XMP/EXPO."
    return result


def _normalize_memory(raw: dict[str, Any]) -> dict[str, Any]:
    modules: list[dict[str, Any]] = []
    for item in _as_list(raw.get("memory_modules")):
        if not isinstance(item, dict):
            continue
        capacity = _to_int(item.get("capacity"))
        if capacity <= 0:
            continue
        speed = _to_int(item.get("speed"))
        configured = _to_int(item.get("configured_clock_speed")) or speed
        smbios_type = _to_int(item.get("smbios_memory_type"))
        legacy_type = _to_int(item.get("memory_type"))
        voltage_mv = _to_float(item.get("configured_voltage"))
        if not voltage_mv:
            voltage_mv = _to_float(item.get("min_voltage"))
        part_number = _clean_vendor(item.get("part_number"))
        if part_number:
            part_number = part_number.upper()
        mem_type = _infer_ram_type(smbios_type, legacy_type, part_number, voltage_mv)
        # Bus thiết kế của riêng cây RAM: ưu tiên số ghi trong Part Number
        # (vd "DDR4 3000" -> 3000), nếu không có thì lùi về WMI Speed.
        part_speed = infer_part_number_speed_mhz(part_number)
        design_speed = part_speed or speed or None
        speed_note = None
        if part_speed and speed and part_speed != speed:
            speed_note = (
                f"Part Number gợi ý bus {part_speed} MHz, nhưng WMI/BIOS báo {speed} MHz "
                "— chưa bật XMP/EXPO hoặc bị giới hạn bởi bo mạch / thanh RAM còn lại"
            )
        form_code = _to_int(item.get("form_factor"))
        form_factor = FORM_FACTORS.get(form_code)
        if form_factor == "DIMM":
            form_factor_label = "DIMM (desktop)"
        elif form_factor == "SODIMM":
            form_factor_label = "SODIMM (laptop)"
        else:
            form_factor_label = form_factor
        modules.append({
            "slot": _clean(item.get("device_locator")) or f"Slot {len(modules) + 1}",
            "bank": _clean(item.get("bank_label")),
            "capacity_bytes": capacity,
            "capacity_gb": round(capacity / (1024 ** 3), 2),
            "manufacturer": _clean_vendor(item.get("manufacturer")),
            "part_number": part_number,
            "serial_number": _clean(item.get("serial_number")),
            "speed_mhz": speed or None,
            "configured_speed_mhz": configured or None,
            "design_speed_mhz": design_speed,
            "design_speed_source": "part_number" if part_speed else "wmi",
            "design_speed_note": speed_note,
            "memory_type": mem_type,
            "memory_type_code": smbios_type or legacy_type or None,
            "form_factor": form_factor,
            "form_factor_label": form_factor_label,
            "data_width": _to_int(item.get("data_width")) or None,
            "total_width": _to_int(item.get("total_width")) or None,
            "voltage_v": round(voltage_mv / 1000.0, 3) if voltage_mv else None,
        })

    def _slot_sort_key(mod: dict[str, Any]) -> tuple:
        slot = str(mod.get("slot") or "")
        parts = re.split(r"(\d+)", slot)
        return tuple(int(p) if p.isdigit() else p.lower() for p in parts)

    modules.sort(key=_slot_sort_key)

    arrays = [a for a in _as_list(raw.get("memory_arrays")) if isinstance(a, dict)]
    slots_total = sum(max(0, _to_int(a.get("memory_devices"))) for a in arrays) or None
    if slots_total is not None and slots_total < len(modules):
        slots_total = len(modules)
    if not modules:
        # Không có dữ liệu thanh RAM: không suy diễn thành "tất cả khe đều trống".
        slots_total = None
    max_capacity_kb = 0
    for arr in arrays:
        cap_ex = _to_int(arr.get("max_capacity_ex"))
        cap = _to_int(arr.get("max_capacity"))
        max_capacity_kb += cap_ex if cap_ex > 0 else cap
    max_capacity_bytes = max_capacity_kb * 1024 if max_capacity_kb > 0 else None

    ecc_raw = None
    for arr in arrays:
        code = _to_int(arr.get("memory_error_correction"))
        if code in ECC_MODES:
            ecc_raw = ECC_MODES[code]
            break

    installed = sum(m["capacity_bytes"] for m in modules)
    if installed <= 0:
        installed = _to_int((raw.get("computer") or {}).get("total_physical_memory"))
    if installed <= 0 and psutil is not None:
        installed = int(psutil.virtual_memory().total)

    types = [m["memory_type"] for m in modules if m.get("memory_type")]
    # Ưu tiên loại RAM của thanh có dung lượng lớn nhất.
    primary = max(modules, key=lambda m: m["capacity_bytes"]) if modules else None
    ram_type = None
    if primary and primary.get("memory_type"):
        ram_type = primary["memory_type"]
    elif types:
        ram_type = types[0]
    configured_speeds = [m["configured_speed_mhz"] for m in modules if m.get("configured_speed_mhz")]
    rated_speeds = [m["speed_mhz"] for m in modules if m.get("speed_mhz")]
    channel_label, channel_detail = _detect_memory_channel(modules)
    xmp_status = _detect_xmp_status(modules, ram_type)

    # Mức sử dụng RAM thực tế của hệ điều hành.
    usage: dict[str, Any] = {}
    if psutil is not None:
        try:
            vm = psutil.virtual_memory()
            total = int(vm.total)
            available = int(vm.available)
            used = max(0, total - available)
            usage = {
                "total_bytes": total,
                "available_bytes": available,
                "used_bytes": used,
                "percent": round(used / total * 100.0, 1) if total else 0.0,
            }
        except Exception:
            usage = {}
    if not usage:
        os_raw = raw.get("os") or {}
        total = _to_int(os_raw.get("total_visible_memory_kb")) * 1024
        free = _to_int(os_raw.get("free_physical_memory_kb")) * 1024
        if total > 0:
            used = max(0, total - free)
            usage = {
                "total_bytes": total,
                "available_bytes": free,
                "used_bytes": used,
                "percent": round(used / total * 100.0, 1),
            }

    return {
        "total_bytes": installed,
        "slots_total": slots_total,
        "slots_used": len(modules),
        "slots_free": max(0, (slots_total or len(modules)) - len(modules)),
        "max_capacity_bytes": max_capacity_bytes,
        "ecc": ecc_raw,
        "ram_type": ram_type,
        "configured_speed_mhz": max(configured_speeds) if configured_speeds else None,
        "rated_speed_mhz": max(rated_speeds) if rated_speeds else None,
        "channel": channel_label,
        "channel_detail": channel_detail,
        "xmp": xmp_status,
        "cas_latency": None,
        "cas_latency_note": "WMI/SMBIOS không cung cấp CAS Latency; cần đọc trực tiếp SPD để có giá trị chính xác.",
        "modules": modules,
        "usage": usage,
    }


def _nvidia_smi_info() -> list[dict[str, Any]]:
    """Truy vấn nvidia-smi (nếu có) để bổ sung VRAM và driver hãng."""
    candidates = []
    found = shutil.which("nvidia-smi")
    if found:
        candidates.append(found)
    if IS_WINDOWS:
        candidates.extend([
            r"C:\Windows\System32\nvidia-smi.exe",
            r"C:\Program Files\NVIDIA Corporation\NVSMI\nvidia-smi.exe",
        ])
    exe = next((c for c in candidates if c and Path(c).exists()), None)
    if not exe:
        return []
    try:
        completed = subprocess.run(
            [exe, "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader,nounits"],
            capture_output=True,
            timeout=4,
            creationflags=CREATE_NO_WINDOW,
            check=False,
        )
        if completed.returncode != 0:
            return []
        output = _decode_output(completed.stdout)
        entries: list[dict[str, Any]] = []
        for line in output.splitlines():
            parts = [p.strip() for p in line.split(",")]
            if len(parts) < 3:
                continue
            try:
                memory_mib = int(float(parts[1]))
            except ValueError:
                memory_mib = 0
            entries.append({
                "name": parts[0],
                "memory_bytes": memory_mib * 1024 * 1024 if memory_mib > 0 else 0,
                "driver_version": parts[2] or None,
            })
        return entries
    except Exception:
        return []


def _gpu_type_label(name: str, vendor: str | None, ven_id: str | None) -> tuple[str, str]:
    lname = name.lower()
    ven = (ven_id or "").upper()
    vendor_key = (vendor or "").lower()
    if "basic display" in lname or "basic render" in lname:
        return "basic", "Card cơ bản (chưa có driver)"
    if ven in ("15AD", "80EE", "1234", "1B36", "1AF4", "1AB8") or vendor_key == "virtual":
        return "virtual", "Card ảo (máy ảo)"
    if ven == "10DE" or vendor_key == "nvidia" or any(k in lname for k in ("geforce", "quadro", "rtx ", "gtx ", "nvidia")):
        return "discrete", "Card rời"
    if "arc" in lname and (vendor_key == "intel" or ven == "8086" or "intel" in lname):
        return "discrete", "Card rời"
    if vendor_key == "amd" or "radeon" in lname or "amd" in lname or ven in ("1002", "1022"):
        discrete_markers = ("rx ", "radeon pro", "radeon vii", "firepro", "r9 ", "r7 ", "r5 ", "hd 7", "hd 8", "hd 6", "hd 5", "wx ")
        if any(k in lname for k in discrete_markers):
            return "discrete", "Card rời"
        if re.search(r"radeon(\(tm\))?\s+(graphics|\d{3}m\b|vega\s+\d+)", lname) or ("graphics" in lname and "firepro" not in lname):
            return "integrated", "Card onboard (iGPU)"
        return "unknown", "Card đồ họa AMD"
    if vendor_key == "intel" or ven == "8086" or "intel" in lname:
        return "integrated", "Card onboard (iGPU)"
    return "unknown", "Card đồ họa"


def _normalize_gpus(raw: dict[str, Any]) -> list[dict[str, Any]]:
    registry = [r for r in _as_list(raw.get("gpu_registry")) if isinstance(r, dict)]
    gpus: list[dict[str, Any]] = []
    for item in _as_list(raw.get("video_controllers")):
        if not isinstance(item, dict):
            continue
        name = _clean(item.get("name"))
        if not name:
            continue
        pnp = _clean(item.get("pnp_device_id")) or ""
        match_ven = re.search(r"VEN_([0-9A-Fa-f]{4})", pnp)
        ven_id = match_ven.group(1).upper() if match_ven else None
        compat = _clean(item.get("adapter_compatibility")) or ""
        vendor = None
        if ven_id and ven_id in PCI_VENDORS:
            vendor = PCI_VENDORS[ven_id][0]
        if not vendor:
            low = (compat + " " + name).lower()
            if "nvidia" in low:
                vendor = "NVIDIA"
            elif "advanced micro devices" in low or "amd" in low or "radeon" in low or "ati" in low:
                vendor = "AMD"
            elif "intel" in low:
                vendor = "Intel"
            elif "microsoft" in low:
                vendor = "Microsoft"
            elif compat:
                vendor = compat
        gpu_type, type_label = _gpu_type_label(name, vendor, ven_id)

        adapter_ram = _to_int(item.get("adapter_ram"))
        reg_match = None
        pnp_low = pnp.lower()
        for reg in registry:
            match_id = (_clean(reg.get("matching_device_id")) or "").lower()
            desc = (_clean(reg.get("driver_desc")) or "").lower()
            if (match_id and match_id in pnp_low) or desc == name.lower():
                reg_match = reg
                break
        reg_mem = 0
        if reg_match:
            reg_mem = _to_int(reg_match.get("memory_size_qw")) or _to_int(reg_match.get("memory_size_legacy"))
        if reg_mem > 0:
            vram_bytes = max(reg_mem, adapter_ram)
            vram_source = "registry"
        elif adapter_ram > 0:
            vram_bytes = adapter_ram
            # AdapterRAM là uint32: các card >= 4 GB đều bị WMI cắt về ~4 GB.
            vram_source = "wmi_capped" if adapter_ram >= 4_290_000_000 else "wmi"
        else:
            vram_bytes = 0
            vram_source = "unknown"

        width = _to_int(item.get("current_horizontal_resolution"))
        height = _to_int(item.get("current_vertical_resolution"))
        refresh = _to_int(item.get("current_refresh_rate"))
        resolution = None
        if width > 0 and height > 0:
            resolution = f"{width} × {height}"
            if refresh > 0:
                resolution += f" @ {refresh} Hz"

        gpus.append({
            "name": name,
            "vendor": vendor,
            "vendor_raw": compat or None,
            "type": gpu_type,
            "type_label": type_label,
            "vram_bytes": vram_bytes,
            "vram_gb": round(vram_bytes / (1024 ** 3), 2) if vram_bytes else None,
            "vram_source": vram_source,
            "driver_version": _clean(item.get("driver_version")),
            "driver_date": _clean(item.get("driver_date")),
            "vendor_driver_version": None,
            "status": _clean(item.get("status")),
            "resolution": resolution,
            "resolution_width": width if width > 0 else None,
            "resolution_height": height if height > 0 else None,
            "refresh_rate_hz": refresh if refresh > 0 else None,
            "video_processor": _clean(item.get("video_processor")),
            "pnp_device_id": pnp or None,
            "inf_filename": _clean(item.get("inf_filename")),
        })

    # Bổ sung thông tin chính xác hơn từ nvidia-smi nếu có card NVIDIA.
    nvidia_gpus = [g for g in gpus if g["vendor"] == "NVIDIA" and g["type"] == "discrete"]
    if nvidia_gpus:
        smi = _nvidia_smi_info()
        for index, gpu in enumerate(nvidia_gpus):
            info = None
            if index < len(smi):
                info = smi[index]
            if info is None:
                info = next((s for s in smi if s["name"].lower() == gpu["name"].lower()), None)
            if not info:
                continue
            if info.get("memory_bytes", 0) > 0:
                gpu["vram_bytes"] = max(int(info["memory_bytes"]), int(gpu.get("vram_bytes") or 0))
                gpu["vram_gb"] = round(gpu["vram_bytes"] / (1024 ** 3), 2)
                gpu["vram_source"] = "nvidia-smi"
            if info.get("driver_version"):
                gpu["vendor_driver_version"] = info["driver_version"]

    # Ưu tiên card rời lên trước, sau đó tới card onboard.
    order = {"discrete": 0, "integrated": 1, "unknown": 2, "basic": 3, "virtual": 4}
    gpus.sort(key=lambda g: (order.get(g["type"], 9), -(g.get("vram_bytes") or 0)))
    return gpus


def _infer_disk_media(model: str, raw_media: str | None, raw_interface: str | None, pnp: str) -> str:
    text = " ".join([model or "", raw_media or "", raw_interface or "", pnp or ""]).lower()
    if "ssd" in text or "solid state" in text or "nvme" in text:
        return "SSD"
    if "fixed hard disk" in text or "hard disk" in text or (raw_interface or "").lower() in ("ide", "scsi", "sata"):
        return "HDD"
    return "Khác"


def _normalize_storage(raw: dict[str, Any]) -> dict[str, Any]:
    physical_by_index: dict[str, dict[str, Any]] = {}
    for pd in _as_list(raw.get("physical_disks")):
        if isinstance(pd, dict) and pd.get("device_id") is not None:
            physical_by_index[str(pd.get("device_id"))] = pd

    disks: list[dict[str, Any]] = []
    for item in _as_list(raw.get("disk_drives")):
        if not isinstance(item, dict):
            continue
        index = _to_int(item.get("index"))
        pd = physical_by_index.get(str(index), {})
        model = _clean(item.get("model")) or _clean(pd.get("friendly_name")) or "Ổ cứng không tên"
        size = _to_int(item.get("size")) or _to_int(pd.get("size"))
        pnp = _clean(item.get("pnp_device_id")) or ""
        wmi_interface = _clean(item.get("interface_type"))
        pd_media = _clean(pd.get("media_type"))
        pd_bus = _clean(pd.get("bus_type"))
        if pd_media in ("HDD", "SSD"):
            media_type = pd_media
        else:
            media_type = _infer_disk_media(model, _clean(item.get("media_type")), wmi_interface, pnp)
        if pd_bus and pd_bus not in ("Unknown", "Unspecified"):
            bus_type = pd_bus
            interface_label = BUS_LABELS.get(pd_bus, pd_bus)
        else:
            pnp_upper = pnp.upper()
            if "NVME" in pnp_upper:
                bus_type, interface_label = "NVMe", "NVMe (PCIe)"
            elif "USBSTOR" in pnp_upper or "USB" in (wmi_interface or "").upper():
                bus_type, interface_label = "USB", "USB"
            else:
                bus_type = wmi_interface
                interface_label = BUS_LABELS.get(wmi_interface or "", wmi_interface or "Không xác định")

        health_raw = _clean(pd.get("health_status")) or _clean(item.get("status"))
        health_map = {"healthy": "Tốt", "warning": "Cảnh báo", "unhealthy": "Có lỗi", "unknown": "Không rõ", "ok": "Tốt"}
        health_label = health_map.get((health_raw or "").lower(), health_raw or "Không xác định")
        spindle = _to_int(pd.get("spindle_speed"))
        if spindle <= 0:
            spindle = None

        # --- S.M.A.R.T / độ tin cậy (Get-StorageReliabilityCounter) ---
        poh_raw = _to_float(pd.get("power_on_hours"), -1)
        power_on_hours = int(poh_raw) if poh_raw >= 0 else None
        temp_raw = _to_float(pd.get("temperature_c"), -1)
        temperature_c = round(temp_raw, 1) if temp_raw > 0 else None
        wear_raw = _to_float(pd.get("wear_percent"), -1)
        wear_percent = max(0.0, min(100.0, wear_raw)) if wear_raw >= 0 else None
        # Chỉ số Wear của Windows có ý nghĩa với SSD; HDD luôn trả 0 -> không dùng làm % Health.
        if media_type != "SSD":
            wear_percent = None
        health_percent = round(max(0.0, 100.0 - wear_percent), 1) if wear_percent is not None else None
        tbw_estimated_tb = None
        if wear_percent is not None and size > 0 and media_type == "SSD":
            # Ước tính: TBW danh định ~ 600 x dung lượng (TB) cho SSD tiêu dùng, nhân tỷ lệ đã ghi.
            tbw_estimated_tb = round((size / (1024 ** 4)) * 600.0 * (wear_percent / 100.0), 1)
        smart = {
            "available": any(
                value is not None
                for value in (
                    power_on_hours, temperature_c, wear_percent,
                    _to_int(pd.get("start_stop_cycles"), -1) if pd.get("start_stop_cycles") is not None else None,
                )
            ),
            "power_on_hours": power_on_hours,
            "temperature_c": temperature_c,
            "wear_percent": wear_percent,
            "health_percent": health_percent,
            "tbw_estimated_tb": tbw_estimated_tb,
            "start_stop_cycles": _to_int(pd.get("start_stop_cycles"), -1) if pd.get("start_stop_cycles") is not None else None,
            "load_unload_cycles": _to_int(pd.get("load_unload_cycles"), -1) if pd.get("load_unload_cycles") is not None else None,
            "read_errors_total": _to_int(pd.get("read_errors_total"), -1) if pd.get("read_errors_total") is not None else None,
            "read_errors_uncorrected": _to_int(pd.get("read_errors_uncorrected"), -1) if pd.get("read_errors_uncorrected") is not None else None,
            "write_errors_total": _to_int(pd.get("write_errors_total"), -1) if pd.get("write_errors_total") is not None else None,
            "write_errors_uncorrected": _to_int(pd.get("write_errors_uncorrected"), -1) if pd.get("write_errors_uncorrected") is not None else None,
            "source": "Get-StorageReliabilityCounter",
        }
        for key in ("start_stop_cycles", "load_unload_cycles", "read_errors_total",
                    "read_errors_uncorrected", "write_errors_total", "write_errors_uncorrected"):
            if smart[key] is not None and smart[key] < 0:
                smart[key] = None

        volumes: list[dict[str, Any]] = []
        for vol in _as_list(item.get("volumes")):
            if not isinstance(vol, dict):
                continue
            if _to_int(vol.get("drive_type"), 3) != 3:
                continue
            letter = (_clean(vol.get("device_id")) or "").upper().rstrip("\\")
            if letter and not letter.endswith(":"):
                letter += ":"
            if not letter:
                continue
            vol_size = _to_int(vol.get("size"))
            vol_free = _to_int(vol.get("free_space"))
            if vol_size <= 0:
                continue
            used = max(0, vol_size - vol_free)
            volumes.append({
                "letter": letter,
                "label": _clean(vol.get("volume_name")),
                "filesystem": _clean(vol.get("file_system")),
                "size_bytes": vol_size,
                "free_bytes": max(0, vol_free),
                "used_bytes": used,
                "used_percent": round(used / vol_size * 100.0, 1) if vol_size else 0.0,
            })
        volumes.sort(key=lambda v: v["letter"])

        disks.append({
            "index": index,
            "model": model,
            "size_bytes": size,
            "media_type": media_type,
            "bus_type": bus_type,
            "interface_label": interface_label,
            "wmi_interface": wmi_interface,
            "health": health_raw,
            "health_label": health_label,
            "serial_number": _clean(item.get("serial_number")) or _clean(pd.get("serial_number")),
            "firmware": _clean(pd.get("firmware_version")) or _clean(item.get("firmware_revision")),
            "spindle_speed_rpm": spindle,
            "smart": smart,
            "tbw_estimated_tb": tbw_estimated_tb,
            "pnp_device_id": pnp or None,
            "status_raw": _clean(item.get("status")),
            "partitions_reported": _to_int(item.get("partitions")) or None,
            "volumes": volumes,
        })

    # Nếu không map được phân vùng nào qua association, vẫn lấy các ổ có ký tự ổ đĩa.
    any_volume = any(d["volumes"] for d in disks)
    orphan_volumes: list[dict[str, Any]] = []
    if not any_volume:
        for vol in _as_list(raw.get("logical_disks")):
            if not isinstance(vol, dict) or _to_int(vol.get("drive_type"), 3) != 3:
                continue
            letter = (_clean(vol.get("device_id")) or "").upper()
            vol_size = _to_int(vol.get("size"))
            if not letter or vol_size <= 0:
                continue
            vol_free = _to_int(vol.get("free_space"))
            used = max(0, vol_size - vol_free)
            orphan_volumes.append({
                "letter": letter,
                "label": _clean(vol.get("volume_name")),
                "filesystem": _clean(vol.get("file_system")),
                "size_bytes": vol_size,
                "free_bytes": max(0, vol_free),
                "used_bytes": used,
                "used_percent": round(used / vol_size * 100.0, 1),
            })
        orphan_volumes.sort(key=lambda v: v["letter"])

    def disk_sort_key(disk: dict[str, Any]) -> tuple:
        letters = {v["letter"] for v in disk["volumes"]}
        return (0 if "C:" in letters else 1, disk["index"])

    disks.sort(key=disk_sort_key)

    all_volumes = [v for d in disks for v in d["volumes"]] or orphan_volumes
    # Gộp theo ký tự ổ đĩa để tránh trùng nếu association trả về lặp.
    unique_volumes: dict[str, dict[str, Any]] = {}
    for vol in all_volumes:
        unique_volumes.setdefault(vol["letter"], vol)
    vol_list = sorted(unique_volumes.values(), key=lambda v: v["letter"])
    volumes_size = sum(v["size_bytes"] for v in vol_list)
    volumes_free = sum(v["free_bytes"] for v in vol_list)
    volumes_used = sum(v["used_bytes"] for v in vol_list)
    total_disk_bytes = sum(d["size_bytes"] for d in disks) or volumes_size
    return {
        "disks": disks,
        "orphan_volumes": orphan_volumes if not disks else [],
        "total_disk_bytes": total_disk_bytes,
        "volumes_total_bytes": volumes_size,
        "volumes_used_bytes": volumes_used,
        "volumes_free_bytes": volumes_free,
        "disk_count": len(disks),
        "ssd_count": sum(1 for d in disks if d["media_type"] == "SSD"),
        "hdd_count": sum(1 for d in disks if d["media_type"] == "HDD"),
        "nvme_count": sum(1 for d in disks if d["bus_type"] == "NVMe"),
    }


def _normalize_os(raw: dict[str, Any], now_local: datetime) -> dict[str, Any]:
    os_raw = raw.get("os") or {}
    win_raw = raw.get("windows") or {}
    caption_raw = _clean(os_raw.get("caption"))
    name = _clean(win_raw.get("product_name")) or caption_raw or "Windows"
    if name.lower().startswith("microsoft "):
        name = name[len("Microsoft "):].strip()
    build_number = _clean(win_raw.get("current_build_number")) or _clean(os_raw.get("build_number")) or ""
    system_drive = _clean(os_raw.get("system_drive")) or "C:"
    ubr = _to_int(win_raw.get("ubr"), -1)
    try:
        build_int = int(re.sub(r"\D", "", build_number) or "0")
    except ValueError:
        build_int = 0
    # Registry vẫn có thể ghi "Windows 10" trên Windows 11; nhận diện theo build.
    if build_int >= 22000 and name.lower().startswith("windows 10") and "server" not in name.lower():
        name = name.replace("Windows 10", "Windows 11", 1)
    if not build_number:
        ver = _clean(os_raw.get("version")) or ""
        m = re.search(r"\.(\d+)$", ver)
        build_number = m.group(1) if m else ""
        build_int = _to_int(build_number)

    display_version = _clean(win_raw.get("display_version")) or _clean(win_raw.get("release_id")) or _clean(os_raw.get("csd_version"))
    build_full = f"{build_number}.{ubr}" if ubr >= 0 and build_number else build_number or None
    install_date = _clean(os_raw.get("install_date"))
    last_boot = _clean(os_raw.get("last_boot_up_time"))
    uptime_seconds: int | None = None
    boot_dt: datetime | None = None
    if last_boot:
        try:
            boot_dt = datetime.fromisoformat(last_boot)
        except ValueError:
            boot_dt = None
    if boot_dt is None and psutil is not None:
        try:
            boot_dt = datetime.fromtimestamp(psutil.boot_time())
            last_boot = boot_dt.isoformat(timespec="seconds")
        except Exception:
            boot_dt = None
    if boot_dt is not None:
        uptime_seconds = max(0, int((now_local - boot_dt).total_seconds()))
    arch = _clean(os_raw.get("os_architecture")) or ("64-bit" if sys.maxsize > 2**32 else "32-bit")

    return {
        "name": name,
        "caption_raw": caption_raw,
        "version": _clean(os_raw.get("version")),
        "display_version": display_version,
        "build_number": build_number or None,
        "ubr": ubr if ubr >= 0 else None,
        "build_full": build_full,
        "architecture": arch,
        "install_date": install_date,
        "last_boot": last_boot,
        "uptime_seconds": uptime_seconds,
        "uptime_text": _fmt_uptime(uptime_seconds) if uptime_seconds is not None else None,
        "edition_id": _clean(win_raw.get("edition_id")),
        "installation_type": _clean(win_raw.get("installation_type")),
        "registered_owner": _clean(win_raw.get("registered_owner")),
        "system_drive": system_drive,
        "windows_directory": _clean(os_raw.get("windows_directory")),
    }


def _normalize_mainboard(raw: dict[str, Any], now_local: datetime) -> dict[str, Any]:
    bb = raw.get("baseboard") or {}
    bios = raw.get("bios") or {}
    comp = raw.get("computer") or {}
    prod = raw.get("product") or {}
    bios_date = _clean(bios.get("release_date"))
    bios_age_text = None
    bios_age_years = None
    if bios_date:
        try:
            bd = datetime.strptime(bios_date, "%Y-%m-%d").replace(hour=12)
            # So sánh theo ngày để tránh lệch do giờ.
            bios_age_text = _format_duration_vn(bd, now_local)
            bios_age_years = round(max(0.0, (now_local - bd).days / 365.25), 2)
        except ValueError:
            pass
    board = {
        "manufacturer": _clean_oem(bb.get("manufacturer")),
        "product": _clean_oem(bb.get("product")),
        "version": _clean_oem(bb.get("version")),
        "bios_vendor": _clean_oem(bios.get("manufacturer")),
        "bios_version": _clean(bios.get("smbios_version")) or _clean(bios.get("name")),
        "bios_date": bios_date,
        "bios_age_text": bios_age_text,
        "bios_age_years": bios_age_years,
        "bios_name": _clean(bios.get("name")),
        "bios_version_raw": _clean(bios.get("version")),
        "smbios_version": (
            f"{bios.get('smbios_major')}.{bios.get('smbios_minor')}"
            if bios.get("smbios_major") is not None and bios.get("smbios_minor") is not None
            else None
        ),
        "system_manufacturer": _clean_oem(prod.get("vendor")) or _clean_oem(comp.get("manufacturer")),
        "system_model": _clean_oem(prod.get("name")) or _clean_oem(comp.get("model")),
        "pc_system_type": PC_SYSTEM_TYPES.get(_to_int(comp.get("pc_system_type"), 0)),
        "pc_system_type_code": comp.get("pc_system_type"),
        "domain": _clean(comp.get("domain")),
    }
    upgrade = recommend_upgrade(board.get("product"), board.get("manufacturer"))
    board["chipset"] = upgrade.get("chipset")
    board["upgrade"] = upgrade
    return board


# ---------------------------------------------------------------------------
# Fallback cơ bản (khi PowerShell không khả dụng)
# ---------------------------------------------------------------------------
def _reg_read(root_name: str, subkey: str, value_name: str) -> Any:
    if not IS_WINDOWS:
        return None
    try:
        import winreg  # type: ignore

        root = getattr(winreg, root_name)
        with winreg.OpenKey(root, subkey) as key:
            value, _ = winreg.QueryValueEx(key, value_name)
            return value
    except Exception:
        return None


def _fallback_cpu() -> dict[str, Any]:
    name = _reg_read("HKEY_LOCAL_MACHINE", r"HARDWARE\DESCRIPTION\System\CentralProcessor\0", "ProcessorNameString")
    ident = _reg_read("HKEY_LOCAL_MACHINE", r"HARDWARE\DESCRIPTION\System\CentralProcessor\0", "Identifier")
    vendor_ident = _reg_read("HKEY_LOCAL_MACHINE", r"HARDWARE\DESCRIPTION\System\CentralProcessor\0", "VendorIdentifier")
    mhz = _reg_read("HKEY_LOCAL_MACHINE", r"HARDWARE\DESCRIPTION\System\CentralProcessor\0", "~MHz")
    cores = threads = None
    if psutil is not None:
        try:
            cores = psutil.cpu_count(logical=False)
            threads = psutil.cpu_count(logical=True)
        except Exception:
            pass
    machine = platform.machine().lower()
    arch = "ARM64" if "arm64" in machine else ("x64 (64-bit)" if "64" in machine or sys.maxsize > 2**32 else "x86 (32-bit)")
    cpu_name = _clean(name) or platform.processor() or "Không xác định"
    vendor = "AMD" if vendor_ident and "amd" in str(vendor_ident).lower() else ("Intel" if vendor_ident and "intel" in str(vendor_ident).lower() else None)
    boost = infer_boost_clock_mhz(cpu_name, _clean(ident))
    return {
        "name": cpu_name,
        "manufacturer": vendor,
        "manufacturer_raw": vendor_ident,
        "architecture": arch,
        "architecture_code": None,
        "address_width": 64 if sys.maxsize > 2**32 else 32,
        "description": _clean(ident),
        "cores": cores,
        "threads": threads,
        "base_clock_mhz": _to_int(mhz) or None,
        "max_clock_mhz": _to_int(mhz) or None,
        "boost_clock_mhz": boost,
        "boost_clock_estimated": boost is not None,
        "current_clock_mhz": _to_int(mhz) or None,
        "l2_cache_kb": None,
        "l3_cache_kb": None,
        "socket": None,
        "processors": 1,
        "virtualization": None,
        "slat": None,
        "instruction_sets": infer_instruction_sets(vendor, _clean(ident), cpu_name),
        "processor_id": None,
        "version": _clean(ident),
        "family": None,
        "family_code": None,
        "model_code": None,
        "stepping": None,
        "revision": None,
        "status": None,
    }


def _fallback_memory(raw: dict[str, Any]) -> dict[str, Any]:
    total = 0
    if psutil is not None:
        try:
            total = int(psutil.virtual_memory().total)
        except Exception:
            total = 0
    if total <= 0:
        total = _to_int((raw.get("computer") or {}).get("total_physical_memory"))
    result = _normalize_memory({"memory_modules": [], "memory_arrays": [], "os": raw.get("os") or {}, "computer": raw.get("computer") or {}})
    result["total_bytes"] = total or result.get("total_bytes", 0)
    return result


def _fallback_os(now_local: datetime) -> dict[str, Any]:
    raw = {
        "os": {
            "caption": f"Microsoft {platform.system()} {platform.release()}" if platform.system() == "Windows" else f"{platform.system()} {platform.release()}",
            "version": platform.version(),
            "build_number": platform.version().split(".")[-1] if platform.version() else None,
            "os_architecture": "64-bit" if sys.maxsize > 2**32 else "32-bit",
        },
        "windows": {
            "product_name": _reg_read("HKEY_LOCAL_MACHINE", r"SOFTWARE\Microsoft\Windows NT\CurrentVersion", "ProductName"),
            "display_version": _reg_read("HKEY_LOCAL_MACHINE", r"SOFTWARE\Microsoft\Windows NT\CurrentVersion", "DisplayVersion"),
            "current_build_number": _reg_read("HKEY_LOCAL_MACHINE", r"SOFTWARE\Microsoft\Windows NT\CurrentVersion", "CurrentBuildNumber"),
            "ubr": _reg_read("HKEY_LOCAL_MACHINE", r"SOFTWARE\Microsoft\Windows NT\CurrentVersion", "UBR"),
            "edition_id": _reg_read("HKEY_LOCAL_MACHINE", r"SOFTWARE\Microsoft\Windows NT\CurrentVersion", "EditionID"),
        },
    }
    return _normalize_os(raw, now_local)


def _empty_storage() -> dict[str, Any]:
    return {
        "disks": [], "orphan_volumes": [], "total_disk_bytes": 0, "volumes_total_bytes": 0,
        "volumes_used_bytes": 0, "volumes_free_bytes": 0, "disk_count": 0, "ssd_count": 0,
        "hdd_count": 0, "nvme_count": 0,
    }


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------
def collect_hardware_info(progress: ProgressCallback | None = None) -> dict[str, Any]:
    """Quét toàn bộ phần cứng và trả về dict đã chuẩn hoá (không raise)."""
    started = time.perf_counter()
    now_local = datetime.now()
    scanned_at = now_local.astimezone().isoformat(timespec="seconds")
    warnings: list[str] = []
    source = "powershell"
    raw: dict[str, Any] = {}
    collector_seconds: float | None = None

    _emit(progress, 6, "Đang khởi tạo bộ thu thập thông tin...")
    if not IS_WINDOWS:
        warnings.append("Ứng dụng được thiết kế cho Windows; một số thông tin sẽ không khả dụng.")
    try:
        _emit(progress, 14, "Đang đọc thông tin phần cứng qua WMI...")
        t0 = time.perf_counter()
        raw = _run_powershell_collector()
        collector_seconds = round(time.perf_counter() - t0, 2)
    except Exception as exc:
        source = "fallback"
        raw = {}
        warnings.append(f"Không chạy được bộ thu thập PowerShell ({exc}). Đang dùng chế độ dự phòng.")

    for err in _as_list(raw.get("errors")):
        if err:
            warnings.append(f"WMI: {err}")

    # --- CPU ---
    _emit(progress, 58, "Đang phân tích thông tin CPU...")
    cpu_raw_list = [c for c in _as_list(raw.get("cpus")) if isinstance(c, dict)]
    if cpu_raw_list:
        cpu = _normalize_cpu(raw, cpu_raw_list[0])
        socket_count = len(cpu_raw_list)
        if socket_count > 1:
            cpu["name"] = f"{socket_count} × {cpu['name']}"
            cpu["cores"] = sum(_to_int(c.get("number_of_cores")) for c in cpu_raw_list)
            cpu["threads"] = sum(_to_int(c.get("number_of_logical_processors")) for c in cpu_raw_list)
            cpu["processors"] = socket_count
            if cpu.get("l2_cache_kb"):
                cpu["l2_cache_kb"] = cpu["l2_cache_kb"] * socket_count
            if cpu.get("l3_cache_kb"):
                cpu["l3_cache_kb"] = cpu["l3_cache_kb"] * socket_count
    else:
        cpu = _fallback_cpu()
        if source == "powershell":
            warnings.append("Không đọc được thông tin CPU từ WMI; đã dùng dữ liệu dự phòng.")

    # --- Mainboard / BIOS ---
    _emit(progress, 64, "Đang xử lý thông tin bo mạch chủ & BIOS...")
    mainboard = _normalize_mainboard(raw, now_local)

    # --- RAM ---
    _emit(progress, 72, "Đang phân tích bộ nhớ RAM & từng khe cắm...")
    memory = _normalize_memory(raw)
    if not memory["modules"] and source == "powershell":
        if not any("memory" in w.lower() for w in warnings):
            warnings.append("Không đọc được chi tiết từng thanh RAM từ WMI.")
    if memory["modules"] and not memory["usage"]:
        pass  # usage rỗng chỉ khi không có cả psutil lẫn WMI OS

    # --- GPU ---
    _emit(progress, 80, "Đang xử lý thông tin card đồ họa...")
    gpus = _normalize_gpus(raw)
    if not gpus and source == "powershell":
        warnings.append("Không đọc được thông tin card đồ họa từ WMI.")
    _emit(progress, 87, "Đang kiểm tra VRAM & driver card đồ họa...")
    # Bổ sung khuyến nghị nâng cấp có cả GPU (ước tính công suất nguồn).
    mainboard["upgrade"] = recommend_upgrade(
        mainboard.get("product"), mainboard.get("manufacturer"), cpu=cpu, gpus=gpus
    )
    mainboard["chipset"] = mainboard["upgrade"].get("chipset")

    # --- Storage ---
    _emit(progress, 90, "Đang đọc thông số S.M.A.R.T ổ cứng...")
    storage = _normalize_storage(raw)
    if not storage["disks"] and source == "powershell":
        warnings.append("Không đọc được danh sách ổ cứng vật lý từ WMI.")

    # --- OS ---
    _emit(progress, 96, "Đang tổng hợp thông tin hệ điều hành...")
    os_info = _normalize_os(raw, now_local)
    if source == "fallback":
        os_info = _fallback_os(now_local)

    computer_raw = raw.get("computer") or {}
    product_raw = raw.get("product") or {}
    system_manufacturer = _clean_oem(product_raw.get("vendor")) or _clean_oem(computer_raw.get("manufacturer"))
    system_model = _clean_oem(product_raw.get("name")) or _clean_oem(computer_raw.get("model"))

    elapsed = round(time.perf_counter() - started, 2)
    data: dict[str, Any] = {
        "meta": {
            "app": APP_NAME,
            "app_version": APP_VERSION,
            "source": source,
            "scanned_at": scanned_at,
            "scan_seconds": elapsed,
            "collector_seconds": collector_seconds,
            "hostname": socket.gethostname(),
            "username": _safe_username(),
            "warnings": warnings,
        },
        "system": {
            "manufacturer": system_manufacturer,
            "model": system_model,
            "pc_system_type": mainboard.get("pc_system_type"),
            "is_custom_build": system_manufacturer is None and system_model is None,
            "hostname": socket.gethostname(),
            "domain": mainboard.get("domain"),
        },
        "cpu": cpu,
        "mainboard": mainboard,
        "memory": memory,
        "gpus": gpus,
        "storage": storage,
        "os": os_info,
    }
    _emit(progress, 100, "Hoàn tất!")
    return data


def _safe_username() -> str:
    try:
        return getpass.getuser()
    except Exception:
        return ""


if __name__ == "__main__":  # pragma: no cover - chạy thử nhanh từ terminal
    def _cli_progress(percent: int, message: str) -> None:
        print(f"[{percent:3d}%] {message}")

    result = collect_hardware_info(_cli_progress)
    print(json.dumps(result, ensure_ascii=False, indent=2))
