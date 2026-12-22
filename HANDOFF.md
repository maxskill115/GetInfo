# HANDOFF — GetInfo / Hardware Inspector

> Tài liệu bàn giao phiên làm việc. Ngày lập: 22/12/2026.
> Đọc file này trước khi tiếp tục phát triển dự án.

## 1. Tóm tắt phiên làm việc

- **Mục tiêu:** xây dựng ứng dụng desktop Windows bằng Python để quét và hiển thị thông tin phần cứng chi tiết (phục vụ nâng cấp / định giá máy), giao diện tối hiện đại, quét luồng nền, có Copy tất cả, xuất TXT/JSON.
- **Kết quả:** hoàn thiện end-to-end, chạy thật trên máy hiện tại, đã kiểm thử và đóng gói EXE.
- **Tái cấu trúc cuối phiên (theo yêu cầu):** toàn bộ mã nguồn gom vào `src\`, bản build để riêng trong `release\`, tài liệu ở gốc.

```text
G:\GetInfo
├─ README.md          # Hướng dẫn sử dụng đầy đủ (tiếng Việt, ảnh chụp giao diện)
├─ HANDOFF.md         # Tài liệu bàn giao này
├─ src\               # MÃ NGUỒN (code, test, script chạy/build, assets)
└─ release\GetInfo\   # BẢN BUILD (GetInfo.exe + _internal\, ~110.7 MB)
```

- **Không còn task dang dở bắt buộc.** Mọi hạng mục trong yêu cầu ban đầu đã hoàn thành.
- Ứng dụng hiện chạy ổn định ở cả 3 cách: `python main.py` (trong `src\`), `src\run.bat`, và `release\GetInfo\GetInfo.exe` (không cần Python).

## 2. Trạng thái hiện tại

| Hạng mục | Trạng thái | Ghi chú |
| --- | --- | --- |
| Thu thập dữ liệu PowerShell (CIM/WMI + registry) | ✅ Xong | `src\getinfo\collector.ps1`, `errors: []` trên máy thật |
| Chuẩn hoá dữ liệu + fallback psutil/registry | ✅ Xong | `src\getinfo\collector.py` |
| Giao diện 7 trang (PySide6, dark navy) | ✅ Xong | `src\getinfo\pages.py`, `widgets.py`, `theme.py` |
| Quét luồng nền (QThread), không treo UI | ✅ Xong | `src\getinfo\main_window.py` (`ScanWorker`) |
| Copy tất cả / Xuất TXT / Xuất JSON | ✅ Xong | Clipboard, UTF-8 BOM cho TXT, UTF-8 cho JSON |
| Trạng thái loading / lỗi / quét lại thất bại | ✅ Xong | `LoadingPage`, toast, giữ dữ liệu cũ khi refresh lỗi |
| Responsive 4 thẻ thống kê (4 cột → 2×2) | ✅ Xong | `TilesRow`, ngưỡng `MIN_WIDTH_FOUR_COLUMNS = 920` |
| Icon ứng dụng + ảnh chụp giao diện | ✅ Xong | `src\assets\getinfo.ico`, `src\assets\screenshots\*.png` |
| README tiếng Việt | ✅ Xong | `README.md` (đã cập nhật theo cấu trúc `src\` / `release\`) |
| Kiểm thử logic | ✅ Xong | `src\tests\test_getinfo.py` — 33/33 test đạt |
| Đóng gói EXE | ✅ Xong | `src\build_exe.bat` → `release\GetInfo\GetInfo.exe`, đã chạy thử thật |
| Handoff | ✅ File này | `HANDOFF.md` |

## 3. Cấu trúc thư mục

```text
G:\GetInfo
├─ README.md
├─ HANDOFF.md
├─ src\
│  ├─ main.py                  # Entry point: QApplication, Fusion, font Segoe UI 10, icon, QSS
│  ├─ requirements.txt         # PySide6>=6.6, psutil>=5.9
│  ├─ run.bat                  # Tìm python/pythonw hoặc py/pyw; tự pip install nếu thiếu; mở app
│  ├─ build_exe.bat            # PyInstaller, build tạm trong src\build rồi tự xoá, xuất ra ..\release
│  ├─ .gitignore
│  ├─ assets\
│  │  ├─ getinfo.ico           # 16→256 px, vẽ từ paint_logo() của theme.py
│  │  └─ screenshots\          # overview/cpu/mainboard/ram/gpu/storage/os.png (1380 px)
│  ├─ getinfo\
│  │  ├─ __init__.py           # __version__ = "1.0.0"
│  │  ├─ collector.ps1         # Script PowerShell: CIM/WMI + registry, xuất JSON
│  │  ├─ collector.py          # Gọi PowerShell (ẩn cửa sổ, timeout 60 s), chuẩn hoá, fallback, nvidia-smi
│  │  ├─ formatter.py          # fmt_*; format_report() TXT; format_json(); helper truy vấn
│  │  ├─ theme.py              # Palette, QSS, icon SVG, logo painter, make_app_icon()
│  │  ├─ widgets.py            # Card, Badge, StatTile, TilesRow, UsageBar, SummaryCard, LoadingPage, Toast…
│  │  ├─ pages.py              # 7 trang: overview, cpu, mainboard, ram, gpu, storage, os
│  │  └─ main_window.py        # Sidebar, header 4 nút, shortcuts, QThread, copy/export, toast, status
│  └─ tests\
│     └─ test_getinfo.py       # 33 unittest (logic thuần, không cần GUI, không cần PowerShell thật)
└─ release\
   └─ GetInfo\
      ├─ GetInfo.exe           # 1.87 MB, PE x64, --windowed
      └─ _internal\            # Python 3.12 runtime, PySide6 (Qt 6.9), psutil, shiboken6,
                               # ucrtbase.dll, VCRUNTIME140*.dll, getinfo\collector.ps1
```

> ⚠️ **Không tách** `GetInfo.exe` khỏi `_internal\`. Khi mang sang máy khác phải chép nguyên thư mục `release\GetInfo\`.

## 4. Cách chạy / build / kiểm thử

**Chạy bản build (không cần Python):**

```powershell
G:\GetInfo\release\GetInfo\GetInfo.exe
```

**Chạy từ nguồn:**

```powershell
cd G:\GetInfo\src
python -m pip install -r requirements.txt   # lần đầu
python main.py
# hoặc nhấp đúp src\run.bat (tự cài thiếu, mở bằng pythonw)
```

**Chạy nhanh phần thu thập không GUI:**

```powershell
cd G:\GetInfo\src
python -X utf8 -m getinfo.collector
```

**Kiểm thử:**

```powershell
cd G:\GetInfo\src
python -X utf8 -m unittest discover -s tests -v
python -X utf8 -m compileall -q main.py getinfo tests
```

**Build lại EXE:**

```powershell
cd G:\GetInfo\src
.\build_exe.bat
# Kết quả: G:\GetInfo\release\GetInfo\GetInfo.exe (tự xoá src\build sau khi build)
```

> Lưu ý quan trọng khi build: `build_exe.bat` dùng `--specpath "build"` nên `--icon` và `--add-data` **bắt buộc là đường dẫn tuyệt đối** (`%CD%\...`). Nếu dùng đường dẫn tương đối, PyInstaller sẽ tìm theo thư mục `build\` và báo `Unable to find 'G:\GetInfo\src\build\getinfo\collector.ps1'` (đã từng gặp và đã sửa).

## 5. Kiến trúc & luồng dữ liệu

```text
main.py
  └─ MainWindow (main_window.py)
       ├─ QThread + ScanWorker ──► collect_hardware_info(progress)   [collector.py]
       │                               ├─ powershell.exe -NoProfile -ExecutionPolicy Bypass
       │                               │    -File collector.ps1  (CREATE_NO_WINDOW, timeout 60 s)
       │                               │    → JSON thô: computer, product, baseboard, bios, cpus,
       │                               │      memory_modules, memory_arrays, video_controllers,
       │                               │      gpu_registry, physical_disks, disk_drives,
       │                               │      logical_disks, os, windows, errors
       │                               ├─ _nvidia_smi_info()  (tuỳ chọn) → VRAM/driver hãng
       │                               ├─ psutil / registry / platform  (bổ sung + fallback)
       │                               └─ Chuẩn hoá → dict schema cố định
       ├─ 7 trang (pages.py) nhận cùng dict dữ liệu; rebuild khi có dữ liệu mới
       ├─ formatter.py: format_report() cho clipboard/TXT, format_json() cho JSON
       └─ theme.py: QSS + icon SVG (QSvgRenderer) + logo (QPainter)
```

### Schema dữ liệu chuẩn hoá (các khóa chính)

- `meta`: `app, app_version, source ("powershell" | "fallback"), scanned_at, scan_seconds, collector_seconds, hostname, username, warnings[]`
- `system`: `hostname, username, manufacturer, model, is_custom_build, pc_system_type, domain`
- `cpu`: `name, manufacturer, architecture, description, cores, threads, base_clock_mhz, max_clock_mhz, current_clock_mhz, l2_cache_kb, l3_cache_kb, socket, virtualization, slat, processor_id, version, processors`
- `mainboard`: `manufacturer, product, version, bios_vendor, bios_version, bios_version_raw, bios_date, bios_age_text, bios_age_years, system_manufacturer, system_model, pc_system_type, smbios_version, bios_name, domain`
- `memory`: `total_bytes, slots_total, slots_used, slots_free, max_capacity_bytes, ecc, ram_type, configured_speed_mhz, rated_speed_mhz, modules[{slot, bank, capacity_bytes, capacity_gb, manufacturer, part_number, speed_mhz, configured_speed_mhz, memory_type, form_factor, form_factor_label, voltage_v, data_width}], usage{total_bytes, available_bytes, used_bytes, percent}`
- `gpus[]`: `name, vendor, vendor_raw, type ("discrete"|"integrated"|"virtual"|"basic"), type_label, vram_bytes, vram_gb, vram_source ("nvidia-smi"|"registry"|"wmi_capped"|"wmi"), driver_version, driver_date, vendor_driver_version, status, resolution, video_processor, pnp_device_id`
- `storage`: `disks[{index, model, size_bytes, media_type, bus_type, interface_label, health, health_label, firmware, spindle_speed_rpm, partitions_reported, volumes[{letter, label, filesystem, size_bytes, free_bytes, used_bytes, used_percent}]}], total_disk_bytes, volumes_total_bytes, volumes_used_bytes, volumes_free_bytes, disk_count, ssd_count, hdd_count, nvme_count, orphan_volumes[]`
- `os`: `name, display_version, build_number, ubr, build_full, architecture, install_date, last_boot, uptime_seconds, uptime_text, edition_id, system_drive, windows_directory, installation_type`

### Quyết định thiết kế quan trọng (giữ nguyên khi sửa tiếp)

1. **PySide6 + QSS tự viết** (không dùng qdarktheme…), palette dark navy, accent cyan/blue, font Segoe UI.
2. **Nguồn dữ liệu chính là PowerShell CIM/WMI + registry**, không phụ thuộc gói Python ngoài `psutil`. Nếu PowerShell lỗi → fallback + `warnings[]` (UI hiện banner hổ phách; báo cáo ghi nguồn “Dự phòng”).
3. **VRAM:** `Win32_VideoController.AdapterRAM` bị cắt 32-bit (~4 GB). Thứ tự ưu tiên: `nvidia-smi` → registry `HardwareInformation.qwMemorySize` → WMI (đánh dấu `wmi_capped` + cảnh báo).
4. **Xung nhịp CPU:** chỉ hiển thị trung thực `MaxClockSpeed`/`CurrentClockSpeed` từ WMI, kèm ghi chú Boost thực tế có thể cao hơn; không bịa số Boost.
5. **RAM:** `slots_total = None` nếu không có module nào (không đoán số khe); khe trống chỉ vẽ khi biết tổng số khe; phân biệt tốc độ danh định (`Speed`) và tốc độ đang chạy (`ConfiguredClockSpeed`).
6. **Lưu trữ:** gộp `Win32_DiskDrive` + `Get-PhysicalDisk` + phân vùng qua WMI associations; bỏ ổ quang, phân vùng chưa định dạng/không có ký tự ổ; ổ chứa `C:` xếp đầu; phân vùng không gắn được ổ vật lý → `orphan_volumes`.
7. **Quyền riêng tư:** không đọc/không hiển thị/không xuất serial phần cứng, Windows Product Key. Chỉ có hostname + username.
8. **Luồng nền:** `ScanWorker` trong `QThread`; UI chỉ cập nhật qua signal. Đóng cửa sổ chờ thread tối đa ~8 s. Quét lại thất bại → giữ dữ liệu cũ + toast lỗi; quét lần đầu thất bại → màn hình lỗi có nút “Thử lại”.
9. **Bố cục:** `TilesRow` tự chuyển 4 cột → 2×2 khi bề rộng nội dung < 920 px. Các label không nhận focus (`NoFocus`) để điều hướng trang không làm trang tự cuộn; đổi trang reset thanh cuộn về đầu.
10. **Định dạng số:** GB/TB theo quy ước Windows (1 TB = 1024 GB, `fmt_bytes_auto`); RAM/VRAM dùng `fmt_mem`.
11. **TXT xuất UTF-8 có BOM** (mở tốt bằng Notepad), JSON `ensure_ascii=False`.
12. **Icon/app icon** vẽ bằng code (`paint_logo`, `make_app_icon`) — không cần file ảnh lúc chạy; `assets\getinfo.ico` chỉ dùng cho EXE.

## 6. Việc đã làm trong phiên (theo thứ tự)

1. Khảo sát máy, cài/chọn PySide6, thiết kế UI dark navy, viết `collector.ps1` + `collector.py` + `formatter.py`.
2. Viết `theme.py`, `widgets.py`, `pages.py`, `main_window.py`, `main.py`; kiểm thử thực tế trên máy (kết quả bên dưới).
3. Sửa các lỗi phát hiện khi chạy thật:
   - Giao diện IDE→“IDE / SATA (WMI)”; `slots_total = None` khi không có module; gộp nhiều socket CPU (`2 × ...`, cộng dồn nhân/luồng/cache).
   - Tối ưu hiển thị thẻ thống kê (nhãn ngắn hơn: “Dung lượng”, “Đã dùng”, “Tốc độ chạy”), thêm `TilesRow` responsive.
   - Thiết kế lại `LoadingPage` (card 600 px, label wrap + `heightForWidth`, nút “Thử lại”, hint); thêm `Toast.dismiss()`; xử lý refresh lỗi giữ dữ liệu cũ / lỗi lần đầu reset header + trang về Tổng quan.
   - Sửa focus/scroll: label `NoFocus`, reset scrollbar khi đổi trang.
   - Làm sạch `paint_logo` (bỏ biến thừa).
4. Sinh icon `assets\getinfo.ico` (16–256 px) từ logo Qt + Pillow.
5. Viết bộ test `tests\test_getinfo.py` (33 test) — tất cả đạt; sửa 2 assertion sai trong lúc viết test.
6. Viết `README.md`, `run.bat`, `build_exe.bat`, `.gitignore`; chụp 7 ảnh giao diện vào `assets\screenshots\`.
7. Build EXE bằng PyInstaller, chạy thử thật thành công; dọn `build\`, `.spec`.
8. Sửa nhỏ cuối: dùng NBSP cho “ECC: Không hỗ trợ” trên thẻ Loại RAM để không gãy dòng giữa cụm.
9. **Tái cấu trúc theo yêu cầu:** gom mã nguồn vào `src\`, chuyển bản build sang `release\GetInfo\`, cập nhật `build_exe.bat` (`--distpath ..\release --workpath build --specpath build`, đường dẫn tuyệt đối cho `--icon`/`--add-data`, tự xoá `src\build`), cập nhật `README.md` (đường dẫn ảnh, lệnh `cd src`, cây thư mục, mục “Bản build chạy được trên máy nào?”).
10. Build lại từ `src\build_exe.bat` và chạy thử `release\GetInfo\GetInfo.exe` + `src\run.bat` + unit tests sau tái cấu trúc.

## 7. Kết quả kiểm thử (bằng chứng)

Máy kiểm thử thật: `DESKTOP-HC6R7OO` — AMD Ryzen 3 3100 (4C/8T, 3593 MHz, AM4), ASUS PRIME A320M-K (BIOS 5409, 2020-01-07), 16 GB DDR4 2666 (2×8 GB: Samsung `M378A1K43CB2-CTD` + A-DATA `DDR4 3000`, 2/2 khe), NVIDIA GeForce GTX 1660 6 GB (driver WMI 32.0.15.6094 / hãng 560.94), 5 ổ ~32.30 TB (1 SSD NVMe Lexar NM620 512 GB + 4 HDD, dùng 87.9%), Windows 10 Pro 22H2 build 19045.4291 x64.

| Kiểm thử | Kết quả |
| --- | --- |
| Quét thật (`collect_hardware_info`) | `source: powershell`, `warnings: []`, ~3.0–4.2 s (EXE: 3.04 s và 4.24 s) |
| Unit test (`unittest discover -s tests`) | **33/33 OK** (chạy từ `src\`, sau tái cấu trúc) |
| `compileall` | exit 0 |
| UI chức năng (script tạm `getinfo_ui_test.py`) | 0 lỗi: quét đầu, clipboard (3920 ký tự, đủ mục), 4 SummaryCard, click card → trang RAM, refresh 4.15 s với 35 vòng event loop (không treo), nút bị disable khi quét, nav vẫn bật, TXT có BOM, JSON hợp lệ. *Chạy ở bản trước khi thêm NBSP; sau đó đã chạy lại các test khác.* |
| UI biên (script tạm `getinfo_synthetic_ui.py`) | RAM 1/4 khe + thẻ “Khe trống”, GPU 4 GB WMI + cảnh báo, iGPU, chỉ phân vùng mồ côi, rỗng GPU/ổ/RAM + cảnh báo, lỗi dài ở 1380 px và 1120×680 — tất cả hiển thị đúng, không cắt chữ |
| Trạng thái loading / lỗi / refresh lỗi (`getinfo_states_test.py`) | Đạt (ảnh trong `…\Temp\opencode\states\`) |
| `src\build_exe.bat` | exit 0 → `release\GetInfo\GetInfo.exe` + `_internal\getinfo\collector.ps1`; không sót `src\build` hay `.spec` |
| `release\GetInfo\GetInfo.exe` | Khởi động sống, quét thành công “Nguồn: WMI / PowerShell” (xem `…\Temp\opencode\exe_screen3.png`), taskkill sạch |
| `src\run.bat` | Mở `pythonw G:\GetInfo\src\main.py`, cửa sổ “GetInfo - Thông tin phần cứng máy tính - GetInfo” |

Ảnh chụp giao diện thật (7 trang) nằm trong `src\assets\screenshots\`.

## 8. Bản build & tính di động

- `release\GetInfo\` ~**110.7 MB**, `GetInfo.exe` 1.87 MB (PE **x64**, `--windowed`), phần còn lại trong `_internal\`.
- Đã đóng gói sẵn: `python312.dll`, `python3.dll`, `ucrtbase.dll`, `VCRUNTIME140.dll`, `VCRUNTIME140_1.dll`, PySide6/Qt 6.9, shiboken6, psutil, `_internal\getinfo\collector.ps1`.
- **Máy đích không cần cài Python / thư viện.** Chạy được trên **Windows 10 (1809+) / Windows 11 64-bit (x64)**. Không chạy trên Windows 7/8/8.1, Windows 32-bit, Linux, macOS. Windows 11 ARM64: có thể chạy qua giả lập x64 (chưa kiểm thử).
- **Phải copy nguyên thư mục `release\GetInfo\`** (cả `_internal\`), không copy lẻ EXE.
- EXE chưa ký số → máy khác có thể bị SmartScreen (“More info → Run anyway”) hoặc antivirus cảnh báo nhầm (đặc trưng PyInstaller).
- Cần PowerShell 5.1 (có sẵn trên Win10/11) để có đủ dữ liệu; nếu bị chặn → tự fallback. `nvidia-smi` chỉ là tuỳ chọn (có khi cài driver NVIDIA). Không cần quyền Admin cho hầu hết thông tin.

## 9. Giới hạn đã biết

1. **Boost CPU:** WMI không có trường Boost; chỉ có `MaxClockSpeed`/`CurrentClockSpeed` (Ryzen 3 3100 hiển thị tối đa 3593 MHz dù Boost hãng 3.9 GHz). Có ghi chú rõ trong UI/báo cáo.
2. **VRAM:** chỉ chính xác khi có `nvidia-smi` hoặc registry; nếu chỉ có WMI → ~4 GB + cảnh báo. iGPU báo dung lượng theo driver (dùng chung RAM).
3. **Tổng số khe RAM:** phụ thuộc `Win32_PhysicalMemoryArray.MemoryDevices`; firmware không báo → “Chưa rõ tổng số khe hỗ trợ”.
4. **Tốc độ RAM:** hiển thị cả tốc độ danh định và đang chạy (có thể thấp hơn do giới hạn CPU/bo mạch).
5. **Sức khỏe ổ:** lấy từ `Get-PhysicalDisk.HealthStatus`; ổ USB/ảo có thể “Không xác định”.
6. **Windows 11:** nhận diện theo build ≥ 22000 (registry có thể vẫn ghi “Windows 10”).
7. **Bỏ qua:** ổ quang, phân vùng chưa định dạng, phân vùng không có ký tự ổ. Không hiển thị serial / product key.
8. **Fallback:** khi PowerShell lỗi chỉ có thông tin cơ bản (psutil/registry/platform), có banner cảnh báo.
9. **PyInstaller + `--specpath`:** `--icon`/`--add-data` phải là đường dẫn tuyệt đối (đã xử lý trong `build_exe.bat`).
10. **Môi trường build:** EXE gắn với kiến trúc Python dùng để build (hiện là x64). Muốn bản ARM64 phải build trên Python ARM64.

## 10. Việc còn lại / đề xuất (không bắt buộc)

- [ ] Chạy thử EXE trên máy sạch (VM Windows 11 x64) để xác nhận SmartScreen, quyền, PowerShell và tiếng Việt.
- [ ] Ký số EXE (code signing) nếu muốn phân phối rộng, tránh cảnh báo SmartScreen/AV.
- [ ] (Tuỳ chọn) Đóng gói installer (Inno Setup / NSIS) hoặc bản onefile — hiện tại là onedir.
- [ ] (Tuỳ chọn) Bổ sung đo Boost CPU thật (đọc MSR) hoặc nhiệt độ — ngoài phạm vi WMI.
- [ ] (Tuỳ chọn) Đưa các script test UI tạm vào repo (hiện nằm ở thư mục temp, xem mục 11) và thêm CI chạy `unittest`.

## 11. Môi trường & ghi chú kỹ thuật khi tiếp tục

- **Máy dev:** Windows, Python **3.12.6** tại `C:\Python312`; PowerShell 5.1; PySide6 **6.9.1**; psutil **7.1.0**; Pillow **12.2.0**; PyInstaller **6.15.0**. Không phải git repo.
- **Console mặc định cp1252** → luôn chạy `python -X utf8 …` và đặt `$env:PYTHONIOENCODING='utf-8'` khi cần in tiếng Việt; đọc/ghi file bằng `encoding="utf-8"` (TXT báo cáo có BOM).
- **Test GUI:** đặt `QT_QPA_PLATFORM='windows'` và dùng cửa sổ kích thước thật (~1380×844; tối thiểu 1120×680). `offscreen` từng gây hành vi scroll/focus sai lệch. Khi chụp ảnh bằng `QWidget.grab()`, lưu ý tỉ lệ DPI (ảnh có thể 1725×1055 với scale 125%).
- **Batch `pause`:** khi chạy `run.bat` / `build_exe.bat` từ shell tự động, dùng `cmd /c "… < nul"` để không bị treo; `run.bat` mở app nền bằng `start "" pythonw …` nên phải tự tìm & `Stop-Process` tiến trình `pythonw` sau khi test.
- **PyInstaller trên máy này** in thêm dòng “pygame 2.6.1 …” khi khởi động (do môi trường Python cài sẵn pygame) — vô hại, không phải dependency của app. `python -m PyInstaller` có thể trả exit code khác 0 trong PowerShell khi piped qua `Select-Object` dù build thành công; kiểm tra sự tồn tại của `release\GetInfo\GetInfo.exe` và chuỗi “Build complete!”.
- **Test script & ảnh tạm** (không thuộc dự án, nằm ở `C:\Users\ADMIN\AppData\Local\Temp\opencode\`):
  - `getinfo_ui_test.py` — test chức năng UI + clipboard + export + refresh (dùng `mw.QFileDialog = FakeDialog` để giả hộp thoại lưu; biến `state` dùng dict thay vì biến local).
  - `getinfo_states_test.py` — ảnh loading/error/refresh-failed/narrow → `states\`.
  - `getinfo_shot.py` — ảnh 7 trang ở 1380 px → `shots\`.
  - `getinfo_synthetic_ui.py` — dữ liệu mô phỏng (dùng `make_raw()` trong `tests\test_getinfo.py`) cho các trường hợp biên → `synthetic\`.
  - `exe_screen*.png` — ảnh chụp màn hình khi test EXE.
- **Cạm bẫy đã gặp & cách xử lý:** xem mục 6 (NBSP trên thẻ RAM; `LoadingPage` wrap cần `heightForWidth`; label `NoFocus` + reset scrollbar; `--specpath` cần đường dẫn tuyệt đối; `run.bat` ưu tiên `python`/`pythonw` rồi mới tới `py -3`/`pyw -3`).
- **Không có tiến trình nền nào của app còn sót** sau phiên (đã kiểm tra `pythonw`, `GetInfo`).

## 12. Liên hệ nhanh các file hay sửa

| Cần sửa gì | File |
| --- | --- |
| Thêm/bớt trường dữ liệu thu thập | `src\getinfo\collector.ps1` + `src\getinfo\collector.py` |
| Đổi nội dung báo cáo TXT/JSON | `src\getinfo\formatter.py` |
| Đổi giao diện trang | `src\getinfo\pages.py` (+ `widgets.py` nếu thêm component) |
| Đổi màu/font/QSS/icon | `src\getinfo\theme.py` |
| Đổi luồng quét, nút, phím tắt, export | `src\getinfo\main_window.py` |
| Thêm test | `src\tests\test_getinfo.py` |
| Đổi cách đóng gói | `src\build_exe.bat` |
| Tài liệu người dùng | `README.md` |
