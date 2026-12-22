"""Phân tích chipset bo mạch chủ và đưa ra khuyến nghị nâng cấp CPU (chế độ Pro).

Kết quả mang tính tham khảo dựa trên tên chipset đọc được từ ``Win32_BaseBoard``
(ví dụ A320M, B450, B550, H610, B760...), kèm cảnh báo VRM / nguồn (PSU).
"""

from __future__ import annotations

import re
from typing import Any

__all__ = ["detect_chipset", "estimate_psu_wattage", "recommend_upgrade"]


def _rule(
    code: str,
    label: str,
    platform: str,
    socket: str,
    recommendations: list[tuple[str, str]],
    avoid: list[str],
    warnings: list[str],
    psu_min: int,
) -> dict[str, Any]:
    return {
        "code": code,
        "label": label,
        "platform": platform,
        "socket": socket,
        "recommendations": [{"cpu": cpu, "note": note} for cpu, note in recommendations],
        "avoid": avoid,
        "warnings": warnings,
        "psu_min": psu_min,
    }


_CHIPSETS: dict[str, dict[str, Any]] = {
    # ------------------------- AMD AM4 -------------------------
    "A320": _rule(
        "A320", "AMD A320", "AMD AM4", "AM4",
        [
            ("Ryzen 5 5600", "6 nhân/12 luồng — lựa chọn tối ưu cho A320 nếu BIOS đã cập nhật"),
            ("Ryzen 5 5500 / 5600G", "Phương án tiết kiệm; 5600G có iGPU"),
        ],
        ["Ryzen 7 5800X3D / 5800X / 5950X", "Ryzen 9 5900X"],
        [
            "VRM bo mạch A320 thường chỉ đáp ứng CPU ~65 W; không nên gắn CPU 105 W trở lên (dễ throttle, nóng VRM).",
            "Cần cập nhật BIOS mới nhất trên trang chủ hãng trước khi lắp Ryzen 5000.",
        ],
        550,
    ),
    "B350": _rule(
        "B350", "AMD B350", "AMD AM4", "AM4",
        [
            ("Ryzen 5 5600", "6 nhân/12 luồng — cân bằng tốt với VRM B350"),
            ("Ryzen 7 5700X", "8 nhân/16 luồng nếu BIOS hỗ trợ và tản nhiệt tốt"),
        ],
        ["Ryzen 7 5800X3D", "Ryzen 9 5950X"],
        [
            "Bo mạch B350 đời đầu cần BIOS beta/mới nhất để chạy Ryzen 5000.",
            "VRM B350 tầm trung: hạn chế CPU 105 W trở lên nếu không có tản nhiệt VRM tốt.",
        ],
        600,
    ),
    "X370": _rule(
        "X370", "AMD X370", "AMD AM4", "AM4",
        [
            ("Ryzen 7 5700X3D", "8 nhân/16 luồng, cache 3D — tối ưu cho gaming sau khi cập nhật BIOS"),
            ("Ryzen 7 5700X / Ryzen 5 5600", "Phương án tiết kiệm điện"),
        ],
        ["Ryzen 9 5950X (nếu VRM yếu)"],
        ["Cần BIOS mới nhất để hỗ trợ Ryzen 5000/5700X3D."],
        650,
    ),
    "B450": _rule(
        "B450", "AMD B450", "AMD AM4", "AM4",
        [
            ("Ryzen 7 5700X3D", "8 nhân/16 luồng, cache 3D — nâng cấp gaming tối ưu cho B450"),
            ("Ryzen 5 5600", "6 nhân/12 luồng — lựa chọn cân bằng, tiết kiệm"),
        ],
        ["Ryzen 9 5950X (VRM tầm trung dễ nóng)"],
        [
            "Cần BIOS mới nhất để nhận Ryzen 5000 / 5700X3D.",
            "VRM B450 tầm trung: CPU 105 W trở lên cần tản nhiệt VRM và luồng khí tốt trong case.",
        ],
        600,
    ),
    "X470": _rule(
        "X470", "AMD X470", "AMD AM4", "AM4",
        [
            ("Ryzen 7 5800X3D", "8 nhân/16 luồng — tối ưu gaming"),
            ("Ryzen 9 5900X / 5950X", "Nếu VRM và tản nhiệt đủ tốt"),
        ],
        [],
        ["Cần BIOS mới nhất để hỗ trợ Ryzen 5000."],
        650,
    ),
    "A520": _rule(
        "A520", "AMD A520", "AMD AM4", "AM4",
        [
            ("Ryzen 5 5600", "6 nhân/12 luồng — tối ưu cho A520"),
            ("Ryzen 5 5500", "Phương án tiết kiệm"),
        ],
        ["Ryzen 7 5800X3D / 5800X", "Ryzen 9 5900X / 5950X"],
        [
            "A520 không hỗ trợ ép xung CPU và VRM thường giới hạn ~65 W.",
            "Tránh CPU 105 W trở lên để không quá tải VRM/nguồn.",
        ],
        550,
    ),
    "B550": _rule(
        "B550", "AMD B550", "AMD AM4", "AM4",
        [
            ("Ryzen 7 5700X3D", "8 nhân/16 luồng — tối ưu gaming, không cần đổi mainboard"),
            ("Ryzen 7 5800X3D", "Nếu VRM bo mạch tốt và tản nhiệt đủ mạnh"),
            ("Ryzen 5 5600", "Lựa chọn tiết kiệm, hiệu năng/giá tốt"),
        ],
        [],
        [
            "Cần BIOS mới nhất trước khi lắp Ryzen 5000 / 5700X3D.",
            "CPU 105 W trở lên nên đi kèm tản nhiệt tháp/AIO và luồng khí tốt quanh VRM.",
        ],
        650,
    ),
    "X570": _rule(
        "X570", "AMD X570", "AMD AM4", "AM4",
        [
            ("Ryzen 7 5800X3D", "Tối ưu gaming trên nền AM4"),
            ("Ryzen 9 5950X", "16 nhân/32 luồng — nếu cần đa nhân cho công việc"),
        ],
        [],
        ["Cần BIOS mới nhất cho Ryzen 5000; theo dõi nhiệt độ VRM với CPU 105 W+."],
        700,
    ),
    # ------------------------- AMD AM5 -------------------------
    "A620": _rule(
        "A620", "AMD A620", "AMD AM5", "AM5",
        [
            ("Ryzen 5 7500F / 7600", "6 nhân/12 luồng — tối ưu cho A620"),
            ("Ryzen 5 9600X", "Nếu BIOS đã hỗ trợ Ryzen 9000"),
        ],
        ["Ryzen 7 7800X3D", "Ryzen 9 7900X / 7950X"],
        [
            "A620 giới hạn công suất CPU và không hỗ trợ ép xung; tránh CPU 120 W trở lên.",
            "Cần BIOS mới nhất để hỗ trợ các dòng Ryzen mới hơn.",
        ],
        650,
    ),
    "B650": _rule(
        "B650", "AMD B650", "AMD AM5", "AM5",
        [
            ("Ryzen 7 7800X3D", "8 nhân/16 luồng, cache 3D — tối ưu gaming"),
            ("Ryzen 5 9600X / Ryzen 7 9700X", "Nếu BIOS đã cập nhật cho Ryzen 9000"),
            ("Ryzen 9 7900X / 7950X", "Nếu cần đa nhân và tản nhiệt tốt"),
        ],
        [],
        [
            "Cần BIOS mới nhất cho Ryzen 9000; CPU 170 W nên đi kèm tản nhiệt AIO 240 mm trở lên.",
            "Kiểm tra luồng khí quanh VRM khi dùng CPU cao cấp.",
        ],
        750,
    ),
    "X670": _rule(
        "X670", "AMD X670", "AMD AM5", "AM5",
        [
            ("Ryzen 7 7800X3D / 9800X3D", "Tối ưu gaming"),
            ("Ryzen 9 7950X / 9950X", "Đa nhân cao cấp cho công việc"),
        ],
        [],
        ["Cần BIOS mới nhất; CPU 170 W+ nên dùng tản nhiệt AIO 280–360 mm."],
        800,
    ),
    "X870": _rule(
        "X870", "AMD X870 / X870E", "AMD AM5", "AM5",
        [
            ("Ryzen 7 9800X3D", "Tối ưu gaming thế hệ mới"),
            ("Ryzen 9 9950X / 9950X3D", "Đa nhân cao cấp"),
        ],
        [],
        ["CPU 170 W+ nên đi kèm tản nhiệt AIO 280–360 mm và nguồn chất lượng."],
        850,
    ),
    # ------------------------- Intel LGA1700 -------------------------
    "H610": _rule(
        "H610", "Intel H610", "Intel LGA1700", "LGA1700",
        [
            ("Core i5-12400F", "6P/12T — lựa chọn tối ưu, tiết kiệm điện"),
            ("Core i5-13400F / 14400F", "Nếu BIOS đã hỗ trợ; hiệu năng đa nhân tốt hơn"),
        ],
        ["Core i7-13700K / 14700K", "Core i9-13900K / 14900K"],
        [
            "H610 không hỗ trợ ép xung và VRM thường giới hạn ~65–125 W; tránh CPU dòng K 125 W+.",
            "Cần BIOS mới nhất để nhận CPU thế hệ 13/14.",
        ],
        550,
    ),
    "B660": _rule(
        "B660", "Intel B660", "Intel LGA1700", "LGA1700",
        [
            ("Core i5-13400F / 13600KF", "Cân bằng tốt cho gaming và làm việc"),
            ("Core i7-13700F", "Nếu VRM bo mạch và tản nhiệt đủ tốt"),
        ],
        ["Core i9-13900K / 14900K (VRM tầm trung dễ quá tải)"],
        [
            "B660 không ép xung được nhân K (chỉ ép xung RAM); cần BIOS mới cho CPU thế hệ 13/14.",
            "CPU 125 W+ nên đi kèm tản nhiệt tháp cao cấp hoặc AIO.",
        ],
        650,
    ),
    "B760": _rule(
        "B760", "Intel B760", "Intel LGA1700", "LGA1700",
        [
            ("Core i5-13600KF / 14600KF", "Tối ưu gaming, hiệu năng/giá tốt"),
            ("Core i7-14700F", "Nếu VRM tốt và cần đa nhân"),
        ],
        ["Core i9-14900K (trừ bo mạch B760 cao cấp có VRM mạnh)"],
        [
            "Cần BIOS mới nhất cho CPU thế hệ 14.",
            "CPU dòng K không ép xung được trên B760 nhưng vẫn chạy ở xung Boost cao — cần tản nhiệt tốt.",
        ],
        650,
    ),
    "Z690": _rule(
        "Z690", "Intel Z690", "Intel LGA1700", "LGA1700",
        [
            ("Core i5-13600K / 14600K", "Tối ưu gaming, hỗ trợ ép xung"),
            ("Core i7-13700K / 14700K", "Cân bằng đa nhân và gaming"),
            ("Core i9-13900K / 14900K", "Nếu tản nhiệt AIO 360 mm và VRM mạnh"),
        ],
        [],
        [
            "Cần BIOS mới nhất cho CPU thế hệ 13/14.",
            "CPU 125–253 W cần tản nhiệt AIO 240–360 mm và nguồn 750 W trở lên.",
        ],
        750,
    ),
    "Z790": _rule(
        "Z790", "Intel Z790", "Intel LGA1700", "LGA1700",
        [
            ("Core i5-14600K", "Tối ưu gaming"),
            ("Core i7-14700K", "Đa nhân mạnh, hiệu năng/giá tốt"),
            ("Core i9-14900K", "Nếu tản nhiệt AIO 360 mm và nguồn chất lượng"),
        ],
        [],
        [
            "Cần BIOS mới nhất cho CPU thế hệ 14.",
            "CPU 125–253 W cần tản nhiệt AIO 280–360 mm, nguồn 850 W trở lên cho cấu hình cao.",
        ],
        850,
    ),
    # ------------------------- Intel LGA1200 -------------------------
    "H410": _rule(
        "H410", "Intel H410", "Intel LGA1200", "LGA1200",
        [
            ("Core i5-10400F", "6 nhân/12 luồng — tối ưu cho H410"),
            ("Core i3-10100F", "Phương án tiết kiệm"),
        ],
        ["Core i7-10700K / i9-10900K"],
        [
            "H410 giới hạn công suất và không hỗ trợ ép xung; tránh CPU dòng K.",
            "Cần BIOS mới cho CPU thế hệ 11 (nếu hãng hỗ trợ).",
        ],
        450,
    ),
    "B460": _rule(
        "B460", "Intel B460", "Intel LGA1200", "LGA1200",
        [
            ("Core i5-10400F / 10600KF", "Cân bằng tốt cho B460"),
            ("Core i7-10700F", "Nếu cần đa nhân hơn"),
        ],
        ["Core i9-10900K (VRM tầm trung)"],
        ["B460 giới hạn tốc độ RAM ở 2666 MHz và không ép xung được CPU dòng K."],
        550,
    ),
    "H510": _rule(
        "H510", "Intel H510", "Intel LGA1200", "LGA1200",
        [
            ("Core i5-11400F", "6 nhân/12 luồng — tối ưu cho H510"),
            ("Core i3-10100F / 10105F", "Phương án tiết kiệm"),
        ],
        ["Core i7-11700K / i9-11900K"],
        ["H510 giới hạn công suất ~65 W, không hỗ trợ ép xung; tránh CPU dòng K."],
        500,
    ),
    "B560": _rule(
        "B560", "Intel B560", "Intel LGA1200", "LGA1200",
        [
            ("Core i5-11400F / 11600KF", "Tối ưu cho B560"),
            ("Core i7-11700F", "Nếu VRM và tản nhiệt đủ tốt"),
        ],
        ["Core i9-11900K (VRM tầm trung dễ nóng)"],
        ["B560 cho phép ép xung RAM nhưng không ép xung CPU; CPU 125 W cần tản nhiệt tốt."],
        600,
    ),
    "Z490": _rule(
        "Z490", "Intel Z490", "Intel LGA1200", "LGA1200",
        [
            ("Core i5-11600K / 10600K", "Tối ưu gaming, hỗ trợ ép xung"),
            ("Core i7-11700K / i9-11900K", "Nếu tản nhiệt AIO và VRM tốt"),
        ],
        [],
        ["Cần BIOS mới để hỗ trợ CPU thế hệ 11.", "CPU 125 W+ nên dùng tản nhiệt AIO 240 mm trở lên."],
        700,
    ),
    "Z590": _rule(
        "Z590", "Intel Z590", "Intel LGA1200", "LGA1200",
        [
            ("Core i5-11600K", "Tối ưu gaming"),
            ("Core i7-11700K", "Đa nhân tốt, hỗ trợ ép xung"),
            ("Core i9-11900K", "Nếu tản nhiệt AIO 280–360 mm"),
        ],
        [],
        ["CPU 125 W+ nên đi kèm tản nhiệt AIO 240–360 mm và nguồn 750 W trở lên."],
        750,
    ),
    # ------------------------- Intel LGA1151 -------------------------
    "Z390": _rule(
        "Z390", "Intel Z390", "Intel LGA1151", "LGA1151",
        [("Core i7-9700K", "8 nhân/8 luồng — tối ưu gaming"), ("Core i9-9900K", "8 nhân/16 luồng nếu tản nhiệt tốt")],
        [], ["Nền tảng LGA1151 đã cũ; cân nhắc nâng cấp toàn bộ nếu ngân sách cho phép."], 650,
    ),
    "B360": _rule(
        "B360", "Intel B360", "Intel LGA1151", "LGA1151",
        [("Core i5-9400F", "6 nhân/6 luồng — tối ưu cho B360"), ("Core i7-8700", "Nếu cần 6 nhân/12 luồng")],
        ["Core i7-9700K / i9-9900K"], ["B360 không hỗ trợ ép xung và giới hạn RAM 2666 MHz."], 500,
    ),
    "H310": _rule(
        "H310", "Intel H310", "Intel LGA1151", "LGA1151",
        [("Core i3-9100F", "4 nhân/4 luồng — tiết kiệm"), ("Core i5-9400F", "6 nhân/6 luồng nếu VRM cho phép")],
        ["Core i7-9700K / i9-9900K"], ["H310 giới hạn công suất thấp; tránh CPU dòng K."], 450,
    ),
    # ------------------------- HEDT / khác -------------------------
    "X99": _rule("X99", "Intel X99", "Intel LGA2011-v3", "LGA2011-v3",
                 [("Xeon E5-2680 v4 / 2690 v4", "Nhiều nhân, giá rẻ nếu cần đa nhân")],
                 [], ["Nền tảng cũ, tiêu thụ điện cao; kiểm tra nguồn và tản nhiệt."], 650),
    "X299": _rule("X299", "Intel X299", "Intel LGA2066", "LGA2066",
                 [("Core i9-10980XE / Xeon W-22xx", "Đa nhân cao cấp")],
                 [], ["Kiểm tra BIOS và tản nhiệt cho CPU 165 W+."], 800),
}

# Thứ tự ưu tiên: mã dài hơn trước để B650E/X670E/X870E không bị nhận nhầm.
_SORTED_CODES = sorted(_CHIPSETS.keys(), key=len, reverse=True)
_CODE_PATTERNS = [
    (code, re.compile(rf"(?<![A-Z0-9]){re.escape(code)}(?![0-9])")) for code in _SORTED_CODES
]


def detect_chipset(board_product: str | None) -> dict[str, Any] | None:
    """Nhận diện chipset từ tên model bo mạch chủ (ví dụ ``PRIME A320M-K`` -> A320)."""
    if not board_product:
        return None
    text = str(board_product).upper().replace("_", " ").replace("-", " ")
    for code, pattern in _CODE_PATTERNS:
        if pattern.search(text):
            rule = _CHIPSETS[code]
            # B650E / X670E / X870E: mã gốc đã đủ thông tin nhưng hiển thị tên đầy đủ hơn.
            if code in ("B650", "X670", "X870") and re.search(rf"{code}E", text):
                label = f"AMD {code}E"
            else:
                label = rule["label"]
            return {
                "code": code,
                "label": label,
                "platform": rule["platform"],
                "socket": rule["socket"],
                "rule": rule,
            }
    return None


_GPU_PSU_RULES: list[tuple[re.Pattern[str], int]] = [
    (re.compile(r"RTX\s*50?90|RTX\s*4090", re.I), 850),
    (re.compile(r"RTX\s*4080|RTX\s*5080", re.I), 750),
    (re.compile(r"RTX\s*4070\s*TI|RTX\s*5070\s*TI|RTX\s*3090", re.I), 750),
    (re.compile(r"RTX\s*4070|RTX\s*5070|RTX\s*3080", re.I), 700),
    (re.compile(r"RTX\s*3070|RTX\s*4060\s*TI", re.I), 650),
    (re.compile(r"RTX\s*3060\s*TI|RTX\s*2080|RX\s*6800|RX\s*7800|RX\s*9070", re.I), 650),
    (re.compile(r"RTX\s*3060|RTX\s*2060|RTX\s*4060|RX\s*6700|RX\s*7600|RX\s*7700|RX\s*6600", re.I), 550),
    (re.compile(r"GTX\s*1660|GTX\s*1650|GTX\s*1060|RX\s*580|RX\s*5500", re.I), 500),
    (re.compile(r"GTX\s*1050|GT\s*1030|RX\s*6400|RX\s*550", re.I), 450),
]


def estimate_psu_wattage(gpus: list[dict[str, Any]] | None) -> int:
    """Ước tính công suất nguồn (W) khuyến nghị dựa trên GPU rời đang lắp."""
    if not gpus:
        return 450
    best = 0
    for gpu in gpus:
        if not isinstance(gpu, dict):
            continue
        if gpu.get("type") not in ("discrete", "unknown"):
            continue
        name = str(gpu.get("name") or "")
        for pattern, watts in _GPU_PSU_RULES:
            if pattern.search(name):
                best = max(best, watts)
                break
    return best or 450


def recommend_upgrade(
    board_product: str | None,
    board_manufacturer: str | None = None,
    cpu: dict[str, Any] | None = None,
    gpus: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Trả về khối dữ liệu khuyến nghị nâng cấp cho bo mạch chủ."""
    detected = detect_chipset(board_product)
    psu_est = estimate_psu_wattage(gpus)
    if not detected:
        socket = (cpu or {}).get("socket")
        summary = (
            "Không nhận diện được chipset từ tên bo mạch chủ"
            + (f" (socket {socket})" if socket else "")
            + ". Hãy tra cứu trang chủ hãng để xem danh sách CPU được hỗ trợ."
        )
        return {
            "detected": False,
            "chipset": None,
            "chipset_code": None,
            "platform": None,
            "socket": socket,
            "summary": summary,
            "recommendations": [],
            "avoid": [],
            "warnings": [],
            "psu_recommended_w": psu_est,
        }

    rule = detected["rule"]
    psu_recommended = max(int(rule.get("psu_min") or 0), psu_est)
    warnings = list(rule["warnings"])
    if gpus is not None:
        warnings.append(
            f"Nguồn (PSU) khuyến nghị tối thiểu ~{psu_recommended} W cho cấu hình hiện tại "
            f"(ước tính theo GPU rời đang lắp)."
        )
    summary = (
        f"Chipset {detected['label']} ({detected['platform']}, socket {detected['socket']}): "
        f"nên nâng cấp lên {rule['recommendations'][0]['cpu']} để tối ưu hiệu năng/giá."
        if rule["recommendations"] else f"Chipset {detected['label']} ({detected['platform']})."
    )
    return {
        "detected": True,
        "chipset": detected["label"],
        "chipset_code": detected["code"],
        "platform": detected["platform"],
        "socket": detected["socket"],
        "summary": summary,
        "recommendations": rule["recommendations"],
        "avoid": rule["avoid"],
        "warnings": warnings,
        "psu_recommended_w": psu_recommended,
    }
