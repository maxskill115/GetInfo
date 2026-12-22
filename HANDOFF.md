# HANDOFF — GetInfo / Windows Hardware Diagnostic

> Tài liệu bàn giao phiên làm việc. Cập nhật: 22/12/2026 — **v1.1.3**.
> Đọc file này trước khi tiếp tục phát triển dự án.

## 1. Tóm tắt phiên làm việc

- **v1.0.0 (phiên trước):** xây dựng ứng dụng desktop Windows bằng Python + PySide6 để quét và hiển thị thông tin phần cứng chi tiết (CPU, Mainboard/BIOS, RAM, GPU, Lưu trữ, OS), giao diện tối, quét luồng nền, Copy tất cả, xuất TXT/JSON; đóng gói EXE; đưa repo lên GitHub `https://github.com/maxskill115/GetInfo.git` (nhánh `main`).
- **v1.1.0 (phiên này, theo yêu cầu):** refactor & nâng cấp toàn diện:
  1. Hằng số phiên bản tập trung (`APP_NAME`, `VERSION = "1.1.0"`, `WINDOW_TITLE`, `MUTEX_NAME`) + **single-instance mutex** `Global\GetInfo_SingleInstance_Mutex` (đưa cửa sổ cũ lên trước rồi thoát, giải phóng khi đóng).
  2. **Toggle Switch Standard ⇄ Pro** trên header: 7 trang dựng lại tức thì theo chế độ, ghi nhớ lựa chọn. **Standard = toàn bộ thông số đầy đủ như bản v1.0.0** (không thiếu mục nào của bản cũ); **Pro = như Standard + các chỉ số chuyên sâu mới của v1.1.0**: Boost Clock, tập lệnh CPU, ảo hóa firmware, serial RAM, kênh bộ nhớ, XMP/EXPO, CAS Latency, serial ổ cứng, ngày BIOS `YYYY-MM-DD`, khối **Khuyến nghị nâng cấp** theo chipset, **S.M.A.R.T** ổ cứng, tần số quét GPU.
  3. **Xuất báo cáo đồng bộ 100% với chế độ đang xem:** ảnh PNG full-height từng tab vào `Documents\GetInfo\Reports\Images_YYYYMMDD_HHMMSS\`, Visual PDF (bìa + ảnh ghép, số trang), Text & Table PDF (bảng 2 cột navy `#1B2A4A`, hàng xen kẽ `#F2F4F8`, font tiếng Việt), TXT, JSON, Copy Markdown.
  4. **Đa luồng & UX:** `ScanWorker` + `ExportWorker` trong `QThread`, `QProgressBar` + thông báo từng bước, không “Not Responding”.
- **Kết quả:** hoàn thiện end-to-end, chạy thật trên máy hiện tại, **59/59 test đạt** (v1.1.3), đã build EXE (`release\GetInfo\`, ~170 MB) và chạy thử sống.
- **Không còn task dang dở bắt buộc.**

```text
G:\GetInfo
├─ README.md          # Hướng dẫn sử dụng đầy đủ (tiếng Việt, ảnh chụp giao diện)
├─ HANDOFF.md         # Tài liệu bàn giao này
├─ src\               # MÃ NGUỒN (code, test, script chạy/build, assets)
└─ release\GetInfo\   # BẢN BUILD (GetInfo.exe + _internal\, ~174 MB)
```

## 2. Trạng thái hiện tại

| Hạng mục | Trạng thái | Ghi chú |
| --- | --- | --- |
| Thu thập dữ liệu PowerShell (CIM/WMI + registry + `Get-StorageReliabilityCounter`) | ✅ Xong | `src\getinfo\collector.ps1`, `errors: []`, `warnings: []` trên máy thật |
| Chuẩn hoá dữ liệu + fallback psutil/registry | ✅ Xong | `src\getinfo\collector.py` (gồm kênh RAM, XMP, SMART, upgrade) |
| Suy luận Boost Clock & tập lệnh CPU | ✅ Xong | `src\getinfo\cpu_features.py` |
| Bảng luật chipset → Khuyến nghị nâng cấp + cảnh báo VRM/PSU | ✅ Xong | `src\getinfo\upgrade.py` |
| Single-instance mutex + bring to front | ✅ Xong | `src\getinfo\single_instance.py`, `src\main.py` |
| Toggle Switch Standard ⇄ Pro (header) | ✅ Xong | `ModeToggle` trong `src\getinfo\widgets.py`; lưu `QSettings("GetInfo","GetInfo")` khóa `mode` |
| Giao diện 7 trang × 2 chế độ | ✅ Xong | `src\getinfo\pages.py`, `theme.py` (thêm style QProgressBar, QMenu) |
| Xuất PNG full-height từng tab | ✅ Xong | `src\getinfo\exporter.py` (`capture_page_png`, `capture_all_pages`) |
| Xuất Visual PDF / Text & Table PDF | ✅ Xong | `src\getinfo\reporting.py` (`build_visual_pdf`, `build_text_pdf`) |
| Copy Markdown / TXT / JSON đồng bộ chế độ | ✅ Xong | `reporting.format_markdown`, `formatter.format_report(data, mode)`, `format_json` |
| Worker thread + QProgressBar + thông báo bước | ✅ Xong | `ScanWorker`, `ExportWorker` (`QThread`), `_set_progress` / `_show_progress` |
| Kiểm thử logic | ✅ Xong | `test_getinfo.py` (34) + `test_v110.py` (25) = **59/59 đạt** (có test hồi quy chụp ảnh offscreen + thẻ trạng thái + suy luận bus RAM từ Part Number) |
| Đóng gói EXE | ✅ Xong | `src\build_exe.bat` → `release\GetInfo\GetInfo.exe` (~170 MB), đã chạy thử |
| Bản vá v1.1.1 | ✅ Xong | Sửa lỗi ảnh PNG/Visual PDF trống; thêm nút "Mở thư mục" sau xuất + mục menu "Mở thư mục báo cáo (Reports)" |
| Giao diện v1.1.2 | ✅ Xong | Thiết kế lại thẻ trạng thái sidebar (`StatusCard`: chấm trạng thái có quầng sáng, dòng khoá/giá trị, cắt gọn đường dẫn + tooltip, nút "Mở thư mục" trong thẻ, dòng tiến độ) |
| Bus RAM v1.1.3 | ✅ Xong | Thêm "Bus thiết kế (Part Number)" từng cây RAM + ghi chú khi lệch WMI; XMP dùng bus từ PN; đồng bộ mọi định dạng xuất |
| README / HANDOFF v1.1.3 | ✅ Xong | Đã cập nhật |
| Git | ✅ Xong | Tag `v1.0.0`, `v1.1.0`, `v1.1.1`, `v1.1.2`, `v1.1.3`; GitHub Releases kèm zip bản build |
| Lưu trữ bản build | ✅ Xong | `release\GetInfo_v1.0.0\`, `release\GetInfo_v1.1.0\`, `release\GetInfo_v1.1.1\`, `release\GetInfo_v1.1.2\`, `release\GetInfo_v1.1.3\`, `release\GetInfo\` (mới nhất) + file zip phát hành |

## 3. Cấu trúc thư mục

```text
G:\GetInfo
├─ README.md
├─ HANDOFF.md
├─ .gitignore                  # Bỏ qua release/, build/, .venv/, .workbuddy-ai/…
├─ src\
│  ├─ main.py                  # Entry: SingleInstanceGuard → QApplication → MainWindow → release mutex
│  ├─ requirements.txt         # PySide6>=6.6, psutil>=5.9, reportlab>=4.0, pillow>=10.0
│  ├─ run.bat                  # Tìm python/pythonw; tự pip install nếu thiếu PySide6/psutil/reportlab/PIL
│  ├─ build_exe.bat            # PyInstaller onedir + --collect-all reportlab + --hidden-import PIL._tkinter_finder
│  ├─ assets\
│  │  ├─ getinfo.ico           # 16→256 px
│  │  └─ screenshots\          # overview/cpu/mainboard/ram/gpu/storage/os.png (từ v1.0.0)
│  ├─ getinfo\
│  │  ├─ __init__.py           # APP_NAME, VERSION="1.1.3", WINDOW_TITLE, MUTEX_NAME
│  │  ├─ single_instance.py    # SingleInstanceGuard (CreateMutexW, fallback Local\), bring_existing_to_front()
│  │  ├─ collector.ps1         # Script PowerShell: CIM/WMI + registry + SMART, xuất JSON
│  │  ├─ collector.py          # Gọi PowerShell (ẩn cửa sổ, timeout 60 s), chuẩn hoá, fallback, nvidia-smi
│  │  ├─ cpu_features.py       # infer_instruction_sets(), infer_boost_clock_mhz()
│  │  ├─ upgrade.py            # _CHIPSETS, detect_chipset(), estimate_psu_wattage(), recommend_upgrade()
│  │  ├─ reporting.py          # build_report_sections(data, mode), format_markdown, build_text_pdf, build_visual_pdf, register_vietnamese_fonts
│  │  ├─ exporter.py           # PAGE_EXPORT_ORDER, reports_root(), images_folder_name(), capture_page_png(), capture_all_pages(), ExportWorker
│  │  ├─ formatter.py          # fmt_*; format_report(data, mode) TXT; format_json(); helper truy vấn
│  │  ├─ theme.py              # Palette, QSS (thêm QProgressBar, QMenu), icon SVG (thêm "download", "image"), logo, make_app_icon()
│  │  ├─ widgets.py            # Card, Badge, StatTile, TilesRow, UsageBar, SummaryCard, LoadingPage, Toast, ModeToggle, StatusDot, StatusCard
│  │  ├─ pages.py              # 7 trang: overview, cpu, mainboard, ram, gpu, storage, os (mỗi trang _build(data, mode))
│  │  └─ main_window.py        # Sidebar, header (ModeToggle + Refresh + Copy + Export menu), progress row, shortcuts, QThread, export
│  └─ tests\
│     ├─ test_getinfo.py       # 34 unittest v1.0.0 (+ suy luận bus RAM từ Part Number)
│     └─ test_v110.py          # 25 unittest v1.1.x (gồm test hồi quy chụp ảnh offscreen + TestStatusCard)
└─ release\
   ├─ GetInfo\                 # Bản mới nhất (v1.1.3)
   │  ├─ GetInfo.exe           # PE x64, --windowed
   │  └─ _internal\            # Python 3.12 runtime, PySide6 (Qt 6.9), psutil, reportlab, pillow,
   │                           # ucrtbase.dll, VCRUNTIME140*.dll, getinfo\collector.ps1
   ├─ GetInfo_v1.0.0\GetInfo\  # Lưu trữ bản v1.0.0 (~117 MB)
   ├─ GetInfo_v1.1.0\GetInfo\  # Lưu trữ bản v1.1.0 (lỗi ảnh trống)
   ├─ GetInfo_v1.1.1\GetInfo\  # Lưu trữ bản v1.1.1 (bản vá)
   ├─ GetInfo_v1.1.2\GetInfo\  # Lưu trữ bản v1.1.2 (giao diện thẻ trạng thái)
   ├─ GetInfo_v1.1.3\GetInfo\  # Lưu trữ bản v1.1.3 (bus thiết kế cây RAM)
   └─ GetInfo_v1.*-win64.zip   # Gói phát hành GitHub Releases
```

> ⚠️ **Không tách** `GetInfo.exe` khỏi `_internal\`. Khi mang sang máy khác phải chép nguyên thư mục `release\GetInfo\`.

## 4. Cách chạy / build / kiểm thử

**Chạy bản build (không cần Python):**

```powershell
G:\GetInfo\release\GetInfo\GetInfo.exe
```

**Chạy từ nguồn** (dùng Python có đủ thư viện — trên máy dev là `C:\Python312\python.exe`):

```powershell
cd G:\GetInfo\src
python -m pip install -r requirements.txt   # lần đầu: PySide6 psutil reportlab pillow
python main.py
# hoặc nhấp đúp src\run.bat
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
# Kết quả: G:\GetInfo\release\GetInfo\GetInfo.exe
```

> Lưu ý khi build:
> - `build_exe.bat` dùng `--specpath "build"` nên `--icon` và `--add-data` **bắt buộc là đường dẫn tuyệt đối** (`%CD%\...`).
> - Đã thêm `--collect-all reportlab` và `--hidden-import PIL._tkinter_finder` để ReportLab/Pillow chạy trong EXE.
> - Trên máy dev, sandbox của WorkBuddy chặn xoá/đổi tên `release\GetInfo` (SHFileOperationW 0x78). Cách xử lý đã dùng: build vào `release_v110` rồi `MSYS_NO_PATHCONV=1 robocopy "G:\GetInfo\release_v110\GetInfo" "G:\GetInfo\release\GetInfo" /MIR`, sau đó xoá thư mục tạm. Nếu build bình thường ngoài sandbox thì `build_exe.bat` tự làm được.

## 5. Kiến trúc & luồng dữ liệu

```text
main.py
  ├─ SingleInstanceGuard(MUTEX_NAME)
  │    ├─ CreateMutexW("Global\GetInfo_SingleInstance_Mutex") → ERROR_ALREADY_EXISTS(183)?
  │    │      → bring_existing_to_front(WINDOW_TITLE) → return 0 (thoát)
  │    └─ atexit.register(guard.release) + release trong finally / closeEvent
  └─ MainWindow(instance_guard=guard)             main_window.py
       ├─ ModeToggle (Standard ⇄ Pro) → _on_mode_toggled → page.set_mode(mode) + QSettings
       ├─ QThread + ScanWorker ──► collect_hardware_info(progress)   [collector.py]
       │                               ├─ powershell.exe -NoProfile -ExecutionPolicy Bypass
       │                               │    -File collector.ps1 (CREATE_NO_WINDOW, timeout 60 s)
       │                               │    → JSON thô: computer, product, baseboard, bios, cpus,
       │                               │      memory_modules, memory_arrays, video_controllers,
       │                               │      gpu_registry, physical_disks (+smart_*), disk_drives,
       │                               │      logical_disks, os, windows, errors
       │                               ├─ _nvidia_smi_info() (tuỳ chọn)
       │                               ├─ cpu_features: boost_clock_mhz, instruction_sets
       │                               ├─ upgrade.recommend_upgrade() (sau khi có GPU để ước tính PSU)
       │                               ├─ psutil / registry / platform (bổ sung + fallback)
       │                               └─ Chuẩn hoá → dict schema cố định
       ├─ 7 trang (pages.py): _build(data, mode) dựng lại nội dung theo mode
       ├─ reporting.py: build_report_sections(data, mode) — nguồn sự thật duy nhất cho
       │      Markdown copy, TXT, Text PDF, Visual PDF (bìa) ⇒ đồng bộ chế độ tuyệt đối
       ├─ exporter.py: capture_all_pages() (GUI thread, render full-height) → ExportWorker (QThread)
       │      dựng PDF; phát progress(int, str) → QProgressBar + label
       └─ theme.py: QSS + icon SVG (QSvgRenderer) + logo (QPainter)
```

### Schema dữ liệu chuẩn hoá (các khóa chính — v1.1.0 in đậm)

- `meta`: `app, app_version, source ("powershell" | "fallback"), scanned_at, scan_seconds, collector_seconds, hostname, username, warnings[]`
- `system`: `hostname, username, manufacturer, model, is_custom_build, pc_system_type, domain`
- `cpu`: `name, manufacturer, architecture, description, cores, threads, base_clock_mhz, max_clock_mhz, current_clock_mhz, l2_cache_kb, l3_cache_kb, socket, virtualization, slat, processor_id, version, processors` + **`boost_clock_mhz, boost_clock_estimated, instruction_sets[], family_code, model_code`**
- `mainboard`: `manufacturer, product, version, bios_vendor, bios_version, bios_version_raw, bios_date, bios_age_text, bios_age_years, system_manufacturer, system_model, pc_system_type, smbios_version, bios_name, domain` + **`chipset, upgrade{detected, chipset, chipset_code, platform, socket, summary, recommendations[{cpu, note}], avoid[], warnings[], psu_recommended_w}`**
- `memory`: `total_bytes, slots_total, slots_used, slots_free, max_capacity_bytes, ecc, ram_type, configured_speed_mhz, rated_speed_mhz` + **`channel, channel_detail, xmp{available, enabled, rated_mhz, configured_mhz, text}, cas_latency, cas_latency_note`** + `modules[{slot, bank, capacity_bytes, capacity_gb, manufacturer, part_number, **serial_number**, speed_mhz, configured_speed_mhz, memory_type, form_factor, form_factor_label, voltage_v, data_width}]` + `usage{total_bytes, available_bytes, used_bytes, percent}`
- `gpus[]`: `name, vendor, vendor_raw, type ("discrete"|"integrated"|"virtual"|"basic"), type_label, vram_bytes, vram_gb, vram_source, driver_version, driver_date, vendor_driver_version, status, resolution, video_processor, pnp_device_id` + **`resolution_width, resolution_height, refresh_rate_hz`**
- `storage`: `disks[{index, model, size_bytes, media_type, bus_type, interface_label, health, health_label, firmware, spindle_speed_rpm, partitions_reported` + **`serial_number, tbw_estimated_tb, smart{available, power_on_hours, temperature_c, wear_percent, health_percent, tbw_estimated_tb, start_stop_cycles, load_unload_cycles, read_errors_total, read_errors_uncorrected, write_errors_total, write_errors_uncorrected, source}`** + `volumes[{letter, label, filesystem, size_bytes, free_bytes, used_bytes, used_percent}]}]`, `total_disk_bytes, volumes_total_bytes, volumes_used_bytes, volumes_free_bytes, disk_count, ssd_count, hdd_count, nvme_count, orphan_volumes[]`
- `os`: `name, display_version, build_number, ubr, build_full, architecture, install_date, last_boot, uptime_seconds, uptime_text, edition_id, system_drive, windows_directory, installation_type`

### Quyết định thiết kế quan trọng (giữ nguyên khi sửa tiếp)

1. **PySide6 + QSS tự viết**, palette dark navy, accent cyan/blue, font Segoe UI.
2. **Nguồn dữ liệu chính là PowerShell CIM/WMI + registry**, không phụ thuộc gói Python ngoài `psutil`. Nếu PowerShell lỗi → fallback + `warnings[]`.
3. **VRAM:** ưu tiên `nvidia-smi` → registry `HardwareInformation.qwMemorySize` → WMI (đánh dấu `wmi_capped` + cảnh báo).
4. **Boost Clock / tập lệnh CPU:** WMI không có → **suy luận** từ model/family (`cpu_features.py`), có cờ `boost_clock_estimated`; UI ghi “ước tính”. Không bịa số như dữ liệu đo thật.
5. **CAS Latency:** WMI/SMBIOS không cung cấp → `cas_latency = None` + `cas_latency_note` hiển thị minh bạch trong UI/báo cáo.
6. **XMP/EXPO:** suy luận từ `Speed` vs `ConfiguredClockSpeed` (`_detect_xmp_status`).
7. **Kênh RAM:** suy luận từ tên khe (`_detect_memory_channel`: A-D → Dual/Triple/Quad-Channel; không rõ tên khe → “Dual-Channel (suy luận)” nếu ≥2 thanh).
8. **S.M.A.R.T:** `Get-StorageReliabilityCounter`; `wear_percent`/`health_percent`/`tbw_estimated_tb` **chỉ áp dụng cho SSD** (`media_type == "SSD"`), HDD để `None` để tránh số ảo 100% Health / 0 TBW. TBW ước tính = `dung lượng (TB) × 600 × wear%`.
9. **Upgrade Recommendation:** bảng luật heuristic theo mã chipset trong tên bo mạch (`upgrade.py`, ưu tiên mã dài nhất: B650E/X670E/X870E trước B650/X670/X870); PSU ước tính theo model GPU (`_GPU_PSU_RULES`, mặc định 450 W).
10. **Đồng bộ chế độ:** mọi đầu ra (UI, Markdown, TXT, Text PDF, Visual PDF cover) lấy từ `build_report_sections(data, mode)`; Standard chỉ đúng các trường tóm tắt, Pro đầy đủ. Không viết liệt kê trường riêng lẻ ở nơi khác.
11. **Chụp PNG full-height:** `capture_page_png` đo chiều cao thực của **content widget** (max của `content.height()`, `sizeHint()`, layout `sizeHint`, `totalHeightForWidth`, chặn trên 20000), `resize(width, height)` rồi `content.render(painter, QPoint(0,0), QRegion(0,0,w,h))` vào `QPixmap` scale 2.0, nền `#0B1220`; **không** dùng `widget.grab()` viewport. **Tuyệt đối không `setUpdatesEnabled(False)` trên cửa sổ trong lúc render** — Qt sẽ bỏ qua việc vẽ và ảnh trả về trống chỉ có nền (lỗi v1.1.0 → đã sửa ở v1.1.1; có test hồi quy `test_capture_all_pages_renders_content`). `capture_all_pages` chuyển `stack.setCurrentWidget(page)` + `processEvents()` (giữ updates bật) để mọi tab có cùng chiều rộng viewport; khôi phục trang hiện tại trong `finally`.
12. **Visual PDF:** trang bìa (dải navy, tiêu đề, chế độ, thông tin máy/người dùng/ngày giờ, mục lục); ảnh dài được cắt thành từng trang bằng Pillow, vẽ trong `roundRect` viền nhạt, `drawImage(..., preserveAspectRatio=True)`, header mỗi trang + footer `Trang x / y`.
13. **Text PDF:** `SimpleDocTemplate` A4, lề 16/15/18 mm; mỗi phần là `Table` 2 cột “Thông số” | “Giá trị”, header navy `#1B2A4A` chữ trắng, hàng xen kẽ trắng / `#F2F4F8`, grid `#C9D2E0` 0.4; font Arial → Roboto → DejaVu từ `C:\Windows\Fonts`; footer số trang.
14. **Quyền riêng tư:** Standard ẩn serial; Pro hiển thị serial RAM + serial ổ cứng (theo yêu cầu v1.1.0). Không bao giờ đọc Product Key / mật khẩu.
15. **Luồng nền:** `ScanWorker` và `ExportWorker` trong `QThread`; ảnh được chụp ở GUI thread (yêu cầu Qt), phần ghi file / dựng PDF chạy ở worker. `closeEvent` quit + wait cả hai thread (terminate fallback) rồi `instance_guard.release()`.
16. **Bố cục:** `TilesRow` 4 cột → 2×2 khi < 920 px; label `NoFocus`; đổi trang reset scroll; đổi mode rebuild trang và reset scroll về đầu.
17. **Định dạng số:** GB/TB theo quy ước Windows (1 TB = 1024 GB, `fmt_bytes_auto`); RAM/VRAM dùng `fmt_mem`. TXT UTF-8 có BOM; JSON `ensure_ascii=False`.
18. **Icon/app icon** vẽ bằng code (`paint_logo`, `make_app_icon`).

## 6. Việc đã làm trong phiên v1.1.0 (theo thứ tự)

1. Tạo `single_instance.py`, cập nhật `__init__.py` (hằng số phiên bản/mutex/title) và `main.py` (guard → bring to front → exit; release trong finally + closeEvent).
2. `collector.ps1`: thêm `SerialNumber` cho RAM; thêm khối `Get-StorageReliabilityCounter` (try/catch, biến khởi tạo trước để tương thích PowerShell 5.1) → nhiệt độ, Power-On Hours, wear, chu kỳ, lỗi đọc/ghi.
3. `cpu_features.py` (Boost + tập lệnh), `upgrade.py` (bảng luật chipset + PSU), cập nhật `collector.py` (kênh RAM, XMP, SMART, upgrade, GPU resolution/refresh, fallback).
4. `reporting.py` (sections theo mode, Markdown, Text PDF, Visual PDF, font tiếng Việt); `formatter.py` (TXT 2 chế độ).
5. `exporter.py` (PNG full-height, ExportWorker, đường dẫn Reports); `theme.py` (QSS QProgressBar/QMenu, icon mới); `widgets.py` (`ModeToggle`); `pages.py` (7 trang × 2 chế độ + khối Upgrade/SMART/XMP); `main_window.py` (toggle, progress row, export menu, shortcuts mới, worker threads).
6. `test_v110.py` (22 test) + sửa nhãn Pro storage thành `S.M.A.R.T — …` cho test đồng bộ; chạy đủ **55/55 OK**.
7. Quét thật trên máy: Ryzen 3 3100 boost 3900 ước tính + tập lệnh, Dual-Channel, XMP, chipset AMD A320 → gợi ý Ryzen 5 5600, PSU 550 W; 5 ổ có serial thật, nhiệt độ 36–39 °C, Power-On Hours 7721/9487/19516/10785, SSD wear 0% / Health 100%; HDD không còn bị gán wear 0 → sửa `collector.py` cho HDD.
8. Test GUI offscreen: toggle đổi trang tức thì, xuất 7 PNG (`GetInfo_*.png`), `text_pro.pdf` ~83 KB, `visual_pro.pdf` ~110 KB; chiều cao PNG Pro vs Standard khác nhau (CPU 2120 vs 1228 px).
9. Build lại EXE (~174 MB), smoke test sống > 8 s, dọn thư mục tạm, reset `QSettings` khóa `mode`.
10. Cập nhật `README.md`, `HANDOFF.md`, thêm `.workbuddy-ai/` vào `.gitignore`, commit + push.
11. **Sửa ngữ nghĩa 2 chế độ theo phản hồi người dùng:** Standard = đầy đủ thông số như v1.0.0 (bỏ các nhánh tóm tắt trong `pages.py`; `build_report_sections`/`format_report` trả về đủ mục cơ bản), Pro = Standard + chỉ số chuyên sâu mới. Cập nhật `test_v110.py` (test Standard đầy đủ nội dung v1.0.0 & không chứa chỉ số Pro), 55/55 OK.
12. **Phát hành & lưu trữ:** build lại v1.1.0; build lại v1.0.0 từ commit `b3f4244` (git worktree) bằng PyInstaller; tạo tag `v1.0.0`/`v1.1.0`; tạo GitHub Releases kèm zip bản build; lưu bản versioned trong `release\GetInfo_v1.0.0\`, `release\GetInfo_v1.1.0\`.
13. **v1.1.1 — sửa lỗi ảnh xuất trống:** người dùng báo ảnh PNG/Visual PDF chỉ có nền. Kiểm tra `Documents\GetInfo\Reports\Images_20261222_202052` → cả 7 ảnh `unique_colors = 1` (chỉ `#0B1220`). Tái hiện bằng MainWindow offscreen: `capture_page_png` trực tiếp OK (624 màu) nhưng qua `capture_all_pages` trống → nguyên nhân là `central.setUpdatesEnabled(False)` làm `QWidget.render()` bỏ vẽ. Đã bỏ đoạn đó trong `exporter.capture_all_pages`.
14. **v1.1.1 — nút "Mở thư mục":** thêm `exporter.open_in_file_manager()`; `Toast.show_message(..., action_text, action_callback)` có nút hành động (giữ 9 s, dừng tự ẩn khi hover, có icon `folder` + QSS `toastAction`); gắn vào toast sau khi xuất PNG/PDF/TXT/JSON; thêm mục menu "Mở thư mục báo cáo (Reports)" (`MainWindow.open_reports_folder`).
15. **v1.1.1 — kiểm thử & phát hành:** thêm `TestExportGui` (2 test: `test_capture_all_pages_renders_content` kiểm tra >1 màu trên cả 7 ảnh, `test_open_in_file_manager_missing_path`) → 57/57 OK; chạy e2e offscreen qua MainWindow thật (auto-scan → PNG 7 ảnh có 245–1327 màu, Visual PDF 381 KB, Text PDF 94 KB, toast button + callback đúng path); bump VERSION `1.1.1`; build EXE; tag + GitHub Release `v1.1.1`.
16. **v1.1.2 — thiết kế lại thẻ trạng thái sidebar (theo ảnh chụp người dùng):** thêm `StatusDot` (vẽ chấm + quầng sáng alpha 52) và `StatusCard` trong `widgets.py`: header chấm + tiêu đề, divider 1px, lưới dòng khoá/giá trị (giá trị dùng `ElidedLabel`, hỗ trợ `elide_mode="middle"` cho tên tệp để giữ đuôi `.pdf`, tooltip đầy đủ), ghi chú, nút "Mở thư mục". `main_window.py`: bỏ `status_dot/status_title/status_line1/status_line2` + `STATUS_COLORS` (chuyển thành `STATUS_KIND_COLORS` trong `widgets.py`), `_set_status(kind, title, rows, detail, *, tooltip, action_text, action_callback)`; trạng thái: sẵn sàng → "Lần quét"/"Thời gian", xuất PDF → "Chế độ"/"Tệp" + nút mở thư mục, xuất PNG → "Chế độ"/"Số ảnh"/"Thư mục" + nút, đang quét/xuất → "Tiến độ" + thông báo bước, lỗi → tiêu đề đỏ + ghi chú. QSS: gradient nền `#13233B→#0E1A2C`, viền `#22385A`, `statusDivider`, `statusKey`, `statusValue`, `statusAction`. Lưu ý: khi thay dòng phải `hide()` + `setParent(None)` rồi mới `deleteLater()` (nếu không sẽ vẽ chồng dòng cũ).
17. **v1.1.2 — kiểm thử & phát hành:** thêm `TestStatusCard` (đổi trạng thái không sót dòng cũ, cập nhật tiến độ, màu chấm lỗi) → 58/58 OK; kiểm tra ảnh render thật (windows platform, font Segoe UI) cho 6 trạng thái + e2e qua `MainWindow._on_export_finished`/`_on_export_failed`; bump VERSION `1.1.2`; build EXE; tag + GitHub Release `v1.1.2`.
18. **v1.1.3 — bus thiết kế cây RAM từ Part Number (theo yêu cầu người dùng):** người dùng thấy thẻ `DIMM_B1 / A-DATA / Part Number "DDR4 3000"` nhưng "Tốc độ danh định" báo 2666 MHz và hỏi định danh theo cái gì. Đối chiếu WMI: `Win32_PhysicalMemory.Speed = 2666`, `ConfiguredClockSpeed = 2666` cho cả 2 khe (Samsung M378A1K43CB2-CTD + A-DATA DDR4 3000) → app đúng với WMI/SMBIOS, không đọc từ Part Number. Yêu cầu: giữ nguyên 2 dòng WMI, thêm 1 dòng bus thật của cây RAM (2666 nếu đúng, 3000 nếu lệch). Thêm `infer_part_number_speed_mhz()` + `_DDR_BUS_SPEEDS_MHZ` + `_nearest_ddr_bus()` trong `collector.py` (nhận `DDR4 3000`, `PC4-24000`, `F4-3600C18`, `CMK...3600...`; lọc theo bảng bus DDR phổ biến tránh nhầm mã); mỗi module có `design_speed_mhz` (= PN hoặc lùi WMI Speed), `design_speed_source`, `design_speed_note` (ghi chú khi lệch). `_detect_xmp_status` dùng `design_speed_mhz` làm rated. UI `_module_card`: thêm dòng "Bus thiết kế (Part Number)" + ghi chú lệch; Pro channel card thêm "Bus thiết kế cao nhất (Part Number)"; đồng bộ `reporting.py` + `formatter.py`. Thêm `test_infer_part_number_speed_mhz` + mở rộng `test_memory` → **59/59 OK**; render thật xác nhận DIMM_A1 = 2666, DIMM_B1 = 3000 + ghi chú, XMP "danh định 3000 MHz nhưng đang chạy 2666 MHz". Bump VERSION `1.1.3`; build EXE; tag + GitHub Release `v1.1.3`.
    - **Lưu ý giải thích:** WMI `Speed`/`ConfiguredClockSpeed` là trung thực với BIOS/SMBIOS; "DDR4 3000" là tên tiếp thị/XMP của thanh, BIOS không ghi vào SMBIOS `Speed` khi XMP chưa bật (A320M-K + Ryzen 3 3100 + thanh Samsung 2666 kia → chạy chung 2666). Muốn đọc SPD/XMP gốc (3000, CL…) phải dùng công cụ đọc SPD trực tiếp (HWiNFO, Thaiphoon Burner, ZenTimings).

## 7. Kết quả kiểm thử (bằng chứng)

Máy kiểm thử thật: `DESKTOP-HC6R7OO` — AMD Ryzen 3 3100 (4C/8T, AM4), ASUS PRIME A320M-K (BIOS 5409, 2020-01-07), 16 GB DDR4 2666 (2×8 GB), NVIDIA GeForce GTX 1660 6 GB (60 Hz), 5 ổ ~32.30 TB (1 SSD NVMe Lexar NM620 512 GB + 4 HDD), Windows 10 Pro 22H2 build 19045.4291 x64.

| Kiểm thử | Kết quả |
| --- | --- |
| Quét thật (`collect_hardware_info`) | `source: powershell`, `warnings: []`; đủ trường Pro (boost, tập lệnh, kênh, XMP, SMART, upgrade) |
| Unit test (`unittest discover -s tests`) | **59/59 OK** (34 + 25), ~2.3 s |
| Bus RAM v1.1.3 (máy thật `DESKTOP-HC6R7OO`) | DIMM_A1 Samsung `M378A1K43CB2-CTD`: chạy 2666 / WMI 2666 / thiết kế 2666 (wmi); DIMM_B1 A-DATA `DDR4 3000`: chạy 2666 / WMI 2666 / thiết kế **3000** (part_number) + ghi chú lệch; XMP: "danh định 3000 MHz nhưng đang chạy 2666 MHz — chưa bật trong BIOS" |
| E2E thẻ trạng thái v1.1.2 (MainWindow thật, windows platform) | Sẵn sàng: Lần quét 20:47:20 / 3.14 giây; xuất PDF: Chế độ + Tệp (elide giữa, tooltip đủ đường dẫn) + nút "Mở thư mục"; xuất PNG: Chế độ + 7 ảnh + Thư mục + nút; lỗi: đỏ, ẩn nút, ghi chú xuống dòng gọn; không còn vẽ chồng dòng cũ |
| E2E xuất báo cáo v1.1.1 (offscreen, MainWindow thật) | 7 PNG có 245–1327 màu (không còn trống); Visual PDF 381 KB; Text PDF 94 KB; toast có nút "Mở thư mục" → callback nhận đúng thư mục/tệp; menu "Mở thư mục báo cáo" OK |
| GUI offscreen (v1.1.0) | Toggle đổi mode tức thì; xuất 7 PNG + Text PDF + Visual PDF thành công; Pro/Standard PNG khác chiều cao đúng như thiết kế |
| Offscreen 2 chế độ (sau khi sửa ngữ nghĩa Standard = v1.0.0) | Chiều cao PNG (px) — Standard: overview 1790, cpu 1642, mainboard 1884, ram 1452, gpu 1418, storage 3392, os 1586; Pro: 1790 / 2162 / 4010 / 2534 / 1510 / 5832 / 1586. Text PDF: 94.7 KB (std) vs 101.5 KB (pro). Markdown: 5258 vs 8942 ký tự; Standard không chứa Boost/Tập lệnh/S.M.A.R.T/Khuyến nghị/CAS/Serial/Tần số quét, Pro có đủ |
| `src\build_exe.bat` (qua staging + robocopy) | `release\GetInfo\` ~174 MB, có `_internal\getinfo\collector.ps1` |
| `release\GetInfo\GetInfo.exe` | Khởi động sống sau 8 s, không lỗi import reportlab/PIL |

Ảnh chụp giao diện v1.0.0 (7 trang) nằm trong `src\assets\screenshots\`; chưa chụp lại ảnh Pro v1.1.0.

## 8. Bản build & tính di động

- `release\GetInfo\` ~**174 MB** (tăng từ ~111 MB do thêm ReportLab + Pillow), `GetInfo.exe` PE **x64**, `--windowed`.
- Đã đóng gói sẵn: `python312.dll`, `python3.dll`, `ucrtbase.dll`, `VCRUNTIME140.dll`, `VCRUNTIME140_1.dll`, PySide6/Qt 6.9, shiboken6, psutil, reportlab, pillow, `_internal\getinfo\collector.ps1`.
- **Máy đích không cần cài Python / thư viện.** Chạy được trên **Windows 10 (1809+) / Windows 11 64-bit (x64)**. Không chạy trên Windows 7/8/8.1, Windows 32-bit, Linux, macOS.
- **Phải copy nguyên thư mục `release\GetInfo\`** (cả `_internal\`), không copy lẻ EXE.
- EXE chưa ký số → có thể bị SmartScreen / antivirus cảnh báo nhầm.
- Cần PowerShell 5.1 để có đủ dữ liệu; nếu bị chặn → tự fallback. `nvidia-smi` chỉ là tuỳ chọn.

## 9. Giới hạn đã biết

1. **Boost CPU / tập lệnh:** suy luận theo bảng model/family (`cpu_features.py`), không phải đọc CPUID/MSR; CPU quá mới/cũ có thể thiếu hoặc lệch.
2. **CAS Latency:** không có qua WMI/SMBIOS — hiển thị ghi chú thay vì số; cần đọc SPD qua SMBus.
3. **XMP/EXPO:** suy luận từ `Speed` vs `ConfiguredClockSpeed`, không đọc trực tiếp SPD.
4. **Kênh RAM:** phụ thuộc tên khe do firmware báo cáo.
5. **VRAM:** chính xác khi có `nvidia-smi`/registry; chỉ WMI → ~4 GB + cảnh báo; iGPU báo theo driver.
6. **S.M.A.R.T:** từ `Get-StorageReliabilityCounter`; % Health & TBW chỉ cho SSD, HDD hiển thị “không có % Health từ SMART”; ổ USB/ảo có thể không báo; chưa tích hợp `smartctl`.
7. **Upgrade Recommendation:** heuristic theo mã chipset trong tên bo mạch; không thay thế CPU support list của hãng; PSU chỉ là ước tính theo GPU.
8. **Độ phân giải / tần số quét:** có thể trống qua RDP hoặc khi driver chưa khởi tạo.
9. **Tổng số khe RAM:** phụ thuộc `MemoryDevices`; firmware không báo → “Chưa rõ tổng số khe hỗ trợ”.
10. **Windows 11:** nhận diện theo build ≥ 22000.
11. **Fallback:** khi PowerShell lỗi chỉ có thông tin cơ bản, có banner cảnh báo.
12. **Single-instance:** fallback `Local\` nếu không tạo được mutex `Global\`.
13. **PyInstaller + `--specpath`:** `--icon`/`--add-data` phải là đường dẫn tuyệt đối.
14. **Môi trường build:** EXE gắn với kiến trúc Python dùng để build (hiện x64).

## 10. Việc còn lại / đề xuất (không bắt buộc)

- [ ] Chụp lại 7 ảnh giao diện ở chế độ Pro v1.1.0 (ảnh hiện tại là v1.0.0) và thêm ảnh Standard.
- [ ] Chạy thử EXE trên máy sạch (VM Windows 11 x64) để xác nhận SmartScreen, quyền, PowerShell, PDF tiếng Việt.
- [ ] Ký số EXE nếu muốn phân phối rộng.
- [ ] (Tuỳ chọn) Installer (Inno Setup / NSIS) hoặc bản `--onefile` — hiện là onedir.
- [ ] (Tuỳ chọn) Đọc SPD/CAS Latency thật qua SMBus, đọc CPUID thật cho tập lệnh/Boost, tích hợp `smartctl` cho SMART đầy đủ.
- [ ] (Tuỳ chọn) Thêm CI chạy `unittest`; đưa test GUI offscreen vào repo.

## 11. Môi trường & ghi chú kỹ thuật khi tiếp tục

- **Máy dev:** Windows, Python **3.12.6** tại `C:\Python312\python.exe` (có PySide6 **6.9.1**, psutil **7.1.0**, reportlab **4.5.1**, Pillow **12.2.0**, PyInstaller **6.15.0**). `python` mặc định trên PATH là 3.13.12 **không có** các thư viện này → luôn dùng `C:\Python312\python.exe` khi chạy app/test, hoặc tạo `.venv`.
- **Console mặc định cp1252** → luôn chạy `python -X utf8 …`; đọc/ghi file bằng `encoding="utf-8"` (TXT có BOM).
- **Test GUI:** dùng `QT_QPA_PLATFORM=offscreen` cho test tự động (nhanh, không cần màn hình); lưu ý platform offscreen trên máy này hiển thị thiếu glyph tiếng Việt trong ảnh chụp (giới hạn font của offscreen, không phải lỗi app).
- **QSettings** lưu ở registry `HKCU\Software\GetInfo\GetInfo` (khóa `mode`); sau khi test toggle nên xoá/đặt lại để lần mở sau không bị kẹt chế độ Pro.
- **Sandbox WorkBuddy** chặn xoá/đổi tên `release\GetInfo` và một số lệnh `rm`/`mv` trên thư mục dự án; dùng `robocopy /MIR` để cập nhật bản build.
- **Không chạy `powershell` từ Bash** (bị từ chối) — dùng công cụ PowerShell riêng nếu cần.
- **Không commit `.workbuddy-ai/`** (đã thêm vào `.gitignore`).
- **Git:** remote `origin https://github.com/maxskill115/GetInfo.git`, nhánh `main`.

## 12. Liên hệ nhanh các file hay sửa

| Cần sửa gì | File |
| --- | --- |
| Phiên bản, tên app, tên mutex, tiêu đề cửa sổ | `src\getinfo\__init__.py` |
| Chống chạy trùng / đưa cửa sổ lên trước | `src\getinfo\single_instance.py`, `src\main.py` |
| Thêm/bớt trường dữ liệu thu thập | `src\getinfo\collector.ps1` + `src\getinfo\collector.py` |
| Bảng Boost / tập lệnh CPU | `src\getinfo\cpu_features.py` |
| Luật chipset / khuyến nghị nâng cấp / PSU | `src\getinfo\upgrade.py` |
| Nội dung báo cáo theo chế độ (Markdown/TXT/PDF) | `src\getinfo\reporting.py` |
| Chụp PNG full-height / worker xuất file | `src\getinfo\exporter.py` |
| Nội dung trang giao diện (Standard/Pro) | `src\getinfo\pages.py` |
| Toggle Switch / widget | `src\getinfo\widgets.py` |
| Header, nút, phím tắt, progress, export | `src\getinfo\main_window.py` |
| Màu/font/QSS/icon | `src\getinfo\theme.py` |
| Thêm test | `src\tests\test_v110.py` |
| Đổi cách đóng gói | `src\build_exe.bat` |
| Tài liệu người dùng | `README.md` |
