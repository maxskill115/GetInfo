# GetInfo v1.1.3 — Windows Hardware Diagnostic

Ứng dụng desktop Windows viết bằng Python + PySide6 giúp **quét và hiển thị thông tin phần cứng chi tiết** của máy tính: CPU, bo mạch chủ & BIOS, RAM theo từng khe cắm, card đồ họa (rời + onboard), ổ cứng & dung lượng từng phân vùng, hệ điều hành. Giao diện tối hiện đại, quét ở luồng nền nên không bao giờ treo, có **2 chế độ hiển thị (Standard / Pro)** chuyển tức thì bằng Toggle Switch, **Copy Markdown** và **xuất báo cáo đồng bộ 100% với chế độ đang xem**: ảnh PNG full-height từng tab, PDF trực quan, PDF văn bản/bảng biểu, TXT, JSON.

![Tổng quan](src/assets/screenshots/overview.png)

> **Chạy nhanh (không cần cài Python):** nhấp đúp `release\GetInfo\GetInfo.exe`.
> Toàn bộ mã nguồn nằm trong `src\`; bản build nằm riêng trong `release\`.

## Có gì mới trong v1.1.3 (bus RAM)

- **Thêm dòng “Bus thiết kế (Part Number)” cho từng cây RAM**: đọc trực tiếp số bus ghi trong Part Number (vd `DDR4 3000` → `3000 MHz`, `PC4-24000` → `3000 MHz`, `F4-3600C18` → `3600 MHz`), lọc theo bảng mức bus DDR phổ biến để tránh nhầm mã số sản phẩm. Nếu Part Number không ghi bus (vd `M378A1K43CB2-CTD`) thì dòng này lùi về WMI `Speed` (vd `2666 MHz`) — nên cây đúng 2666 vẫn hiện 2666, cây đang lệch hiện đúng bus thật của nó.
- **Giải thích khi bus lệch**: nếu bus theo Part Number khác số WMI/BIOS báo, thẻ RAM hiện thêm một dòng ghi chú: *“Part Number gợi ý bus 3000 MHz, nhưng WMI/BIOS báo 2666 MHz — chưa bật XMP/EXPO hoặc bị giới hạn bởi bo mạch / thanh RAM còn lại”*. Hai dòng cũ **Tốc độ đang chạy** và **Tốc độ danh định** vẫn giữ nguyên số WMI trung thực.
- **Trạng thái XMP/EXPO & ô “Bus thiết kế cao nhất (Part Number)” (chế độ Pro)** giờ dùng bus suy từ Part Number, nên báo đúng *“Có hồ sơ XMP/EXPO (danh định 3000 MHz) nhưng đang chạy 2666 MHz — chưa bật trong BIOS”*.
- Dòng mới được đồng bộ sang **Markdown, TXT, Text PDF, Visual PDF** theo đúng chế độ đang xem.

## Có gì mới trong v1.1.2 (giao diện)

- **Thẻ trạng thái sidebar được thiết kế lại** (`StatusCard`): chấm trạng thái có quầng sáng (xanh = sẵn sàng, hổ phách = đang quét/xuất, đỏ = lỗi, xám = chưa quét), tiêu đề in đậm, đường phân cách mảnh, các dòng **khoá / giá trị** thẳng hàng (ví dụ “Lần quét — 20:39:45”, “Thời gian — 0.00 giây”), nền chuyển sắc nhẹ và bo góc 12px.
- **Không còn cảnh đường dẫn dài xuống dòng rối mắt**: tên tệp / thư mục được cắt gọn bằng dấu `…` (tệp PDF cắt giữa để giữ đuôi `.pdf`), di chuột vào để xem đường dẫn đầy đủ trong tooltip.
- **Nút “Mở thư mục” ngay trong thẻ trạng thái** sau khi xuất PNG/PDF, kèm thông tin chế độ báo cáo và số ảnh đã xuất.
- Khi đang quét / đang xuất: thẻ hiển thị dòng “Tiến độ” cập nhật theo phần trăm và thông báo từng bước ở dưới.

## Có gì mới trong v1.1.1 (bản vá)

- **Sửa lỗi xuất ảnh PNG / Visual PDF bị trống** (ảnh chỉ có một màu nền): nguyên nhân do `capture_all_pages` tạm `setUpdatesEnabled(False)` trên cửa sổ để tránh nhấp nháy — Qt bỏ qua việc vẽ nên `QWidget.render()` trả về ảnh trống. Đã bỏ đoạn đó và thêm test hồi quy `test_capture_all_pages_renders_content` (kiểm tra từng ảnh có nhiều hơn 1 màu).
- **Nút “Mở thư mục” ngay khi xuất xong**: toast hoàn tất có nút **Mở thư mục** mở Explorer đúng chỗ (PNG mở thư mục `Images_YYYYMMDD_HHMMSS`; PDF/TXT/JSON mở thư mục và bôi đen tệp vừa xuất). Toast có nút sẽ giữ lâu hơn (9 giây) và tạm dừng tự ẩn khi rê chuột vào.
- **Menu Xuất báo cáo** có thêm mục **“Mở thư mục báo cáo (Reports)”** để mở nhanh `Documents\GetInfo\Reports`.

## Có gì mới trong v1.1.0

- **Chống chạy trùng (single-instance mutex):** dùng `CreateMutexW` với tên `Global\GetInfo_SingleInstance_Mutex`. Nếu mở lần thứ hai, cửa sổ đang chạy được đưa lên trước (`FindWindowW` / `SetForegroundWindow`) và tiến trình mới thoát ngay; mutex được giải phóng an toàn khi đóng ứng dụng.
- **Toggle Switch Standard / Pro** trên thanh Header (cạnh nút Quét lại): toàn bộ 7 trang đổi nội dung tức thì, không cần quét lại; lựa chọn được ghi nhớ giữa các lần mở. **Standard** hiển thị đầy đủ thông số như bản v1.0.0 (CPU, Mainboard/BIOS, từng khe RAM, từng GPU, từng ổ cứng & phân vùng, OS); **Pro** giữ nguyên toàn bộ nội dung đó và bổ sung các chỉ số chuyên sâu mới của v1.1.0.
- **Chỉ số chuyên sâu mới ở chế độ Pro:** Boost Clock & tập lệnh CPU (AVX2, FMA3…), ảo hóa firmware, serial từng thanh RAM, kênh bộ nhớ (Dual/Single-Channel), trạng thái XMP/EXPO, CAS Latency, serial ổ cứng, khối **Khuyến nghị nâng cấp** theo chipset (A320M, B450, B550, H610…), **S.M.A.R.T** ổ cứng (Power-On Hours, TBW ước tính, % Health, nhiệt độ), tần số quét màn hình.
- **Xuất báo cáo đồng bộ chế độ:** PNG full-height từng tab, Visual PDF (bìa + ảnh ghép), Text & Table PDF (bảng 2 cột, font tiếng Việt), TXT, JSON, Copy Markdown — tất cả đọc trực tiếp trạng thái Toggle hiện tại, không thừa không thiếu.
- **Đa luồng & tiến trình:** quét WMI, PowerShell, dựng ảnh, tạo PDF đều chạy trong worker riêng; thanh tiến trình kèm thông báo từng bước (“Đang đọc thông số S.M.A.R.T ổ cứng…”, “Đang khởi tạo PDF văn bản…”).

## Tính năng

Mỗi trang có 2 mức chi tiết. **Standard** = đầy đủ thông số như bản v1.0.0 (gọn nhẹ, không thiếu mục nào của bản cũ); **Pro** = toàn bộ nội dung Standard **cộng thêm** các chỉ số chuyên sâu mới của v1.1.0 để nâng cấp, định giá, kiểm tra máy.

| Trang | Chế độ Cơ bản (Standard) — như v1.0.0 | Chế độ Chuyên sâu (Pro) — thêm chỉ số v1.1.0 |
| --- | --- | --- |
| **Tổng quan** | Hero + 4 thẻ tóm tắt (CPU, RAM, GPU, Lưu trữ) nhấn để mở trang chi tiết; bảng cấu hình tóm tắt; thanh mức sử dụng RAM và ổ hệ thống; cảnh báo nếu có trường dữ liệu không đọc được | Giống Standard |
| **CPU** | Tên đầy đủ, hãng, kiến trúc, mô tả/mã hiệu, nhân / luồng, socket, xung nhịp cơ bản – tối đa (WMI) – hiện tại, L2/L3 cache, số CPU vật lý, ảo hóa (VT-x/AMD-V), SLAT, Processor ID, phiên bản | Thêm: **Xung nhịp Boost** (ước tính theo mã CPU), **tập lệnh hỗ trợ** (SSE4.2, AVX2, FMA3, AVX-512…), **ảo hóa phần cứng trong Firmware** |
| **Mainboard & BIOS** | Hãng, model chính xác, phiên bản bo mạch, loại máy, hãng/model hệ thống, hostname, domain/workgroup, hãng BIOS, phiên bản BIOS, **ngày phát hành BIOS** kèm tuổi BIOS, SMBIOS, tên BIOS, phiên bản đầy đủ | Thêm khối **Khuyến nghị nâng cấp (Upgrade Recommendation)**: nhận diện chipset (A320M, B450, B550, H610, B760, Z790…), socket/nền tảng, CPU gợi ý nâng cấp kèm ghi chú, CPU nên tránh, cảnh báo VRM/tản nhiệt, công suất nguồn (PSU) khuyến nghị |
| **RAM** | Tổng dung lượng, số khe đang cắm / tổng số khe, tốc độ đang chạy & danh định, loại DDR3/DDR4/DDR5/LPDDR…, ECC, dung lượng tối đa; thanh mức sử dụng RAM; **thẻ chi tiết từng khe**: hãng, part number, dung lượng, tốc độ, loại, form factor, điện áp, độ rộng bus; thẻ “Khe trống” | Thêm: khối **Cấu hình kênh bộ nhớ & hồ sơ XMP / EXPO** (Dual/Single-Channel + chi tiết khe, bus thiết kế vs bus đang chạy, **CAS Latency**, trạng thái XMP/EXPO), **Serial Number** từng thanh RAM |
| **Card đồ họa** | Mọi GPU (rời, onboard/iGPU, card ảo, card cơ bản): tên, hãng, loại, **VRAM**, driver WMI + driver hãng (nvidia-smi), ngày driver, trạng thái, độ phân giải hiện tại, bộ xử lý đồ họa, PNP Device ID | Thêm: **tần số quét (Hz)** |
| **Lưu trữ** | Từng ổ vật lý: model, dung lượng, loại **SSD/HDD** (kèm RPM), chuẩn giao tiếp **NVMe (PCIe)/SATA/SAS/USB…**, firmware, sức khỏe, số phân vùng; từng phân vùng có ký tự ổ: nhãn, hệ thống tệp, dung lượng, **còn trống**, % đã dùng, thanh trực quan. Thống kê tổng dung lượng / đã dùng / còn trống | Thêm: **Serial Number** ổ cứng và khối **S.M.A.R.T / Độ tin cậy**: Power-On Hours, TBW ước tính, % Health Status, nhiệt độ (°C), mức mòn (Wear), chu kỳ khởi động/dừng, lỗi đọc/ghi chưa sửa |
| **Hệ điều hành** | Tên đầy đủ (Windows 10/11, Pro/Home/…), phiên bản (22H2/23H2/24H2…), build đầy đủ (`BuildNumber.UBR`), kiến trúc 64-bit, edition, ngày cài đặt, lần khởi động gần nhất, thời gian hoạt động, thư mục Windows, người dùng hiện tại | Giống Standard |

Thao tác & tiện ích:

- **Toggle Standard / Pro**: bấm ngay trên header; mọi tab, nội dung copy và mọi định dạng xuất đổi theo tức thì.
- **Quét lại** (`F5`): quét mới toàn bộ ở luồng nền; giữ nguyên dữ liệu cũ và trang đang xem nếu quét lại thất bại.
- **Copy tất cả** (`Ctrl+Shift+C`): chép báo cáo **Markdown** (tiếng Việt có dấu) vào clipboard, đúng theo chế độ đang xem.
- **Xuất ảnh PNG từng tab** (`Ctrl+Shift+I`): chụp **full scroll height** cả trang (không cắt mất dòng nào) vào `Documents\GetInfo\Reports\Images_YYYYMMDD_HHMMSS\`.
- **Xuất PDF trực quan** (`Ctrl+Shift+P`): ghép ảnh các tab vào một PDF A4 có trang bìa (tên máy, người dùng, ngày giờ, chế độ báo cáo), viền bo thẻ nhẹ, số trang ở footer.
- **Xuất PDF văn bản / bảng biểu** (`Ctrl+Shift+T`): bảng 2 cột “Thông số” | “Giá trị”, header navy `#1B2A4A` chữ trắng, hàng xen kẽ trắng / `#F2F4F8`, font tiếng Việt Unicode, file rất nhẹ.
- **Xuất TXT** (`Ctrl+S`) / **Xuất JSON** (`Ctrl+Shift+S`): TXT UTF-8 có BOM (mở tốt bằng Notepad), JSON UTF-8 đầy đủ để xử lý tự động. Sau khi xuất, toast có nút **Mở thư mục** để mở nơi lưu tệp.
- **Mở thư mục báo cáo**: mục “Mở thư mục báo cáo (Reports)” trong menu Xuất báo cáo mở nhanh `Documents\GetInfo\Reports`.
- Sidebar điều hướng 7 trang; thanh cuộn mượt; bố cục tự thích ứng; toast thông báo; phím tắt hoạt động toàn cửa sổ.
- Nếu PowerShell lỗi: tự chuyển sang chế độ dự phòng (psutil + registry) và hiển thị cảnh báo thay vì “chết” ứng dụng.
- **Chỉ chạy một phiên**: mở EXE lần nữa sẽ đưa cửa sổ đang chạy lên trước thay vì tạo cửa sổ mới.

## Ảnh chụp giao diện

Ảnh chụp trên máy thật: AMD Ryzen 3 3100, ASUS PRIME A320M-K, 16 GB DDR4, NVIDIA GeForce GTX 1660 6 GB, 5 ổ (1 SSD NVMe + 4 HDD), Windows 10 Pro 22H2.

| CPU | Mainboard & BIOS |
| --- | --- |
| ![CPU](src/assets/screenshots/cpu.png) | ![Mainboard](src/assets/screenshots/mainboard.png) |
| **RAM** | **Lưu trữ** |
| ![RAM](src/assets/screenshots/ram.png) | ![Lưu trữ](src/assets/screenshots/storage.png) |
| **Card đồ họa** | **Hệ điều hành** |
| ![GPU](src/assets/screenshots/gpu.png) | ![Hệ điều hành](src/assets/screenshots/os.png) |

> Ảnh chụp được tạo từ v1.0.0 (bố cục Pro của v1.1.0 đầy đủ hơn các ảnh này).

## Yêu cầu hệ thống

- **Windows 10 / 11** (64-bit). Ứng dụng được thiết kế cho Windows; trên hệ điều hành khác chỉ chạy ở mức dự phòng.
- **Python 3.10 trở lên** (đã kiểm thử với Python 3.12).
- Windows PowerShell 5.1 (có sẵn trên Windows 10/11) hoặc PowerShell 7 (`pwsh`).
- Thư viện Python (xem `src\requirements.txt`):
  - [`PySide6`](https://pypi.org/project/PySide6/) ≥ 6.6 — giao diện Qt 6.
  - [`psutil`](https://pypi.org/project/psutil/) ≥ 5.9 — mức sử dụng RAM, thời gian khởi động, chế độ dự phòng.
  - [`reportlab`](https://pypi.org/project/reportlab/) ≥ 4.0 — dựng PDF trực quan và PDF bảng biểu.
  - [`pillow`](https://pypi.org/project/Pillow/) ≥ 10.0 — cắt ảnh dài thành từng trang khi dựng Visual PDF.

## Cài đặt & chạy

```powershell
cd G:\GetInfo\src

# 1) (Khuyến nghị) Tạo môi trường ảo
python -m venv .venv
.\.venv\Scripts\activate

# 2) Cài thư viện (tương đương: pip install PySide6 psutil reportlab pillow)
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

# 3) Chạy ứng dụng
python main.py
```

Hoặc chỉ cần nhấp đúp **`src\run.bat`** — script tự kiểm tra `PySide6`, `psutil`, `reportlab`, `PIL`, tự cài nếu thiếu rồi mở ứng dụng bằng `pythonw`.

> **Lưu ý:** `PySide6` là gói lớn (~150–250 MB tải về). Nếu mạng chậm, có thể cài bản gọn hơn `PySide6-Essentials` (vẫn đủ cho ứng dụng này):
> `python -m pip install PySide6-Essentials psutil reportlab pillow`

Chạy thử phần thu thập mà không mở giao diện (đứng trong `src`):

```powershell
python -X utf8 -m getinfo.collector
```

### Xuất file & vị trí lưu

| Định dạng | Nơi lưu | Tên file |
| --- | --- | --- |
| Ảnh PNG từng tab | `Documents\GetInfo\Reports\Images_YYYYMMDD_HHMMSS\` (tự tạo) | `GetInfo_Overview.png`, `GetInfo_CPU.png`, `GetInfo_Mainboard.png`, `GetInfo_RAM.png`, `GetInfo_GPU.png`, `GetInfo_Storage.png`, `GetInfo_OS.png` |
| PDF trực quan | `Documents\GetInfo\Reports\` | `GetInfo_Visual_<TENMAY>_<standard\|pro>_<YYYYMMDD_HHMMSS>.pdf` |
| PDF văn bản / bảng biểu | `Documents\GetInfo\Reports\` | `GetInfo_Text_<TENMAY>_<standard\|pro>_<YYYYMMDD_HHMMSS>.pdf` |
| TXT | Hộp thoại lưu (mặc định `Documents\`) | `cau-hinh-<TENMAY>-<YYYYMMDD-HHMMSS>.txt` (UTF-8 có BOM) |
| JSON | Hộp thoại lưu (mặc định `Documents\`) | `cau-hinh-<TENMAY>-<YYYYMMDD-HHMMSS>.json` (UTF-8, không escape tiếng Việt) |

- Ảnh PNG được render từ **content widget bên trong QScrollArea** ở chiều cao đầy đủ (`sizeHint`/layout) với scale 2.0 — không dùng `widget.grab()` trên viewport nên không bao giờ mất dòng ở các tab dài như Lưu trữ.
- PDF trực quan chia ảnh dài thành nhiều trang A4 (giữ tỷ lệ gốc, không cắt ngang nội dung), mỗi trang có tiêu đề tab + tên máy + thời điểm xuất, footer `Trang x / y`.
- Text PDF dùng font Arial (fallback Roboto / DejaVu trong `C:\Windows\Fonts`) nên tiếng Việt không bao giờ bị ô vuông.
- **Mọi định dạng xuất đều lấy dữ liệu từ cùng một hàm `build_report_sections(data, mode)`** theo trạng thái Toggle hiện tại: Standard có đầy đủ các mục như bản v1.0.0, Pro có thêm toàn bộ chỉ số chuyên sâu v1.1.0 — không thừa, không thiếu.

## Phím tắt

| Phím | Hành động |
| --- | --- |
| `F5` | Quét lại toàn bộ phần cứng |
| `Ctrl+Shift+C` | Copy toàn bộ thông tin dạng Markdown (theo chế độ đang xem) |
| `Ctrl+Shift+I` | Xuất bộ ảnh PNG từng tab (full-height) |
| `Ctrl+Shift+P` | Xuất PDF trực quan (Visual PDF) |
| `Ctrl+Shift+T` | Xuất PDF văn bản / bảng biểu (Text PDF) |
| `Ctrl+S` | Xuất báo cáo TXT |
| `Ctrl+Shift+S` | Xuất dữ liệu JSON |

## Cách hoạt động

```text
main.py
  ├─ SingleInstanceGuard (CreateMutexW "Global\GetInfo_SingleInstance_Mutex")
  │    └─ đã có phiên khác? → bring_existing_to_front() → thoát
  └─ MainWindow (PySide6)                         getinfo/main_window.py
       ├─ ModeToggle (Standard ⇄ Pro)             getinfo/widgets.py
       ├─ QThread + ScanWorker  ──►  collect_hardware_info()   getinfo/collector.py
       │                                   ├─ powershell.exe -NoProfile -ExecutionPolicy Bypass -File collector.ps1
       │                                   │      (CIM/WMI + registry + Get-StorageReliabilityCounter, ẩn cửa sổ, timeout 60 s)
       │                                   ├─ nvidia-smi (tuỳ chọn) → VRAM & driver hãng chính xác
       │                                   ├─ cpu_features.py: Boost Clock & tập lệnh (suy luận theo model/family)
       │                                   ├─ upgrade.py: nhận diện chipset → Khuyến nghị nâng cấp + cảnh báo VRM/PSU
       │                                   └─ psutil / registry / platform (dự phòng + mức sử dụng RAM)
       ├─ 7 trang nội dung (pages.py) — mỗi trang dựng lại theo mode
       ├─ reporting.py: build_report_sections(data, mode) → Markdown / TXT / Text PDF / Visual PDF
       ├─ exporter.py: chụp PNG full-height + ExportWorker (QThread) dựng PDF
       └─ formatter.py: báo cáo TXT, JSON, helper định dạng
```

- **Nguồn dữ liệu chính** (`getinfo/collector.ps1`): `Win32_Processor` (kể cả `L2CacheSize`, `L3CacheSize`, `SocketDesignation`, `VirtualizationFirmwareEnabled`, `VMMonitorModeExtensions`, `SecondLevelAddressTranslationExtensions`), `Win32_BaseBoard`, `Win32_BIOS` (`ReleaseDate`), `Win32_ComputerSystem`, `Win32_ComputerSystemProduct`, `Win32_PhysicalMemory` (kể cả `SerialNumber`, `ConfiguredClockSpeed`, `Speed`, `SMBIOSMemoryType`, `FormFactor`), `Win32_PhysicalMemoryArray`, `Win32_VideoController` (kể cả độ phân giải, `CurrentRefreshRate`), registry `HardwareInformation.qwMemorySize`, `Win32_DiskDrive` + `Win32_DiskDriveToDiskPartition` + `Win32_LogicalDiskToPartition`, `Get-PhysicalDisk` + `Get-StorageReliabilityCounter` (nhiệt độ, Power-On Hours, wear, chu kỳ khởi động, lỗi), `Win32_OperatingSystem`, registry `Windows NT\CurrentVersion`.
- **Chuẩn hoá** (`getinfo/collector.py`): làm sạch giá trị OEM rác, ánh xạ SMBIOS sang DDR3/DDR4/DDR5/LPDDR…, nhận diện Windows 11 theo build ≥ 22000, tính tuổi BIOS, gộp ổ vật lý với phân vùng, suy luận kênh RAM từ tên khe, phát hiện XMP/EXPO từ chênh lệch `Speed` vs `ConfiguredClockSpeed`, chỉ tính % Health/TBW cho SSD.
- **Luồng nền**: `ScanWorker` chạy trong `QThread`, phát `progress` / `finished` / `failed`; `ExportWorker` dựng ảnh & PDF trong `QThread` riêng, phát `progress(int, str)` để cập nhật `QProgressBar` + dòng trạng thái từng bước. UI chỉ cập nhật qua signal nên không bao giờ “Not Responding”. Khi đóng cửa sổ, chương trình chờ thread kết thúc an toàn rồi giải phóng mutex.
- **Tự thích ứng**: 4 thẻ thống kê tự chuyển 4 cột → 2 cột khi vùng nội dung < 920 px.
- **Quyền riêng tư**: chế độ Standard **không** hiển thị serial phần cứng. Chế độ Pro (theo yêu cầu kỹ thuật v1.1.0) hiển thị serial từng thanh RAM và serial ổ cứng để đối chiếu bảo hành; ứng dụng không bao giờ đọc hay xuất Windows Product Key, mật khẩu hay thông tin đăng nhập. Chỉ có tên máy (hostname) và tên người dùng hiện tại.

## Cấu trúc thư mục

Mã nguồn gom gọn trong `src\`, bản build để riêng trong `release\`.

```text
G:\GetInfo
├─ README.md                   # Tài liệu này
├─ HANDOFF.md                  # Tài liệu bàn giao phiên làm việc
├─ src\                        # ===== MÃ NGUỒN =====
│  ├─ main.py                  # Điểm khởi chạy: mutex single-instance + QApplication
│  ├─ requirements.txt         # PySide6, psutil, reportlab, pillow
│  ├─ run.bat                  # Tự cài thư viện (nếu thiếu) rồi chạy app từ nguồn
│  ├─ build_exe.bat            # Đóng gói thành EXE, xuất sang ..\release\GetInfo
│  ├─ .gitignore
│  ├─ assets\
│  │  ├─ getinfo.ico           # Icon ứng dụng (16→256 px)
│  │  └─ screenshots\          # Ảnh chụp giao diện (7 trang)
│  ├─ getinfo\
│  │  ├─ __init__.py           # APP_NAME, VERSION="1.1.3", WINDOW_TITLE, MUTEX_NAME
│  │  ├─ single_instance.py    # Mutex CreateMutexW + đưa cửa sổ cũ lên trước
│  │  ├─ collector.ps1         # Script PowerShell thu thập dữ liệu thô (CIM/WMI + registry + SMART)
│  │  ├─ collector.py          # Gọi PowerShell, chuẩn hoá, dự phòng, nvidia-smi
│  │  ├─ cpu_features.py       # Suy luận Boost Clock & tập lệnh CPU theo model/family
│  │  ├─ upgrade.py            # Bảng luật chipset → Khuyến nghị nâng cấp CPU, cảnh báo VRM/PSU
│  │  ├─ reporting.py          # build_report_sections(mode) → Markdown, TXT, Text PDF, Visual PDF
│  │  ├─ exporter.py           # Chụp PNG full-height, ExportWorker (QThread), đường dẫn Reports
│  │  ├─ formatter.py          # Định dạng số liệu, báo cáo TXT (2 chế độ), JSON, helper
│  │  ├─ theme.py              # Màu sắc, QSS, icon SVG, logo, app icon
│  │  ├─ widgets.py            # Card, Badge, StatTile, TilesRow, UsageBar, Toast, ModeToggle, StatusCard…
│  │  ├─ pages.py              # 7 trang nội dung, mỗi trang hỗ trợ 2 chế độ
│  │  └─ main_window.py        # Cửa sổ chính, sidebar, header, Toggle, QThread, copy/export
│  └─ tests\
│     ├─ test_getinfo.py       # 33 bài kiểm thử logic v1.0.0 (không cần giao diện)
│     └─ test_v110.py          # 25 bài kiểm thử v1.1.x (mutex, chế độ, báo cáo, PDF, chụp ảnh, thẻ trạng thái)
└─ release\                    # ===== BẢN BUILD (không đưa lên git) =====
   ├─ GetInfo\                 # Bản mới nhất (hiện là v1.1.3) — chạy ngay GetInfo.exe
   ├─ GetInfo_v1.0.0\GetInfo\  # Lưu trữ bản v1.0.0 (build lại từ commit v1.0.0)
   ├─ GetInfo_v1.1.0\GetInfo\  # Lưu trữ bản v1.1.0 (có lỗi xuất ảnh trống)
   ├─ GetInfo_v1.1.1\GetInfo\  # Lưu trữ bản v1.1.1 (bản vá)
   ├─ GetInfo_v1.1.2\GetInfo\  # Lưu trữ bản v1.1.2 (giao diện thẻ trạng thái)
   ├─ GetInfo_v1.1.3\GetInfo\  # Lưu trữ bản v1.1.3 (bus thiết kế cây RAM)
   └─ GetInfo_v1.0.0-win64.zip, GetInfo_v1.1.0-win64.zip, GetInfo_v1.1.1-win64.zip, GetInfo_v1.1.2-win64.zip, GetInfo_v1.1.3-win64.zip  # Gói phát hành GitHub Releases
```

> Các bản phát hành được lưu trữ vĩnh viễn trên **GitHub Releases** (`v1.0.0`, `v1.1.0`, `v1.1.1`, `v1.1.2`, `v1.1.3`) kèm file zip bản build; trong repo cũng có tag tương ứng (`git tag -l`).

> Không tách rời `GetInfo.exe` khỏi thư mục `_internal\` — chép nguyên thư mục `release\GetInfo\` khi mang sang máy khác.

## Kiểm thử

Chạy trong thư mục `src` (dùng Python 3.12 đã cài đủ thư viện):

```powershell
cd G:\GetInfo\src
python -X utf8 -m unittest discover -s tests -v
```

Tổng cộng **59 bài kiểm thử**:

- `tests\test_getinfo.py` (34 bài): định dạng số liệu, chuẩn hoá CPU (AMD/Intel, nhiều socket), RAM (DDR3/4/5, khe trống, thiếu dữ liệu), GPU (card rời/onboard/ảo/cơ bản, VRAM từ registry / `nvidia-smi` / WMI bị cắt 4 GB), lưu trữ (SSD/HDD/NVMe, thứ tự ưu tiên ổ C:, phân vùng mồ côi), hệ điều hành, mainboard/BIOS, chế độ dự phòng khi PowerShell lỗi, báo cáo TXT/JSON.
- `tests\test_v110.py` (25 bài): hằng số phiên bản + tên mutex, suy luận tập lệnh & Boost Clock, dữ liệu Pro (kênh RAM, XMP, SMART, Khuyến nghị nâng cấp), luật chipset (A320/B450/B550/H610/B760/Z790…), **đồng bộ chế độ**: Standard có đầy đủ nội dung như v1.0.0 và không chứa chỉ số chuyên sâu mới, Pro có đủ cả hai, Markdown/TXT/Text PDF/Visual PDF đổi theo mode, dựng PDF nhiều trang từ ảnh dài, **hồi quy chụp ảnh full-height không bị trống** (offscreen GUI), **thẻ trạng thái sidebar** (đổi trạng thái không để sót dòng cũ, cập nhật tiến độ, màu chấm trạng thái).

## Đóng gói thành file EXE (tuỳ chọn)

```powershell
cd G:\GetInfo\src
.\build_exe.bat
```

Script cài `pyinstaller` nếu chưa có, build trong thư mục tạm `src\build` (tự xoá sau khi xong) và chạy lệnh tương đương:

```powershell
python -m PyInstaller --noconfirm --clean --windowed --name GetInfo ^
  --distpath "..\release" ^
  --workpath "build" ^
  --specpath "build" ^
  --icon "%CD%\assets\getinfo.ico" ^
  --add-data "%CD%\getinfo\collector.ps1;getinfo" ^
  --collect-all reportlab ^
  --hidden-import PIL._tkinter_finder ^
  main.py
```

Kết quả: `G:\GetInfo\release\GetInfo\GetInfo.exe` (dạng thư mục, ~174 MB vì đã gồm ReportLab + Pillow, không cần cài Python trên máy đích). `collector.py` tự tìm `collector.ps1` trong `_MEIPASS`, nên **bắt buộc** phải có `--add-data "...\getinfo\collector.ps1;getinfo"`. `--collect-all reportlab` và `--hidden-import PIL._tkinter_finder` bảo đảm ReportLab/Pillow chạy được trong EXE. Lưu ý: khi dùng `--specpath`, đường dẫn của `--icon` và `--add-data` phải là đường dẫn tuyệt đối.

### Bản build chạy được trên máy nào?

- **Không cần cài Python hay thư viện** trên máy đích: EXE đã đóng gói sẵn Python 3.12, PySide6 (Qt 6.9), psutil, reportlab, pillow, `ucrtbase.dll`, `VCRUNTIME140.dll`, `VCRUNTIME140_1.dll`.
- **Windows 10 (1809 trở lên) / Windows 11, 64-bit (x64)** — đúng kiến trúc đã build (`PE x64`). Không chạy trên Windows 7/8/8.1, Windows 32-bit (x86), Linux hay macOS. Trên Windows 11 ARM64 có thể chạy qua lớp giả lập x64 của Windows (chưa kiểm thử).
- **Phải chép nguyên thư mục `release\GetInfo\`** (cả `GetInfo.exe` lẫn `_internal\`), không chỉ riêng file EXE.
- **PowerShell 5.1** có sẵn trên Windows 10/11 để lấy đủ thông tin; nếu bị chặn, app tự chuyển sang chế độ dự phòng (psutil/registry) kèm cảnh báo.
- **`nvidia-smi`** (đi kèm driver NVIDIA) là tuỳ chọn — chỉ dùng để lấy VRAM và driver hãng chính xác hơn cho card NVIDIA.
- EXE **chưa ký số (unsigned)**: lần đầu chạy trên máy khác, Windows SmartScreen có thể hiện “Windows protected your PC” → bấm **More info → Run anyway**. Một số trình diệt virus có thể cảnh báo nhầm với file PyInstaller.
- Không cần quyền Administrator cho hầu hết thông tin; nếu WMI bị hạn chế quyền, chạy EXE bằng *Run as administrator*.

### Lưu trữ phiên bản (GitHub Releases)

Mỗi phiên bản được gắn tag và phát hành trên GitHub Releases để tải lại bất cứ lúc nào:

| Phiên bản | Tag / Release | Gói tải về | Ghi chú |
| --- | --- | --- | --- |
| **v1.0.0** | `v1.0.0` | `GetInfo_v1.0.0-win64.zip` | Bản gốc: 7 trang đầy đủ, Copy/TXT/JSON. |
| **v1.1.0** | `v1.1.0` | `GetInfo_v1.1.0-win64.zip` | Thêm single-instance mutex, Toggle Standard/Pro, chỉ số Pro chuyên sâu, xuất PNG full-height / Visual PDF / Text PDF / Markdown, đa luồng + tiến trình. *(Lỗi đã biết: ảnh PNG/Visual PDF bị trống.)* |
| **v1.1.1** | `v1.1.1` | `GetInfo_v1.1.1-win64.zip` | **Bản vá**: sửa lỗi ảnh xuất bị trống; thêm nút “Mở thư mục” sau khi xuất và mục “Mở thư mục báo cáo (Reports)” trong menu Xuất báo cáo. |
| **v1.1.2** | `v1.1.2` | `GetInfo_v1.1.2-win64.zip` | **Giao diện**: thiết kế lại thẻ trạng thái sidebar (chấm trạng thái có quầng sáng, dòng khoá/giá trị, cắt gọn đường dẫn dài kèm tooltip, nút “Mở thư mục” trong thẻ, dòng tiến độ khi quét/xuất). |
| **v1.1.3** | `v1.1.3` | `GetInfo_v1.1.3-win64.zip` | **Bus RAM**: thêm dòng “Bus thiết kế (Part Number)” cho từng cây RAM + ghi chú giải thích khi bus lệch với số WMI/BIOS; trạng thái XMP/EXPO dùng bus suy từ Part Number; đồng bộ sang mọi định dạng xuất. |

Tải tại: `https://github.com/maxskill115/GetInfo/releases`. Bản build cũng được giữ cục bộ trong `release\GetInfo_v<phiên bản>\GetInfo\`.

## Giới hạn đã biết & giải thích

1. **Boost Clock & tập lệnh CPU (chế độ Pro):** WMI không cung cấp Boost Clock hay danh sách tập lệnh (cần đọc CPUID/MSR). GetInfo **suy luận** từ tên model + family/model code (`cpu_features.py`) theo bảng các dòng CPU phổ biến (AMD Ryzen 1000–9000, Intel Core 8–14 gen…). Xung nhịp cơ bản lấy từ `MaxClockSpeed` của WMI. Với CPU quá mới hoặc quá cũ, Boost có thể không có hoặc lệch — UI ghi rõ “ước tính”.
2. **CAS Latency & XMP/EXPO:** WMI/SMBIOS không phơi bày thông số SPD (CAS Latency, profile XMP). Ứng dụng ghi rõ “WMI/SMBIOS không cung cấp CAS Latency”; trạng thái XMP/EXPO được **suy luận** bằng cách so tốc độ danh định (`Speed`) với tốc độ đang chạy (`ConfiguredClockSpeed`). Muốn số chính xác cần đọc SPD qua SMBus (CPU-Z, Thaiphoon Burner).
3. **Kênh bộ nhớ (Dual/Single-Channel):** suy luận từ tên khe (`ChannelA-DIMM0`, `ChannelB-DIMM0`…) do firmware báo cáo; nếu firmware đặt tên khe không chuẩn thì kết quả có thể chỉ ở mức “Không xác định”.
4. **VRAM card đồ họa:** `Win32_VideoController.AdapterRAM` là số nguyên 32-bit nên bị cắt về ~4 GB với card ≥ 4 GB. GetInfo đối chiếu registry `HardwareInformation.qwMemorySize` và ưu tiên `nvidia-smi` (nếu có driver NVIDIA). Card onboard (iGPU) dùng chung RAM hệ thống nên dung lượng hiển thị là phần driver báo cáo.
5. **S.M.A.R.T ổ cứng:** lấy từ `Get-PhysicalDisk` + `Get-StorageReliabilityCounter` (nhiệt độ, Power-On Hours, wear, chu kỳ khởi động/dừng, lỗi đọc/ghi chưa sửa). **% Health = 100 − wear** và **TBW ước tính = dung lượng × 600 × wear%** chỉ áp dụng cho SSD; HDD (wear = 0) hiển thị “không có % Health từ SMART” thay vì số ảo. Ổ USB/cầu nối hoặc ổ ảo có thể không báo cáo → hiển thị cảnh báo. Một số ổ dùng chuẩn riêng cần `smartctl` (chưa tích hợp).
6. **Khuyến nghị nâng cấp (Upgrade Recommendation):** là **bảng luật heuristic** theo mã chipset nhận diện từ tên sản phẩm bo mạch (`upgrade.py`: A320, B350, X370, B450, X470, A520, B550, X570, A620, B650, X670, X870, H310, B360, Z390, H410, B460, H510, B560, Z490, Z590, H610, B660, B760, Z690, Z790, X99, X299). Công suất nguồn khuyến nghị ước tính từ model GPU. Đây là gợi ý tham khảo, không thay thế danh sách CPU hỗ trợ chính thức của hãng bo mạch (QVL/CPU support list) — nên kiểm tra phiên bản BIOS trước khi nâng cấp.
7. **Độ phân giải & tần số quét:** lấy từ `Win32_VideoController` của màn hình chính; khi chạy qua Remote Desktop, máy không nối màn hình hoặc driver chưa khởi tạo, giá trị có thể trống.
8. **Khe RAM:** `Win32_PhysicalMemoryArray.MemoryDevices` cho biết tổng số khe. Nếu firmware không báo cáo hoặc báo 0, ứng dụng hiển thị số khe đã cắm và ghi “Chưa rõ tổng số khe hỗ trợ” thay vì đoán bừa.
9. **Tốc độ RAM “đang chạy”** (`ConfiguredClockSpeed`) thấp hơn tốc độ danh định (`Speed`) khi CPU/bo mạch giới hạn — ví dụ thanh DDR4 3000 chạy 2666 MHz trên A320M-K. Cả hai đều được hiển thị. Từ v1.1.3 thêm dòng **“Bus thiết kế (Part Number)”**: suy luận bus thật từ mã in trên thanh RAM (`DDR4 3000` → 3000 MHz), lùi về WMI `Speed` nếu mã không ghi tốc độ; đây là **suy luận từ Part Number**, không phải đọc SPD trực tiếp, nên vẫn có thể sai với mã OEM không chuẩn.
10. **Windows 11:** registry `ProductName` vẫn có thể ghi “Windows 10”; ứng dụng nhận diện theo `CurrentBuildNumber` ≥ 22000. Bản Windows Insider/Server có thể hiển thị tên hơi khác.
11. **Serial phần cứng:** chỉ hiển thị ở chế độ Pro (RAM, ổ cứng) để đối chiếu bảo hành; chế độ Standard ẩn hoàn toàn. Không bao giờ đọc Windows Product Key.
12. **Chế độ dự phòng:** khi PowerShell bị chặn (Group Policy, antivirus…) ứng dụng vẫn chạy nhưng chỉ có thông tin cơ bản; biểu ngữ cảnh báo màu hổ phách sẽ xuất hiện ở Tổng quan và báo cáo ghi rõ nguồn “Dự phòng”.
13. **Single-instance mutex:** dùng namespace `Global\`; nếu môi trường không cho phép tạo mutex toàn cục (một số phiên hạn chế quyền), ứng dụng tự lùi về `Local\` để vẫn chống chạy trùng trong cùng phiên đăng nhập.

## Khắc phục sự cố

| Hiện tượng | Cách xử lý |
| --- | --- |
| `No module named 'PySide6'` (hoặc `reportlab`, `PIL`) | Chạy `python -m pip install -r requirements.txt` (hoặc dùng `run.bat`). |
| Mở EXE lần hai không thấy cửa sổ mới | Đúng thiết kế: cửa sổ đang chạy được đưa lên trước (single-instance mutex). |
| Lỗi font/tiếng Việt trên giao diện | Cài font **Segoe UI** (có sẵn trên Windows 10/11); không chạy trong môi trường thiếu font hệ thống. |
| PDF bị ô vuông tiếng Việt | Cài font **Arial** (hoặc Roboto/DejaVu) trong `C:\Windows\Fonts`; `reporting.py` tự tìm các font này khi dựng PDF. |
| Thanh bên dưới không hiện tên tiếng Việt khi in từ terminal | Dùng `python -X utf8 main.py` hoặc đặt `PYTHONIOENCODING=utf-8`. |
| Ứng dụng báo không chạy được PowerShell | Kiểm tra `powershell.exe -NoProfile -Command "$PSVersionTable"`. Nếu bị Group Policy chặn, ứng dụng sẽ tự dùng chế độ dự phòng. |
| Xuất hiện cảnh báo WMI nhưng vẫn có dữ liệu | Chuột phải `main.py` → *Run with Python* với quyền Administrator, sau đó nhấn **Quét lại** (`F5`). |
| File TXT bị lỗi font khi mở bằng Notepad cũ | File đã có UTF-8 BOM; với trình soạn thảo khác hãy chọn encoding UTF-8. |
| PyInstaller báo thiếu `collector.ps1` | Thêm lại `--add-data "getinfo\collector.ps1;getinfo"` khi build. |
| EXE báo thiếu module reportlab / PIL | Build lại bằng `build_exe.bat` (đã có `--collect-all reportlab --hidden-import PIL._tkinter_finder`). |

## Giấy phép

Dự án phục vụ nhu cầu cá nhân: kiểm tra, nâng cấp và định giá máy tính. Bạn có thể tự do sửa đổi và sử dụng nội bộ.
