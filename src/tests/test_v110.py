"""Kiểm thử các tính năng mới của GetInfo v1.1.0 (không cần giao diện).

Chạy:
    python -m unittest discover -s tests -v
"""

from __future__ import annotations

import copy
import io
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from getinfo import APP_NAME, MUTEX_NAME, VERSION, WINDOW_TITLE
from getinfo import collector, reporting
from getinfo.cpu_features import infer_boost_clock_mhz, infer_instruction_sets
from getinfo.formatter import format_report
from getinfo.reporting import (
    MODE_PRO,
    MODE_STANDARD,
    build_report_sections,
    format_markdown,
)
from getinfo.upgrade import detect_chipset, estimate_psu_wattage, recommend_upgrade

try:
    import reportlab  # noqa: F401
    HAS_REPORTLAB = True
except Exception:  # pragma: no cover
    HAS_REPORTLAB = False

try:
    from PIL import Image  # noqa: F401
    HAS_PIL = True
except Exception:  # pragma: no cover
    HAS_PIL = False

try:
    import PySide6  # noqa: F401
    HAS_PYSIDE6 = True
except Exception:  # pragma: no cover
    HAS_PYSIDE6 = False

import test_getinfo as base


def _make_data(raw: dict | None = None) -> dict:
    raw = raw if raw is not None else base.make_raw()
    with mock.patch.object(collector, "_run_powershell_collector", return_value=raw), \
            mock.patch.object(collector, "_nvidia_smi_info", return_value=[base.SMI_ENTRY]):
        return collector.collect_hardware_info()


class TestVersionAndMutex(unittest.TestCase):
    def test_version_constants(self) -> None:
        self.assertEqual(APP_NAME, "GetInfo")
        self.assertEqual(VERSION, "1.1.3")
        self.assertEqual(WINDOW_TITLE, "GetInfo v1.1.3 - Windows Hardware Diagnostic")
        self.assertIn("GetInfo_SingleInstance_Mutex", MUTEX_NAME)

    def test_single_instance_guard(self) -> None:
        from getinfo.single_instance import SingleInstanceGuard

        name = f"Local\\GetInfo_UnitTest_{__import__('os').getpid()}"
        first = SingleInstanceGuard(name)
        second = SingleInstanceGuard(name)
        try:
            self.assertTrue(first.acquire())
            self.assertFalse(first.already_running)
            if __import__("sys").platform == "win32":
                self.assertFalse(second.acquire())
                self.assertTrue(second.already_running)
        finally:
            second.release()
            first.release()


class TestCpuFeatures(unittest.TestCase):
    def test_instruction_sets_amd_zen(self) -> None:
        sets = infer_instruction_sets("AMD", "AMD64 Family 23 Model 113 Stepping 0", "AMD Ryzen 3 3100")
        self.assertIn("AVX2", sets)
        self.assertIn("FMA3", sets)
        self.assertNotIn("AVX-512", sets)

    def test_instruction_sets_amd_zen4_avx512(self) -> None:
        sets = infer_instruction_sets("AMD", "AMD64 Family 25 Model 97 Stepping 1", "AMD Ryzen 7 7800X3D")
        self.assertIn("AVX2", sets)
        self.assertIn("AVX-512", sets)

    def test_instruction_sets_intel(self) -> None:
        sets = infer_instruction_sets("Intel", "Intel64 Family 6 Model 151 Stepping 5", "12th Gen Intel(R) Core(TM) i5-12400F")
        self.assertIn("AVX2", sets)
        self.assertIn("FMA3", sets)
        self.assertIn("SSE4.2", sets)

    def test_boost_clock_inference(self) -> None:
        self.assertEqual(infer_boost_clock_mhz("AMD Ryzen 3 3100 4-Core Processor"), 3900)
        self.assertEqual(infer_boost_clock_mhz("AMD Ryzen 7 5700X3D 8-Core Processor"), 4100)
        self.assertEqual(infer_boost_clock_mhz("12th Gen Intel(R) Core(TM) i5-12400F"), 4400)
        self.assertEqual(infer_boost_clock_mhz("Intel(R) Core(TM) i7-14700K"), 5600)
        self.assertIsNone(infer_boost_clock_mhz("Some Unknown CPU"))


class TestProData(unittest.TestCase):
    def setUp(self) -> None:
        self.data = _make_data()

    def test_cpu_pro_fields(self) -> None:
        cpu = self.data["cpu"]
        self.assertEqual(cpu["boost_clock_mhz"], 3900)
        self.assertIn("AVX2", cpu["instruction_sets"])
        self.assertIn("FMA3", cpu["instruction_sets"])
        self.assertTrue(cpu["boost_clock_estimated"])

    def test_memory_channel_xmp(self) -> None:
        mem = self.data["memory"]
        self.assertEqual(mem["channel"], "Dual-Channel")
        self.assertIn("DIMM_A1", mem["channel_detail"])
        self.assertTrue(mem["xmp"]["available"])
        self.assertFalse(mem["xmp"]["enabled"])
        self.assertIn("3000", mem["xmp"]["text"])
        self.assertIsNone(mem["cas_latency"])
        for mod in mem["modules"]:
            self.assertIn("serial_number", mod)

    def test_memory_single_channel_detection(self) -> None:
        raw = base.make_raw()
        raw["memory_modules"] = raw["memory_modules"][:1]
        raw["memory_arrays"] = [{"memory_devices": 2, "max_capacity_ex": 134217728, "memory_error_correction": 3}]
        data = _make_data(raw)
        self.assertEqual(data["memory"]["channel"], "Single-Channel")

    def test_storage_smart(self) -> None:
        raw = base.make_raw()
        for pd in raw["physical_disks"]:
            pd.update({
                "temperature_c": 41,
                "power_on_hours": 12000,
                "wear_percent": 5.0,
                "start_stop_cycles": 100,
                "load_unload_cycles": 200,
                "read_errors_total": 0,
                "read_errors_uncorrected": 0,
                "write_errors_total": 0,
                "write_errors_uncorrected": 0,
                "serial_number": "SN-ABC-123",
            })
        data = _make_data(raw)
        disk = data["storage"]["disks"][0]  # ổ chứa C: (SSD NVMe)
        smart = disk["smart"]
        self.assertTrue(smart["available"])
        self.assertEqual(smart["power_on_hours"], 12000)
        self.assertEqual(smart["temperature_c"], 41)
        self.assertEqual(smart["wear_percent"], 5.0)
        self.assertEqual(smart["health_percent"], 95.0)
        self.assertIsNotNone(smart["tbw_estimated_tb"])
        self.assertEqual(disk["serial_number"], "SN-ABC-123")

    def test_gpu_refresh_rate(self) -> None:
        gpu = self.data["gpus"][0]
        self.assertEqual(gpu["refresh_rate_hz"], 60)
        self.assertEqual(gpu["resolution_width"], 1920)
        self.assertEqual(gpu["resolution_height"], 1080)

    def test_upgrade_recommendation_a320(self) -> None:
        board = self.data["mainboard"]
        self.assertEqual(board["chipset"], "AMD A320")
        up = board["upgrade"]
        self.assertTrue(up["detected"])
        self.assertEqual(up["socket"], "AM4")
        self.assertGreaterEqual(up["psu_recommended_w"], 500)
        rec_cpus = " ".join(r["cpu"] for r in up["recommendations"])
        self.assertIn("Ryzen 5 5600", rec_cpus)
        self.assertTrue(any("VRM" in w for w in up["warnings"]))
        self.assertTrue(any("BIOS" in w for w in up["warnings"]))


class TestUpgradeRules(unittest.TestCase):
    def test_detect_chipsets(self) -> None:
        cases = {
            "PRIME A320M-K": "A320",
            "B450M DS3H": "B450",
            "ROG STRIX B550-F GAMING": "B550",
            "MAG B760M MORTAR": "B760",
            "PRIME H610M-K D4": "H610",
            "Z790 AORUS ELITE": "Z790",
            "TUF GAMING B650-PLUS": "B650",
            "MAG X670E TOMAHAWK": "X670E",
            "Unknown Board": None,
        }
        for product, expected in cases.items():
            with self.subTest(product=product):
                detected = detect_chipset(product)
                if expected is None:
                    self.assertIsNone(detected)
                else:
                    self.assertIsNotNone(detected)
                    if expected.endswith("E"):
                        self.assertEqual(detected["code"], expected[:-1])
                        self.assertTrue(detected["label"].endswith("E"))
                    else:
                        self.assertEqual(detected["code"], expected)

    def test_unknown_chipset(self) -> None:
        up = recommend_upgrade("Mystery Board X", "OEM", cpu={"socket": "AM4"}, gpus=[])
        self.assertFalse(up["detected"])
        self.assertIn("Không nhận diện", up["summary"])

    def test_psu_estimation(self) -> None:
        self.assertEqual(estimate_psu_wattage([]), 450)
        self.assertEqual(estimate_psu_wattage([{"name": "NVIDIA GeForce RTX 4090", "type": "discrete"}]), 850)
        self.assertGreaterEqual(
            estimate_psu_wattage([{"name": "NVIDIA GeForce GTX 1660", "type": "discrete"}]),
            500,
        )


class TestReportingModes(unittest.TestCase):
    def setUp(self) -> None:
        self.data = _make_data()

    def _section(self, mode: str, title: str) -> dict:
        for section in build_report_sections(self.data, mode):
            if section["title"] == title:
                return section
        self.fail(f"Không tìm thấy section {title} ở mode {mode}")

    def test_standard_mode_is_full_v10_content(self) -> None:
        """Standard = toàn bộ thông số như v1.0.0, không chứa chỉ số chuyên sâu mới của Pro."""
        sections = build_report_sections(self.data, MODE_STANDARD)
        titles = [s["title"] for s in sections]
        for expected in ("CPU", "Mainboard & BIOS", "RAM", "Hệ điều hành", "Thông tin máy"):
            self.assertIn(expected, titles)
        self.assertIn("RAM — Khe DIMM_A1", titles)
        self.assertIn("RAM — Khe DIMM_B1", titles)
        self.assertTrue(any(t.startswith("Ổ cứng #1") for t in titles))
        self.assertNotIn("Khuyến nghị nâng cấp (Upgrade Recommendation)", titles)

        cpu = self._section(MODE_STANDARD, "CPU")
        cpu_labels = [r[0] for r in cpu["rows"]]
        for expected in (
            "Tên đầy đủ", "Hãng sản xuất", "Kiến trúc", "Nhân / Luồng", "Socket",
            "Xung nhịp cơ bản", "Xung nhịp tối đa (WMI)", "Xung nhịp hiện tại",
            "Bộ nhớ đệm L2", "Bộ nhớ đệm L3", "Ảo hóa (VT-x / AMD-V)", "SLAT", "Processor ID",
        ):
            self.assertIn(expected, cpu_labels)
        for forbidden in ("Xung nhịp Boost", "Tập lệnh hỗ trợ", "Ảo hóa phần cứng (Firmware)"):
            self.assertNotIn(forbidden, cpu_labels)

        board = self._section(MODE_STANDARD, "Mainboard & BIOS")
        board_labels = [r[0] for r in board["rows"]]
        for expected in ("Hãng sản xuất", "Model sản phẩm", "Hãng BIOS", "Phiên bản BIOS", "Ngày phát hành BIOS (YYYY-MM-DD)"):
            self.assertIn(expected, board_labels)

        ram = self._section(MODE_STANDARD, "RAM")
        ram_labels = [r[0] for r in ram["rows"]]
        for expected in (
            "Tổng dung lượng", "Khe cắm", "Loại RAM", "Bus đang chạy (ConfiguredClockSpeed)",
            "Bus thiết kế / danh định (Speed)", "ECC", "Dung lượng tối đa hỗ trợ",
        ):
            self.assertIn(expected, ram_labels)
        for forbidden in ("Cấu hình kênh bộ nhớ", "CAS Latency", "Trạng thái XMP / EXPO"):
            self.assertNotIn(forbidden, ram_labels)

        module = self._section(MODE_STANDARD, "RAM — Khe DIMM_A1")
        module_labels = [r[0] for r in module["rows"]]
        for expected in ("Hãng sản xuất", "Part Number", "Dung lượng", "Tốc độ đang chạy", "Tốc độ danh định", "Bus thiết kế (Part Number)"):
            self.assertIn(expected, module_labels)
        self.assertNotIn("Serial Number", module_labels)

        gpu = self._section(MODE_STANDARD, "Card đồ họa (GPU) — Card 1")
        gpu_labels = [r[0] for r in gpu["rows"]]
        for expected in ("Model GPU", "Dung lượng VRAM", "Driver Version (WMI)", "Ngày phát hành driver", "Độ phân giải hiện tại"):
            self.assertIn(expected, gpu_labels)
        self.assertNotIn("Tần số quét", gpu_labels)

        disk = next(s for s in sections if s["title"].startswith("Ổ cứng #1"))
        disk_labels = [r[0] for r in disk["rows"]]
        for expected in ("Model", "Dung lượng", "Chuẩn giao tiếp", "Firmware", "Sức khỏe (Health Status)"):
            self.assertIn(expected, disk_labels)
        self.assertNotIn("Serial Number", disk_labels)
        self.assertFalse(any(label.startswith("S.M.A.R.T") for label in disk_labels))

        os_sec = self._section(MODE_STANDARD, "Hệ điều hành")
        self.assertGreater(len(os_sec["rows"]), 10)
        machine = self._section(MODE_STANDARD, "Thông tin máy")
        self.assertIn(("Chế độ báo cáo", "Cơ bản (Standard)"), machine["rows"])

    def test_pro_mode_contains_technical_details(self) -> None:
        sections = build_report_sections(self.data, MODE_PRO)
        titles = [s["title"] for s in sections]
        self.assertIn("Khuyến nghị nâng cấp (Upgrade Recommendation)", titles)
        self.assertIn("RAM — Khe DIMM_A1", titles)
        self.assertIn("RAM — Khe DIMM_B1", titles)
        self.assertTrue(any(t.startswith("Ổ cứng #1") for t in titles))
        cpu = self._section(MODE_PRO, "CPU")
        labels = [r[0] for r in cpu["rows"]]
        for expected in ("Socket", "Tập lệnh hỗ trợ", "Xung nhịp Boost", "Ảo hóa phần cứng (Firmware)", "Bộ nhớ đệm L2", "Bộ nhớ đệm L3"):
            self.assertIn(expected, labels)
        ram = self._section(MODE_PRO, "RAM")
        ram_labels = [r[0] for r in ram["rows"]]
        for expected in ("Cấu hình kênh bộ nhớ", "CAS Latency", "Trạng thái XMP / EXPO", "Bus thiết kế / danh định (Speed)"):
            self.assertIn(expected, ram_labels)
        module = self._section(MODE_PRO, "RAM — Khe DIMM_A1")
        module_labels = [r[0] for r in module["rows"]]
        for expected in ("Hãng sản xuất", "Part Number", "Serial Number"):
            self.assertIn(expected, module_labels)
        up = self._section(MODE_PRO, "Khuyến nghị nâng cấp (Upgrade Recommendation)")
        self.assertTrue(any("Ryzen 5 5600" in r[1] for r in up["rows"]))
        self.assertTrue(any("VRM" in r[1] or "PSU" in r[1] for r in up["rows"]))
        gpu = self._section(MODE_PRO, "Card đồ họa (GPU) — Card 1")
        gpu_labels = [r[0] for r in gpu["rows"]]
        for expected in ("Driver Version (WMI)", "Ngày phát hành driver", "Độ phân giải hiện tại", "Tần số quét"):
            self.assertIn(expected, gpu_labels)
        os_sec = self._section(MODE_PRO, "Hệ điều hành")
        self.assertGreater(len(os_sec["rows"]), 10)

    def test_markdown_mode_sync(self) -> None:
        std = format_markdown(self.data, MODE_STANDARD)
        pro = format_markdown(self.data, MODE_PRO)
        self.assertIn("Cơ bản (Standard)", std)
        self.assertIn("Chuyên sâu (Pro)", pro)
        self.assertIn("## CPU", std)
        # Standard vẫn đầy đủ nội dung như v1.0.0
        self.assertIn("Socket", std)
        self.assertIn("## RAM — Khe DIMM_A1", std)
        self.assertIn("## Mainboard & BIOS", std)
        self.assertIn("Sức khỏe (Health Status)", std)
        # Nhưng không có chỉ số chuyên sâu mới của Pro
        self.assertNotIn("Tập lệnh hỗ trợ", std)
        self.assertNotIn("Khuyến nghị nâng cấp", std)
        self.assertNotIn("S.M.A.R.T", std)
        self.assertNotIn("CAS Latency", std)
        self.assertNotIn("Serial Number", std)
        self.assertNotIn("Tần số quét", std)
        # Pro có đủ phần cơ bản + chuyên sâu
        self.assertIn("Socket", pro)
        self.assertIn("Tập lệnh hỗ trợ", pro)
        self.assertIn("Khuyến nghị nâng cấp", pro)
        self.assertIn("## RAM — Khe DIMM_A1", pro)
        self.assertIn("Serial Number", pro)
        self.assertIn("S.M.A.R.T", pro)
        self.assertIn("Tần số quét", pro)

    def test_text_report_mode_sync(self) -> None:
        std = format_report(self.data, "standard")
        pro = format_report(self.data, "pro")
        self.assertIn("CHẾ ĐỘ CƠ BẢN", std)
        # Standard vẫn đủ nội dung cơ bản như v1.0.0
        self.assertIn("• Xung nhịp tối đa (WMI)", std)
        self.assertIn("• Khe DIMM_A1", std)
        self.assertIn("• Hãng BIOS", std)
        self.assertNotIn("Tập lệnh hỗ trợ", std)
        self.assertNotIn("Khuyến nghị nâng cấp", std)
        self.assertNotIn("XMP / EXPO", std)
        self.assertNotIn("Cấu hình kênh bộ nhớ", std)
        self.assertNotIn("CAS Latency", std)
        self.assertIn("Tập lệnh hỗ trợ", pro)
        self.assertIn("Khuyến nghị nâng cấp", pro)
        self.assertIn("Cấu hình kênh bộ nhớ", pro)
        self.assertIn("XMP / EXPO", pro)
        self.assertIn("CAS Latency", pro)
        # Mặc định vẫn là Pro để tương thích v1.0.0
        self.assertEqual(format_report(self.data), pro)

    def test_minimal_data_sections_do_not_crash(self) -> None:
        minimal = {"meta": {}, "system": {}, "cpu": {}, "mainboard": {}, "memory": {}, "gpus": [], "storage": {}, "os": {}}
        for mode in (MODE_STANDARD, MODE_PRO):
            sections = build_report_sections(minimal, mode)
            self.assertTrue(sections)
            md = format_markdown(minimal, mode)
            self.assertIn("# GetInfo", md)

    @unittest.skipUnless(HAS_REPORTLAB, "Cần reportlab để xuất PDF")
    def test_text_pdf_standard_and_pro(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            std_path = reporting.build_text_pdf(self.data, MODE_STANDARD, Path(tmp) / "std.pdf")
            pro_path = reporting.build_text_pdf(self.data, MODE_PRO, Path(tmp) / "pro.pdf")
            self.assertTrue(std_path.exists() and std_path.stat().st_size > 5000)
            self.assertTrue(pro_path.exists() and pro_path.stat().st_size > std_path.stat().st_size)
            self.assertEqual(std_path.read_bytes()[:5], b"%PDF-")
            # Font tiếng Việt phải đăng ký được TTF (không rơi về Helvetica nếu máy có Arial/Roboto/DejaVu)
            regular, _bold, _italic = reporting.register_vietnamese_fonts()
            self.assertTrue(regular)

    @unittest.skipUnless(HAS_REPORTLAB and HAS_PIL, "Cần reportlab + pillow để xuất PDF trực quan")
    def test_visual_pdf_with_long_image(self) -> None:
        from PIL import Image as PILImage

        img = PILImage.new("RGB", (1100, 3000), "#0B1220")
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        png = buf.getvalue()
        with tempfile.TemporaryDirectory() as tmp:
            out = reporting.build_visual_pdf(
                self.data, MODE_STANDARD,
                [("CPU", png), ("Storage", png)],
                Path(tmp) / "visual.pdf",
            )
            self.assertTrue(out.exists() and out.stat().st_size > 10000)
            content = out.read_bytes()
            self.assertEqual(content[:5], b"%PDF-")
            # Ảnh cao 3000px sẽ được cắt thành nhiều trang -> nhiều hơn 1 trang nội dung
            self.assertGreater(content.count(b"/Type /Page\n") + content.count(b"/Type /Page "), 2)


class TestExportGui(unittest.TestCase):
    """Kiểm thử hồi quy lỗi chụp ảnh PNG trống (toàn bộ ảnh chỉ có 1 màu nền)."""

    def setUp(self) -> None:
        self.data = _make_data()

    @unittest.skipUnless(HAS_PYSIDE6 and HAS_PIL, "Cần PySide6 + pillow để test chụp ảnh")
    def test_capture_all_pages_renders_content(self) -> None:
        import os

        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication, QStackedWidget

        from getinfo.exporter import capture_all_pages
        from getinfo.pages import create_pages

        app = QApplication.instance() or QApplication([])
        stack = QStackedWidget()
        pages = create_pages()
        for page in pages.values():
            stack.addWidget(page)
        stack.resize(1080, 800)
        stack.show()
        app.processEvents()
        for page in pages.values():
            page.update_data(self.data, MODE_STANDARD)
        stack.setCurrentWidget(pages["cpu"])
        app.processEvents()

        results = capture_all_pages(stack, pages)
        self.assertEqual(len(results), 7)
        for key, _title, png in results:
            self.assertTrue(png.startswith(b"\x89PNG"), f"Ảnh {key} không phải PNG hợp lệ")
            image = Image.open(io.BytesIO(png)).convert("RGB")
            colors = image.getcolors(maxcolors=1_000_000)
            self.assertTrue(
                colors and len(colors) > 1,
                f"Ảnh {key} bị trống (chỉ có {len(colors) if colors else 0} màu) — lỗi setUpdatesEnabled/không vẽ",
            )

    def test_open_in_file_manager_missing_path(self) -> None:
        from getinfo.exporter import open_in_file_manager

        self.assertFalse(open_in_file_manager(Path(tempfile.gettempdir()) / "getinfo_khong_ton_tai_xyz"))


class TestStatusCard(unittest.TestCase):
    """Kiểm thử thẻ trạng thái ở chân sidebar (StatusCard)."""

    @unittest.skipUnless(HAS_PYSIDE6, "Cần PySide6")
    def test_rows_and_states(self) -> None:
        import os

        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication

        from getinfo.widgets import StatusCard

        app = QApplication.instance() or QApplication([])
        card = StatusCard()
        card.resize(206, 120)

        card.set_state(
            "ready",
            "Xuất PDF thành công",
            rows=[
                ("Chế độ", "Chuyên sâu (Pro)"),
                ("Tệp", "GetInfo_Visual_test.pdf", r"C:\x\GetInfo_Visual_test.pdf", "middle"),
            ],
            tooltip=r"C:\x\GetInfo_Visual_test.pdf",
            action_text="Mở thư mục",
            action_callback=lambda: None,
        )
        app.processEvents()
        self.assertEqual(list(card._rows.keys()), ["Chế độ", "Tệp"])
        self.assertTrue(card.divider.isVisibleTo(card))
        self.assertTrue(card.action_btn.isVisibleTo(card))
        self.assertFalse(card.detail.isVisibleTo(card))
        self.assertEqual(card._rows["Tệp"].toolTip(), r"C:\x\GetInfo_Visual_test.pdf")

        # Đổi trạng thái: các dòng cũ phải bị gỡ khỏi layout (không vẽ chồng)
        card.set_state("scan", "Đang quét...", rows=[("Tiến độ", "0%")], detail="Đang đọc...")
        app.processEvents()
        self.assertEqual(list(card._rows.keys()), ["Tiến độ"])
        self.assertEqual(card.rows_layout.count(), 2)
        self.assertFalse(card.action_btn.isVisibleTo(card))
        self.assertTrue(card.detail.isVisibleTo(card))
        card.update_row("Tiến độ", "42%")
        self.assertEqual(card._rows["Tiến độ"].full_text(), "42%")
        card.set_detail("Xong")
        self.assertEqual(card.detail.text(), "Xong")

        # Trạng thái lỗi không có dòng khoá/giá trị -> ẩn đường phân cách
        card.set_state("error", "Quét thất bại", detail="Lỗi")
        app.processEvents()
        self.assertEqual(card.rows_layout.count(), 0)
        self.assertFalse(card.divider.isVisibleTo(card))
        self.assertEqual(card.dot._color.name().upper(), "#F87171")


if __name__ == "__main__":
    unittest.main(verbosity=2)
