"""Suy luận thông tin CPU bổ sung cho chế độ Pro (tập lệnh, xung nhịp Boost).

WMI (``Win32_Processor``) không cung cấp trực tiếp danh sách tập lệnh hay xung
nhịp Boost. Module này suy luận từ hãng / family / model / tên thương mại của
CPU — kết quả mang tính tham khảo và được ghi rõ nguồn trong giao diện/báo cáo.
"""

from __future__ import annotations

import re

__all__ = [
    "infer_instruction_sets",
    "infer_boost_clock_mhz",
]


def _parse_family_model(description: str | None) -> tuple[int | None, int | None]:
    if not description:
        return None, None
    match = re.search(r"Family\s+(\d+)\s+Model\s+(\d+)", description, re.IGNORECASE)
    if not match:
        return None, None
    try:
        return int(match.group(1)), int(match.group(2))
    except ValueError:
        return None, None


def infer_instruction_sets(
    manufacturer: str | None,
    description: str | None = None,
    name: str | None = None,
) -> list[str]:
    """Trả về danh sách tập lệnh phổ biến mà CPU gần như chắc chắn hỗ trợ."""
    vendor = (manufacturer or "").lower()
    text = f"{description or ''} {name or ''}"
    family, model = _parse_family_model(description)
    sets: list[str] = []

    def add(*items: str) -> None:
        for item in items:
            if item not in sets:
                sets.append(item)

    is_amd = "amd" in vendor or "authenticamd" in text.lower()
    is_intel = "intel" in vendor or "genuineintel" in text.lower()

    if is_amd:
        add("SSE2", "SSE3", "SSSE3", "SSE4.1", "SSE4.2")
        if family is not None:
            if family >= 0x17:  # Zen / Zen+ / Zen 2 / Zen 3 / Zen 4 / Zen 5
                add("AVX", "AVX2", "FMA3", "BMI1", "BMI2", "AES-NI", "F16C")
                if family >= 0x1A or re.search(r"\b(7[0-9]{3}|9[0-9]{3})", name or ""):
                    # Zen 4 (Ryzen 7000) và Zen 5 (Ryzen 9000) hỗ trợ AVX-512.
                    add("AVX-512")
            elif family == 0x15 or family == 0x16:  # Bulldozer / Piledriver / Steamroller / Excavator
                add("AVX", "FMA3", "AES-NI", "F16C")
            else:
                add("SSE4A", "AVX" if family >= 0x15 else "MMX")
        else:
            add("AVX", "AVX2", "FMA3", "AES-NI")
        return sets

    if is_intel:
        add("SSE2", "SSE3", "SSSE3", "SSE4.1", "SSE4.2")
        if family == 6 and model is not None:
            if model >= 0x3C:  # Haswell trở lên
                add("AVX", "AVX2", "FMA3", "BMI1", "BMI2", "AES-NI", "F16C")
                avx512_models = {0x55, 0x6A, 0x6C, 0x7D, 0x7E, 0x8C, 0x8D, 0x8F, 0xCF}
                if model in avx512_models:
                    add("AVX-512")
            elif model >= 0x2A:  # Sandy Bridge / Ivy Bridge
                add("AVX", "AES-NI")
        else:
            # Không rõ family/model: suy luận theo tên CPU.
            if re.search(r"(i[3579][-_]?(?:[4-9]\d{3}|1[0-4]\d{3})|core\s*ultra)", name or "", re.IGNORECASE):
                add("AVX", "AVX2", "FMA3", "BMI1", "BMI2", "AES-NI", "F16C")
            elif re.search(r"(i[3579][-_]?[2-3]\d{3}|pentium|celeron)", name or "", re.IGNORECASE):
                add("AVX", "AVX2", "FMA3", "AES-NI")
            else:
                add("AVX", "AES-NI")
        return sets

    add("SSE2", "SSE3", "SSSE3", "SSE4.1", "SSE4.2")
    return sets


# ---------------------------------------------------------------------------
# Bảng xung nhịp Boost ước tính (MHz) cho các dòng CPU phổ biến
# ---------------------------------------------------------------------------
_AMD_BOOST_TABLE: dict[str, int] = {
    "3100": 3900, "3300X": 4300, "3500X": 4100, "3600": 4200, "3600X": 4400,
    "3700X": 4400, "3800X": 4500, "3900X": 4600, "3950X": 4700,
    "4100": 4000, "4500": 4200, "4600G": 4300, "4650G": 4300,
    "5500": 4200, "5600": 4400, "5600X": 4600, "5600G": 4400, "5700X": 4600,
    "5700X3D": 4100, "5700G": 4600, "5800X": 4700, "5800X3D": 4500,
    "5900X": 4800, "5950X": 4900,
    "7500F": 5000, "7600": 5100, "7600X": 5300, "7700": 5300, "7700X": 5400,
    "7800X3D": 5000, "7900": 5400, "7900X": 5600, "7950X": 5700,
    "7950X3D": 5700, "8600G": 5000, "8700G": 5100,
    "9600X": 5400, "9700X": 5500, "9800X3D": 5200, "9900X": 5600,
    "9950X": 5700, "9950X3D": 5700,
}

_INTEL_BOOST_TABLE: dict[str, int] = {
    "6700K": 4200, "7700K": 4500, "8700K": 4700, "9700K": 4900, "9900K": 5000,
    "10400F": 4300, "10400": 4300, "10600K": 4800, "10700K": 5100, "10900K": 5300,
    "11400F": 4400, "11400": 4400, "11600K": 4900, "11700K": 5000, "11900K": 5300,
    "12100F": 4300, "12100": 4300, "12400F": 4400, "12400": 4400, "12490F": 4600,
    "12500": 4600, "12600K": 4900, "12600KF": 4900, "12700K": 5000, "12700KF": 5000,
    "12900K": 5200, "12900KF": 5200,
    "13100F": 4500, "13400F": 4600, "13400": 4600, "13500": 4800,
    "13600K": 5100, "13600KF": 5100, "13700K": 5400, "13700KF": 5400,
    "13900K": 5800, "13900KF": 5800,
    "14100F": 4700, "14400F": 4700, "14400": 4700, "14500": 5000,
    "14600K": 5300, "14600KF": 5300, "14700K": 5600, "14700KF": 5600,
    "14900K": 6000, "14900KF": 6000,
}


def infer_boost_clock_mhz(
    name: str | None,
    description: str | None = None,
) -> int | None:
    """Ước tính xung nhịp Boost tối đa (MHz) từ tên thương mại của CPU."""
    if not name:
        return None
    text = name.upper()

    amd_match = re.search(r"RYZEN\s+(?:PRO\s+)?(?:AI\s+)?[3579]\s+(\d{4}[A-Z0-9]*)", text)
    if amd_match:
        token = amd_match.group(1)
        if token in _AMD_BOOST_TABLE:
            return _AMD_BOOST_TABLE[token]
        # Bỏ hậu tố G/F nếu bảng chỉ có bản X/không hậu tố.
        stripped = re.sub(r"(G|F)$", "", token)
        if stripped in _AMD_BOOST_TABLE:
            return _AMD_BOOST_TABLE[stripped]
        return None

    intel_match = re.search(r"\bI[3579][- ]?(\d{4,5}[A-Z]*)\b", text)
    if intel_match:
        token = intel_match.group(1)
        if token in _INTEL_BOOST_TABLE:
            return _INTEL_BOOST_TABLE[token]
        stripped = re.sub(r"(F|KF|K|T)$", "", token)
        if stripped in _INTEL_BOOST_TABLE:
            return _INTEL_BOOST_TABLE[stripped]
        # Ultra 5/7/9 200 series: không có bảng cố định.
        return None
    return None
