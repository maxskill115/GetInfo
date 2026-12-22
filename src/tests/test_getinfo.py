"""Kiểm thử logic của GetInfo (không cần giao diện).

Chạy:
    python -m unittest discover -s tests -v
"""

from __future__ import annotations

import copy
import json
import unittest
from datetime import datetime, timedelta
from unittest import mock

from getinfo import collector
from getinfo.collector import (
    _format_duration_vn,
    _gpu_type_label,
    _infer_ram_type,
    infer_part_number_speed_mhz,
    _normalize_cpu,
    _normalize_gpus,
    _normalize_mainboard,
    _normalize_memory,
    _normalize_os,
    _normalize_storage,
    collect_hardware_info,
)
from getinfo.formatter import (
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
    fmt_speed,
    format_json,
    format_report,
    gpu_driver_text,
    os_full_name,
    primary_gpu,
    system_disk,
    system_volume,
)

GIB = 1024 ** 3
TIB = 1024 ** 4
NOW = datetime(2026, 12, 22, 14, 0, 0)


def make_raw() -> dict:
    """Dữ liệu thô mô phỏng kết quả collector.ps1 của một máy để bàn."""
    return {
        "errors": [],
        "computer": {
            "manufacturer": "To be filled by O.E.M.",
            "model": "To be filled by O.E.M.",
            "number_of_processors": 2,
            "total_physical_memory": 16 * GIB,
            "pc_system_type": 1,
            "domain": "WORKGROUP",
        },
        "product": {"vendor": "Default string", "name": "Default string"},
        "baseboard": {
            "manufacturer": "ASUSTeK COMPUTER INC.",
            "product": "PRIME A320M-K",
            "version": "Rev X.0x",
        },
        "bios": {
            "manufacturer": "American Megatrends Inc.",
            "name": "5409",
            "version": "ALASKA - 1072009",
            "smbios_version": "5409",
            "release_date": "2020-01-07",
            "smbios_major": 3,
            "smbios_minor": 1,
        },
        "cpus": [
            {
                "name": "AMD Ryzen 3 3100 4-Core Processor",
                "manufacturer": "AuthenticAMD",
                "architecture": 9,
                "description": "AMD64 Family 23 Model 113 Stepping 0",
                "number_of_cores": 4,
                "number_of_logical_processors": 8,
                "max_clock_speed": 3593,
                "current_clock_speed": 3593,
                "l2_cache_size": 2048,
                "l3_cache_size": 16384,
                "socket_designation": "AM4",
                "virtualization_firmware_enabled": True,
                "second_level_address_translation_extensions": True,
                "processor_id": "178BFBFF00870F10",
                "version": "Model 1, Stepping 0",
            },
            {
                "name": "AMD Ryzen 3 3100 4-Core Processor",
                "manufacturer": "AuthenticAMD",
                "architecture": 9,
                "number_of_cores": 4,
                "number_of_logical_processors": 8,
                "max_clock_speed": 3593,
                "current_clock_speed": 3593,
                "l2_cache_size": 2048,
                "l3_cache_size": 16384,
            },
        ],
        "memory_modules": [
            {
                "capacity": 8 * GIB,
                "speed": 3000,
                "configured_clock_speed": 2666,
                "smbios_memory_type": 26,
                "memory_type": 0,
                "configured_voltage": 1200,
                "min_voltage": 1200,
                "part_number": "m378a1k43cb2-ctd",
                "manufacturer": "Samsung",
                "device_locator": "DIMM_B1",
                "bank_label": "BANK 1",
                "form_factor": 8,
                "data_width": 64,
                "total_width": 64,
            },
            {
                "capacity": 8 * GIB,
                "speed": 2666,
                "configured_clock_speed": 2666,
                "smbios_memory_type": 0,
                "memory_type": 0,
                "configured_voltage": 1200,
                "min_voltage": 0,
                "part_number": "ddr4 3000",
                "manufacturer": "Unknown",
                "device_locator": "DIMM_A1",
                "bank_label": "BANK 0",
                "form_factor": 8,
                "data_width": 64,
                "total_width": 64,
            },
        ],
        "memory_arrays": [
            {
                "memory_devices": 2,
                "max_capacity_ex": 134217728,  # KB -> 128 GB
                "max_capacity": 0,
                "memory_error_correction": 3,  # None
            }
        ],
        "video_controllers": [
            {
                "name": "NVIDIA GeForce GTX 1660",
                "pnp_device_id": r"PCI\VEN_10DE&DEV_2184&SUBSYS_20007377&REV_A1\4&1FC990D7&0&0019",
                "adapter_compatibility": "NVIDIA",
                "adapter_ram": 4293918720,  # ~4 GB, bị uint32 cắt
                "driver_version": "32.0.15.6094",
                "driver_date": "2024-08-14",
                "current_horizontal_resolution": 1920,
                "current_vertical_resolution": 1080,
                "current_refresh_rate": 60,
                "status": "OK",
                "video_processor": "NVIDIA GeForce GTX 1660",
                "inf_filename": "oem10.inf",
            },
            {
                "name": "Intel(R) UHD Graphics 630",
                "pnp_device_id": r"PCI\VEN_8086&DEV_3E92&SUBSYS_86941043&REV_00\3&11583659&0&10",
                "adapter_compatibility": "Intel Corporation",
                "adapter_ram": 1073741824,
                "driver_version": "27.20.100.9030",
                "driver_date": "2020-05-19",
                "current_horizontal_resolution": 0,
                "current_vertical_resolution": 0,
                "current_refresh_rate": 0,
                "status": "OK",
                "video_processor": "Intel(R) UHD Graphics 630",
                "inf_filename": "igdlh64.inf",
            },
        ],
        "gpu_registry": [
            {
                "matching_device_id": r"PCI\VEN_10DE&DEV_2184",
                "driver_desc": "NVIDIA GeForce GTX 1660",
                "memory_size_qw": 6 * GIB,
                "memory_size_legacy": 0,
            }
        ],
        "physical_disks": [
            {
                "device_id": "4",
                "friendly_name": "Lexar SSD NM620 512GB",
                "media_type": "SSD",
                "bus_type": "NVMe",
                "health_status": "Healthy",
                "spindle_speed": 0,
                "size": 512110190592,
                "firmware_version": "SN10660",
            },
            {
                "device_id": "0",
                "friendly_name": "ST16000NM000D-3PC101",
                "media_type": "HDD",
                "bus_type": "SATA",
                "health_status": "Healthy",
                "spindle_speed": 7200,
                "size": 16 * TIB,
                "firmware_version": "SN01",
            },
            {
                "device_id": "1",
                "friendly_name": "WDC WD10EZEX-00WN4A0",
                "media_type": "HDD",
                "bus_type": "SATA",
                "health_status": "Warning",
                "spindle_speed": 7200,
                "size": 1 * TIB,
                "firmware_version": "01.01A01",
            },
        ],
        "disk_drives": [
            {
                "index": 0,
                "model": "ST16000NM000D-3PC101",
                "size": 16 * TIB,
                "pnp_device_id": r"SCSI\DISK&VEN_ATA&PROD_ST16000NM000D-3PC101\4&1",
                "interface_type": "IDE",
                "media_type": "Fixed hard disk media",
                "status": "OK",
                "firmware_revision": "SN01",
                "partitions": 2,
                "volumes": [
                    {
                        "drive_type": 3,
                        "device_id": "F:",
                        "volume_name": "",
                        "file_system": "NTFS",
                        "size": 16 * TIB,
                        "free_space": 12 * TIB,
                    },
                    {
                        "drive_type": 3,
                        "device_id": "G:",
                        "volume_name": "Game",
                        "file_system": "NTFS",
                        "size": 0,  # phân vùng chưa định dạng -> bỏ qua
                        "free_space": 0,
                    },
                    {
                        "drive_type": 5,  # ổ đĩa quang -> bỏ qua
                        "device_id": "H:",
                        "volume_name": "DVD",
                        "file_system": "CDFS",
                        "size": 4 * GIB,
                        "free_space": 0,
                    },
                ],
            },
            {
                "index": 1,
                "model": "WDC WD10EZEX-00WN4A0",
                "size": 1 * TIB,
                "pnp_device_id": r"IDE\DISK_WDC_WD10EZEX-00WN4A0\4&2",
                "interface_type": "IDE",
                "media_type": "Fixed hard disk media",
                "status": "OK",
                "firmware_revision": "01.01A01",
                "partitions": 1,
                "volumes": [
                    {
                        "drive_type": 3,
                        "device_id": "d:",
                        "volume_name": "Data",
                        "file_system": "NTFS",
                        "size": 1 * TIB,
                        "free_space": 256 * GIB,
                    }
                ],
            },
            {
                "index": 4,
                "model": "",
                "size": 512110190592,
                "pnp_device_id": r"SCSI\DISK&VEN_NVME&PROD_LEXAR_SSD_NM620\5&3",
                "interface_type": "SCSI",
                "media_type": "",
                "status": "OK",
                "firmware_revision": "",
                "partitions": 1,
                "volumes": [
                    {
                        "drive_type": 3,
                        "device_id": "C:",
                        "volume_name": "OS",
                        "file_system": "NTFS",
                        "size": 512110190592,
                        "free_space": 118111600640,
                    }
                ],
            },
        ],
        "logical_disks": [],
        "os": {
            "caption": "Microsoft Windows 10 Pro",
            "version": "10.0.22631",
            "build_number": "22631",
            "os_architecture": "64-bit",
            "install_date": "2024-10-30T09:00:00",
            "last_boot_up_time": "2026-12-20T10:55:00",
            "system_drive": "C:",
            "windows_directory": r"C:\Windows",
            "total_visible_memory_kb": 16777216,
            "free_physical_memory_kb": 8388608,
        },
        "windows": {
            "product_name": "Windows 10 Pro",
            "display_version": "23H2",
            "release_id": "23H2",
            "current_build_number": "22631",
            "ubr": 3155,
            "edition_id": "Professional",
            "installation_type": "Client",
            "registered_owner": "ADMIN",
        },
    }


SMI_ENTRY = {
    "name": "NVIDIA GeForce GTX 1660",
    "memory_bytes": 6 * GIB,
    "driver_version": "560.94",
}


# ===========================================================================
# Định dạng
# ===========================================================================
class TestFormatting(unittest.TestCase):
    def test_bytes_auto(self) -> None:
        self.assertEqual(fmt_bytes_auto(0), UNKNOWN)
        self.assertEqual(fmt_bytes_auto(None), UNKNOWN)
        self.assertEqual(fmt_bytes_auto(4096), "4096 B")
        self.assertEqual(fmt_bytes_auto(512 * 1024 ** 2), "512 MB")
        self.assertEqual(fmt_bytes_auto(int(476.9 * GIB)), "476.9 GB")
        self.assertEqual(fmt_bytes_auto(16 * TIB), "16.00 TB")
        self.assertEqual(fmt_bytes_auto(5 * TIB + 512 * GIB), "5.50 TB")

    def test_mem(self) -> None:
        self.assertEqual(fmt_mem(16 * GIB), "16 GB")
        self.assertEqual(fmt_mem(int(15.9 * GIB)), "15.9 GB")
        self.assertEqual(fmt_mem(6 * GIB), "6 GB")
        self.assertEqual(fmt_mem(512 * 1024 ** 2), "512 MB")
        self.assertEqual(fmt_mem(0), UNKNOWN)

    def test_speed_cache_ghz(self) -> None:
        self.assertEqual(fmt_speed(3593), "3593 MHz")
        self.assertEqual(fmt_speed(0), UNKNOWN)
        self.assertEqual(fmt_speed(None), UNKNOWN)
        self.assertEqual(fmt_ghz(3593), "3.59 GHz")
        self.assertEqual(fmt_ghz(0), UNKNOWN)
        self.assertEqual(fmt_cache(512), "512 KB")
        self.assertEqual(fmt_cache(1536), "1.5 MB")
        self.assertEqual(fmt_cache(2048), "2 MB")
        self.assertEqual(fmt_cache(16384), "16 MB")
        self.assertEqual(fmt_cache(None), UNKNOWN)

    def test_percent_bool_nz(self) -> None:
        self.assertEqual(fmt_percent(76.84), "76.8%")
        self.assertEqual(fmt_percent("x"), UNKNOWN)
        self.assertEqual(fmt_bool(True), "Có")
        self.assertEqual(fmt_bool(False), "Không")
        self.assertEqual(fmt_bool(None), UNKNOWN)

    def test_dates(self) -> None:
        self.assertEqual(fmt_date("2020-01-07"), "07/01/2020")
        self.assertEqual(fmt_date("2020-01-07T00:00:00"), "07/01/2020")
        self.assertEqual(fmt_date(None), UNKNOWN)
        self.assertEqual(fmt_date("not-a-date"), "not-a-date")
        self.assertEqual(fmt_datetime("2026-12-22T07:17:01"), "22/12/2026 07:17:01")
        self.assertEqual(fmt_datetime(None), UNKNOWN)

    def test_os_name_and_driver_text(self) -> None:
        self.assertEqual(
            os_full_name({"name": "Windows 10 Pro", "display_version": "22H2"}),
            "Windows 10 Pro 22H2",
        )
        self.assertEqual(os_full_name({"name": "Windows 10 Pro"}), "Windows 10 Pro")
        self.assertEqual(
            gpu_driver_text({"driver_version": "32.0.15.6094", "vendor_driver_version": "560.94", "vendor": "NVIDIA"}),
            "32.0.15.6094 (NVIDIA 560.94)",
        )
        self.assertEqual(gpu_driver_text({"driver_version": None, "vendor_driver_version": None}), UNKNOWN)


# ===========================================================================
# Chuẩn hoá dữ liệu
# ===========================================================================
class TestNormalizers(unittest.TestCase):
    def test_cpu(self) -> None:
        raw = make_raw()
        cpu = _normalize_cpu(raw, raw["cpus"][0])
        self.assertEqual(cpu["manufacturer"], "AMD")
        self.assertEqual(cpu["architecture"], "x64 (64-bit)")
        self.assertEqual(cpu["cores"], 4)
        self.assertEqual(cpu["threads"], 8)
        self.assertEqual(cpu["base_clock_mhz"], 3593)
        self.assertEqual(cpu["max_clock_mhz"], 3593)
        self.assertEqual(cpu["current_clock_mhz"], 3593)
        self.assertEqual(cpu["l2_cache_kb"], 2048)
        self.assertEqual(cpu["l3_cache_kb"], 16384)
        self.assertEqual(cpu["socket"], "AM4")
        self.assertIs(cpu["virtualization"], True)
        self.assertIs(cpu["slat"], True)
        self.assertEqual(cpu["processor_id"], "178BFBFF00870F10")

    def test_intel_cpu_manufacturer(self) -> None:
        raw = {"computer": {"number_of_processors": 1}}
        cpu = _normalize_cpu(raw, {
            "name": "Intel(R) Core(TM) i5-12400F",
            "manufacturer": "GenuineIntel",
            "architecture": 9,
            "number_of_cores": 6,
            "number_of_logical_processors": 12,
            "max_clock_speed": 2500,
            "virtualization_firmware_enabled": "False",
        })
        self.assertEqual(cpu["manufacturer"], "Intel")
        self.assertIs(cpu["virtualization"], False)
        self.assertIsNone(cpu["slat"])
        self.assertIsNone(cpu["current_clock_mhz"])

    def test_infer_ram_type(self) -> None:
        self.assertEqual(_infer_ram_type(26, 0, None, 0), "DDR4")
        self.assertEqual(_infer_ram_type(34, 0, None, 0), "DDR5")
        self.assertEqual(_infer_ram_type(24, 0, None, 0), "DDR3")
        self.assertEqual(_infer_ram_type(0, 0, "DDR5 4800", 0), "DDR5")
        self.assertEqual(_infer_ram_type(2, 0, "DDR4 3200", 0), "DDR4")
        self.assertEqual(_infer_ram_type(2, 0, None, 1200), "DDR4")
        self.assertEqual(_infer_ram_type(2, 0, None, 1350), "DDR3")
        self.assertEqual(_infer_ram_type(2, 0, None, 1100), "DDR5")
        self.assertIsNone(_infer_ram_type(2, 0, None, 0))
        # Mã 1 (Other) không được dùng làm loại RAM.
        self.assertIsNone(_infer_ram_type(1, 1, None, 0))

    def test_memory(self) -> None:
        raw = make_raw()
        mem = _normalize_memory(raw)
        self.assertEqual(mem["total_bytes"], 16 * GIB)
        self.assertEqual(mem["slots_total"], 2)
        self.assertEqual(mem["slots_used"], 2)
        self.assertEqual(mem["slots_free"], 0)
        self.assertEqual(mem["max_capacity_bytes"], 128 * GIB)
        self.assertEqual(mem["ecc"], "None")
        self.assertEqual(mem["ram_type"], "DDR4")
        self.assertEqual(mem["configured_speed_mhz"], 2666)
        self.assertEqual(mem["rated_speed_mhz"], 3000)
        self.assertEqual([m["slot"] for m in mem["modules"]], ["DIMM_A1", "DIMM_B1"])

        first, second = mem["modules"]
        self.assertIsNone(first["manufacturer"])  # "Unknown" -> None
        self.assertEqual(first["part_number"], "DDR4 3000")
        self.assertEqual(first["memory_type"], "DDR4")
        self.assertEqual(first["form_factor_label"], "DIMM (desktop)")
        self.assertEqual(first["voltage_v"], 1.2)
        self.assertEqual(first["configured_speed_mhz"], 2666)
        self.assertEqual(first["speed_mhz"], 2666)
        self.assertEqual(first["design_speed_mhz"], 3000)  # Bus theo Part Number "DDR4 3000"
        self.assertEqual(first["design_speed_source"], "part_number")
        self.assertIn("3000", first["design_speed_note"])
        self.assertEqual(second["manufacturer"], "Samsung")
        self.assertEqual(second["part_number"], "M378A1K43CB2-CTD")
        self.assertEqual(second["configured_speed_mhz"], 2666)
        self.assertEqual(second["speed_mhz"], 3000)
        self.assertEqual(second["design_speed_mhz"], 3000)  # Không có số bus trong PN -> dùng WMI Speed
        self.assertEqual(second["design_speed_source"], "wmi")
        self.assertIsNone(second["design_speed_note"])
        self.assertEqual(second["bank"], "BANK 1")

    def test_infer_part_number_speed_mhz(self) -> None:
        self.assertEqual(infer_part_number_speed_mhz("DDR4 3000"), 3000)
        self.assertEqual(infer_part_number_speed_mhz("DDR4-3200"), 3200)
        self.assertEqual(infer_part_number_speed_mhz("DDR5 5600"), 5600)
        self.assertEqual(infer_part_number_speed_mhz("PC4-24000"), 3000)
        self.assertEqual(infer_part_number_speed_mhz("PC3-12800"), 1600)
        self.assertEqual(infer_part_number_speed_mhz("F4-3600C18D-16GTZN"), 3600)
        self.assertEqual(infer_part_number_speed_mhz("CMK16GX4M2D3600C18"), 3600)
        self.assertEqual(infer_part_number_speed_mhz("DDR4 2667"), 2666)
        self.assertIsNone(infer_part_number_speed_mhz("M378A1K43CB2-CTD"))
        self.assertIsNone(infer_part_number_speed_mhz(None))
        self.assertIsNone(infer_part_number_speed_mhz(""))

    def test_memory_with_empty_slot(self) -> None:
        raw = make_raw()
        raw["memory_modules"] = raw["memory_modules"][:1]
        raw["memory_arrays"] = [{"memory_devices": 4, "max_capacity_ex": 134217728, "memory_error_correction": 3}]
        mem = _normalize_memory(raw)
        self.assertEqual(mem["slots_total"], 4)
        self.assertEqual(mem["slots_used"], 1)
        self.assertEqual(mem["slots_free"], 3)
        self.assertEqual(mem["total_bytes"], 8 * GIB)

    def test_memory_without_modules_does_not_claim_slots(self) -> None:
        raw = make_raw()
        raw["memory_modules"] = []
        mem = _normalize_memory(raw)
        self.assertEqual(mem["modules"], [])
        self.assertIsNone(mem["slots_total"])
        self.assertEqual(mem["slots_used"], 0)
        self.assertEqual(mem["slots_free"], 0)
        self.assertIsNone(mem["ram_type"])
        # Không có module nào thì lấy tổng RAM từ computer.
        self.assertEqual(mem["total_bytes"], 16 * GIB)

    def test_memory_slots_total_never_less_than_modules(self) -> None:
        raw = make_raw()
        raw["memory_arrays"] = [{"memory_devices": 1, "max_capacity_ex": 134217728, "memory_error_correction": 3}]
        mem = _normalize_memory(raw)
        self.assertEqual(mem["slots_total"], 2)
        self.assertEqual(mem["slots_free"], 0)

    def test_gpu_type_labels(self) -> None:
        cases = [
            (("NVIDIA GeForce RTX 4070", "NVIDIA", "10DE"), "discrete"),
            (("NVIDIA GeForce GTX 1660", None, None), "discrete"),
            (("Intel(R) UHD Graphics 630", "Intel", "8086"), "integrated"),
            (("Intel(R) Iris(R) Xe Graphics", "Intel", "8086"), "integrated"),
            (("Intel(R) Arc(TM) A770 Graphics", "Intel", "8086"), "discrete"),
            (("AMD Radeon RX 6600", "AMD", "1002"), "discrete"),
            (("AMD Radeon(TM) Graphics", "AMD", "1002"), "integrated"),
            (("Microsoft Basic Display Adapter", "Microsoft", "1414"), "basic"),
            (("VMware SVGA 3D", "VMware", "15AD"), "virtual"),
        ]
        for args, expected in cases:
            with self.subTest(args=args):
                self.assertEqual(_gpu_type_label(*args)[0], expected)

    def test_gpus_with_registry_and_nvidia_smi(self) -> None:
        raw = make_raw()
        with mock.patch.object(collector, "_nvidia_smi_info", return_value=[SMI_ENTRY]):
            gpus = _normalize_gpus(raw)
        self.assertEqual([g["name"] for g in gpus], ["NVIDIA GeForce GTX 1660", "Intel(R) UHD Graphics 630"])
        nv, igpu = gpus
        self.assertEqual(nv["type"], "discrete")
        self.assertEqual(nv["type_label"], "Card rời")
        self.assertEqual(nv["vendor"], "NVIDIA")
        self.assertEqual(nv["vram_bytes"], 6 * GIB)
        self.assertEqual(nv["vram_source"], "nvidia-smi")
        self.assertEqual(nv["vendor_driver_version"], "560.94")
        self.assertEqual(nv["driver_version"], "32.0.15.6094")
        self.assertEqual(nv["driver_date"], "2024-08-14")
        self.assertEqual(nv["resolution"], "1920 × 1080 @ 60 Hz")
        self.assertEqual(igpu["type"], "integrated")
        self.assertEqual(igpu["type_label"], "Card onboard (iGPU)")
        self.assertEqual(igpu["vendor"], "Intel")
        self.assertEqual(igpu["vram_source"], "wmi")
        self.assertIsNone(igpu["resolution"])
        self.assertIsNone(igpu["vendor_driver_version"])

    def test_gpu_registry_used_without_nvidia_smi(self) -> None:
        raw = make_raw()
        with mock.patch.object(collector, "_nvidia_smi_info", return_value=[]):
            gpus = _normalize_gpus(raw)
        nv = gpus[0]
        self.assertEqual(nv["vram_bytes"], 6 * GIB)
        self.assertEqual(nv["vram_source"], "registry")
        self.assertIsNone(nv["vendor_driver_version"])

    def test_gpu_wmi_capped_4gb(self) -> None:
        raw = make_raw()
        raw["gpu_registry"] = []
        with mock.patch.object(collector, "_nvidia_smi_info", return_value=[]):
            gpus = _normalize_gpus(raw)
        nv = gpus[0]
        self.assertEqual(nv["vram_bytes"], 4293918720)
        self.assertEqual(nv["vram_source"], "wmi_capped")

    def test_storage(self) -> None:
        raw = make_raw()
        st = _normalize_storage(raw)
        self.assertEqual(st["disk_count"], 3)
        self.assertEqual(st["ssd_count"], 1)
        self.assertEqual(st["hdd_count"], 2)
        self.assertEqual(st["nvme_count"], 1)
        self.assertEqual(st["total_disk_bytes"], 512110190592 + 16 * TIB + 1 * TIB)

        # Ổ chứa C: phải được xếp đầu tiên.
        first, second, third = st["disks"]
        self.assertEqual(first["index"], 4)
        self.assertEqual(first["model"], "Lexar SSD NM620 512GB")  # lấy từ friendly_name
        self.assertEqual(first["media_type"], "SSD")
        self.assertEqual(first["bus_type"], "NVMe")
        self.assertEqual(first["interface_label"], "NVMe (PCIe)")
        self.assertEqual(first["health_label"], "Tốt")
        self.assertIsNone(first["spindle_speed_rpm"])
        self.assertEqual(first["firmware"], "SN10660")
        self.assertEqual([v["letter"] for v in first["volumes"]], ["C:"])
        self.assertEqual(first["volumes"][0]["label"], "OS")

        self.assertEqual(second["index"], 0)
        self.assertEqual(second["model"], "ST16000NM000D-3PC101")
        self.assertEqual(second["media_type"], "HDD")
        self.assertEqual(second["interface_label"], "SATA")
        self.assertEqual(second["spindle_speed_rpm"], 7200)
        # G: (size 0) và H: (ổ quang) bị loại.
        self.assertEqual([v["letter"] for v in second["volumes"]], ["F:"])
        self.assertIsNone(second["volumes"][0]["label"])

        self.assertEqual(third["index"], 1)
        self.assertEqual(third["health_label"], "Cảnh báo")
        self.assertEqual([v["letter"] for v in third["volumes"]], ["D:"])
        self.assertEqual(third["volumes"][0]["used_percent"], 75.0)

        self.assertEqual(st["orphan_volumes"], [])
        self.assertEqual(st["volumes_total_bytes"], 512110190592 + 16 * TIB + 1 * TIB)
        self.assertEqual(st["volumes_free_bytes"], 118111600640 + 12 * TIB + 256 * GIB)

    def test_storage_orphan_volumes_fallback(self) -> None:
        raw = make_raw()
        raw["disk_drives"] = []
        raw["physical_disks"] = []
        raw["logical_disks"] = [
            {"device_id": "C:", "drive_type": 3, "volume_name": "Windows", "file_system": "NTFS", "size": 100 * GIB, "free_space": 40 * GIB},
            {"device_id": "D:", "drive_type": 5, "volume_name": "DVD", "file_system": "CDFS", "size": 4 * GIB, "free_space": 0},
        ]
        st = _normalize_storage(raw)
        self.assertEqual(st["disks"], [])
        self.assertEqual([v["letter"] for v in st["orphan_volumes"]], ["C:"])
        self.assertEqual(st["orphan_volumes"][0]["used_percent"], 60.0)
        self.assertEqual(st["volumes_total_bytes"], 100 * GIB)
        self.assertEqual(st["volumes_free_bytes"], 40 * GIB)
        self.assertEqual(st["total_disk_bytes"], 100 * GIB)

    def test_os_windows_11_detection_from_build(self) -> None:
        raw = make_raw()
        os_info = _normalize_os(raw, NOW)
        # Registry vẫn ghi "Windows 10" nhưng build 22631 >= 22000 -> Windows 11.
        self.assertEqual(os_info["name"], "Windows 11 Pro")
        self.assertEqual(os_info["display_version"], "23H2")
        self.assertEqual(os_info["build_number"], "22631")
        self.assertEqual(os_info["ubr"], 3155)
        self.assertEqual(os_info["build_full"], "22631.3155")
        self.assertEqual(os_info["architecture"], "64-bit")
        self.assertEqual(os_info["uptime_seconds"], 2 * 86400 + 3 * 3600 + 5 * 60)
        self.assertEqual(os_info["uptime_text"], "2 ngày 3 giờ 5 phút")
        self.assertEqual(os_info["edition_id"], "Professional")
        self.assertEqual(os_info["system_drive"], "C:")

    def test_os_windows_10_not_renamed(self) -> None:
        raw = make_raw()
        raw["windows"].update({"product_name": "Windows 10 Pro", "current_build_number": "19045", "ubr": 4291, "display_version": "22H2"})
        raw["os"].update({"caption": "Microsoft Windows 10 Pro", "build_number": "19045", "last_boot_up_time": "2026-12-22T07:17:01"})
        os_info = _normalize_os(raw, NOW)
        self.assertEqual(os_info["name"], "Windows 10 Pro")
        self.assertEqual(os_info["build_full"], "19045.4291")
        self.assertEqual(os_info["uptime_text"], "6 giờ 42 phút")

    def test_mainboard(self) -> None:
        raw = make_raw()
        board = _normalize_mainboard(raw, NOW)
        self.assertEqual(board["manufacturer"], "ASUSTeK COMPUTER INC.")
        self.assertEqual(board["product"], "PRIME A320M-K")
        self.assertEqual(board["version"], "Rev X.0x")
        self.assertEqual(board["bios_vendor"], "American Megatrends Inc.")
        self.assertEqual(board["bios_version"], "5409")
        self.assertEqual(board["bios_date"], "2020-01-07")
        self.assertEqual(board["bios_age_text"], "6 năm 11 tháng")
        self.assertEqual(board["smbios_version"], "3.1")
        # Giá trị OEM chung chung bị loại bỏ.
        self.assertIsNone(board["system_manufacturer"])
        self.assertIsNone(board["system_model"])
        self.assertEqual(board["pc_system_type"], "Máy để bàn (Desktop)")
        self.assertEqual(board["domain"], "WORKGROUP")

    def test_duration_vn(self) -> None:
        self.assertEqual(_format_duration_vn(datetime(2026, 12, 1), datetime(2026, 12, 22)), "21 ngày")
        self.assertEqual(_format_duration_vn(datetime(2026, 12, 22), datetime(2026, 12, 22)), "trong tháng này")
        self.assertEqual(_format_duration_vn(datetime(2027, 1, 1), datetime(2026, 12, 22)), "0 tháng")
        self.assertEqual(_format_duration_vn(datetime(2024, 10, 30), datetime(2026, 12, 22)), "2 năm 1 tháng")
        self.assertEqual(_format_duration_vn(datetime(2025, 1, 15), datetime(2026, 1, 10)), "11 tháng")


# ===========================================================================
# Luồng collect_hardware_info (mock PowerShell)
# ===========================================================================
class TestCollectEndToEnd(unittest.TestCase):
    def _collect(self, raw: dict | None = None, smi: list | None = None) -> dict:
        raw = raw if raw is not None else make_raw()
        with mock.patch.object(collector, "_run_powershell_collector", return_value=raw), \
                mock.patch.object(collector, "_nvidia_smi_info", return_value=smi if smi is not None else [SMI_ENTRY]):
            return collect_hardware_info()

    def test_structure_and_multi_socket(self) -> None:
        data = self._collect()
        self.assertEqual(set(data.keys()), {"meta", "system", "cpu", "mainboard", "memory", "gpus", "storage", "os"})
        meta = data["meta"]
        self.assertEqual(meta["source"], "powershell")
        self.assertEqual(meta["app"], "GetInfo")
        self.assertEqual(meta["warnings"], [])
        self.assertIsNotNone(meta["scan_seconds"])
        self.assertTrue(meta["scanned_at"])
        self.assertTrue(meta["hostname"])

        cpu = data["cpu"]
        # 2 socket trong dữ liệu thô -> gộp nhân/luồng/cache và thêm tiền tố "2 ×".
        self.assertTrue(cpu["name"].startswith("2 × AMD Ryzen 3 3100"))
        self.assertEqual(cpu["cores"], 8)
        self.assertEqual(cpu["threads"], 16)
        self.assertEqual(cpu["processors"], 2)
        self.assertEqual(cpu["l2_cache_kb"], 4096)
        self.assertEqual(cpu["l3_cache_kb"], 32768)

        self.assertEqual(data["system"]["hostname"], meta["hostname"])
        self.assertTrue(data["system"]["is_custom_build"])
        self.assertEqual(data["system"]["pc_system_type"], "Máy để bàn (Desktop)")

    def test_errors_become_warnings(self) -> None:
        raw = make_raw()
        raw["errors"] = ["Win32_PhysicalMemory: Access denied"]
        data = self._collect(raw)
        self.assertTrue(any("Win32_PhysicalMemory" in w for w in data["meta"]["warnings"]))

    def test_missing_sections_produce_warnings(self) -> None:
        raw = make_raw()
        raw["cpus"] = []
        raw["memory_modules"] = []
        raw["video_controllers"] = []
        raw["gpu_registry"] = []
        raw["disk_drives"] = []
        raw["physical_disks"] = []
        raw["logical_disks"] = []
        data = self._collect(raw, smi=[])
        warnings = " | ".join(data["meta"]["warnings"])
        self.assertIn("CPU", warnings)
        self.assertIn("RAM", warnings)
        self.assertIn("card đồ họa", warnings)
        self.assertIn("ổ cứng", warnings)
        self.assertEqual(data["gpus"], [])
        self.assertEqual(data["storage"]["disks"], [])
        self.assertEqual(data["storage"]["disk_count"], 0)
        # CPU vẫn có dữ liệu dự phòng thay vì None.
        self.assertTrue(data["cpu"]["name"])
        self.assertEqual(data["cpu"]["processors"], 1)

    def test_fallback_when_powershell_fails(self) -> None:
        with mock.patch.object(collector, "_run_powershell_collector", side_effect=RuntimeError("PowerShell bị chặn")):
            data = collect_hardware_info()
        self.assertEqual(data["meta"]["source"], "fallback")
        self.assertTrue(any("PowerShell" in w for w in data["meta"]["warnings"]))
        for key in ("meta", "system", "cpu", "mainboard", "memory", "gpus", "storage", "os"):
            self.assertIn(key, data)
        self.assertTrue(data["cpu"]["name"])
        self.assertTrue(data["os"]["name"])
        # Báo cáo vẫn xuất được khi ở chế độ dự phòng.
        report = format_report(data)
        self.assertIn("Dự phòng", report)
        json.loads(format_json(data))

    def test_collector_script_exists(self) -> None:
        self.assertTrue(collector._script_path().exists())


# ===========================================================================
# Báo cáo TXT / JSON
# ===========================================================================
class TestReport(unittest.TestCase):
    def setUp(self) -> None:
        raw = make_raw()
        with mock.patch.object(collector, "_run_powershell_collector", return_value=raw), \
                mock.patch.object(collector, "_nvidia_smi_info", return_value=[SMI_ENTRY]):
            self.data = collect_hardware_info()

    def test_report_sections_and_values(self) -> None:
        text = format_report(self.data)
        for heading in ("THÔNG TIN CẤU HÌNH MÁY TÍNH", "CPU", "MAINBOARD & BIOS", "RAM", "GPU / CARD ĐỒ HỌA (2)", "LƯU TRỮ", "HỆ ĐIỀU HÀNH", "THÔNG TIN MÁY"):
            self.assertIn(heading, text)
        self.assertIn("PRIME A320M-K", text)
        self.assertIn("BIOS: 5409", text)
        self.assertIn("07/01/2020 (cách đây 6 năm 11 tháng)", text)
        self.assertIn("16 GB", text)
        self.assertIn("DIMM_A1", text)
        self.assertIn("Samsung", text)
        self.assertIn("M378A1K43CB2-CTD", text)
        self.assertIn("NVIDIA GeForce GTX 1660", text)
        self.assertIn("6 GB", text)
        self.assertIn("560.94", text)
        self.assertIn("Card onboard (iGPU)", text)
        self.assertIn("Lexar SSD NM620 512GB", text)
        self.assertIn("NVMe (PCIe)", text)
        self.assertIn("Phân vùng C:", text)
        self.assertIn("Windows 11 Pro 23H2", text)
        self.assertIn("22631.3155", text)
        self.assertIn("Khe DIMM_A1: 8 GB", text)
        self.assertIn("MaxClockSpeed", text)  # ghi chú về xung nhịp Boost
        self.assertTrue(text.endswith("\n"))

    def test_report_handles_missing_data(self) -> None:
        minimal = {
            "meta": {}, "system": {}, "cpu": {},
            "mainboard": {}, "memory": {}, "gpus": [], "storage": {}, "os": {},
        }
        text = format_report(minimal)
        self.assertIn("Không có dữ liệu card đồ họa", text)
        self.assertIn("Không có dữ liệu ổ cứng vật lý", text)
        json.loads(format_json(minimal))

    def test_report_scope_warning(self) -> None:
        data = copy.deepcopy(self.data)
        data["meta"]["warnings"] = ["Cảnh báo thử nghiệm"]
        self.assertIn("LƯU Ý KHI QUÉT", format_report(data))
        self.assertIn("• Cảnh báo thử nghiệm", format_report(data))

    def test_json_export_roundtrip(self) -> None:
        payload = format_json(self.data)
        parsed = json.loads(payload)
        self.assertEqual(parsed["meta"]["hostname"], self.data["meta"]["hostname"])
        self.assertEqual(parsed["cpu"]["cores"], self.data["cpu"]["cores"])
        self.assertEqual(len(parsed["storage"]["disks"]), 3)
        # Đảm bảo giữ nguyên tiếng Việt, không escape unicode.
        self.assertIn("Card rời", payload)

    def test_query_helpers(self) -> None:
        self.assertEqual(system_volume(self.data)["letter"], "C:")
        self.assertEqual(system_disk(self.data)["index"], 4)
        self.assertEqual(primary_gpu(self.data)["name"], "NVIDIA GeForce GTX 1660")
        self.assertEqual([v["letter"] for v in all_volumes(self.data)], ["C:", "D:", "F:"])
        self.assertEqual(primary_gpu({"gpus": []}), None)


if __name__ == "__main__":
    unittest.main(verbosity=2)
