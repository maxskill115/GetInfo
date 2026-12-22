# GetInfo — Hardware Inspector

Ứng dụng desktop Windows viết bằng Python + PySide6 giúp **quét và hiển thị thông tin phần cứng chi tiết** của máy tính: CPU, bo mạch chủ & BIOS, RAM theo từng khe cắm, card đồ họa (rời + onboard), ổ cứng & dung lượng từng phân vùng, hệ điều hành. Giao diện tối hiện đại, quét ở luồng nền nên không bao giờ treo, hỗ trợ **Copy tất cả**, **Xuất TXT** và **Xuất JSON**.

![Tổng quan](src/assets/screenshots/overview.png)

> **Chạy nhanh (không cần cài Python):** nhấp đúp `release\GetInfo\GetInfo.exe`.
> Toàn bộ mã nguồn nằm trong `src\`; bản build nằm riêng trong `release\`.

## Tính năng

| Trang | Nội dung |
| --- | --- |
| **Tổng quan** | Hero + 4 thẻ tóm tắt (CPU, RAM, GPU, Lưu trữ) nhấn để mở trang chi tiết; bảng cấu hình tóm tắt; thanh mức sử dụng RAM và ổ hệ thống; cảnh báo nếu có trường dữ liệu không đọc được. |
| **CPU** | Tên đầy đủ, hãng, kiến trúc (x86/x64/ARM64), nhân vật lý / luồng, xung nhịp cơ bản – tối đa – hiện tại, L2/L3 cache, socket, ảo hóa (VT-x/AMD-V), SLAT, Processor ID. Hỗ trợ hệ thống nhiều CPU (hiển thị `2 × ...` và cộng dồn nhân/luồng/cache). |
| **Mainboard & BIOS** | Hãng, model chính xác, phiên bản bo mạch, loại máy; hãng BIOS, phiên bản BIOS, **ngày phát hành BIOS** kèm tuổi BIOS (ví dụ “cách đây 6 năm 11 tháng”), SMBIOS, domain/workgroup. |
| **RAM** | Tổng dung lượng, số khe đang cắm / tổng số khe, tốc độ đang chạy & tốc độ danh định, loại DDR3/DDR4/DDR5/LPDDR…, ECC, dung lượng tối đa hỗ trợ; **thẻ chi tiết từng khe**: hãng, part number, dung lượng, tốc độ, loại, form factor (DIMM/SODIMM), điện áp, độ rộng bus; thẻ “Khe trống” cho khe chưa lắp; thanh mức sử dụng RAM hiện tại. |
| **Card đồ họa** | Mọi GPU (rời, onboard/iGPU, card ảo, card cơ bản): tên, hãng, loại, **VRAM**, driver WMI + driver hãng (nvidia-smi), ngày driver, trạng thái, độ phân giải hiện tại, bộ xử lý đồ họa, PNP Device ID. |
| **Lưu trữ** | Từng ổ vật lý: model, dung lượng, loại **SSD/HDD** (kèm RPM), chuẩn giao tiếp **NVMe (PCIe)/SATA/SAS/USB…**, firmware, sức khỏe, số phân vùng; từng phân vùng có ký tự ổ: nhãn, hệ thống tệp, dung lượng, **còn trống**, phần trăm đã dùng, thanh trực quan. Ổ chứa `C:` luôn được xếp đầu. Thống kê tổng dung lượng / đã dùng / còn trống. |
| **Hệ điều hành** | Tên đầy đủ (Windows 10/11, Pro/Home/…), phiên bản (22H2/23H2/24H2…), build đầy đủ (`BuildNumber.UBR`), kiến trúc 64-bit, edition, ngày cài đặt, lần khởi động gần nhất, thời gian hoạt động, thư mục Windows, người dùng hiện tại. |

Thao tác & tiện ích:

- **Quét lại** (`F5`): quét mới toàn bộ ở luồng nền; giữ nguyên dữ liệu cũ và trang đang xem nếu quét lại thất bại.
- **Copy tất cả** (`Ctrl+Shift+C`): chép báo cáo văn bản sạch (tiếng Việt, có dấu) vào clipboard để gửi cho người khác hoặc dán vào bài đăng mua bán.
- **Xuất TXT** (`Ctrl+S`): lưu báo cáo `.txt` (UTF-8 có BOM để mở tốt bằng Notepad).
- **Xuất JSON** (`Ctrl+Shift+S`): lưu toàn bộ dữ liệu chi tiết `.json` (UTF-8) để xử lý tự động.
- Sidebar điều hướng 7 trang; thanh cuộn mượt; bố cục tự thích ứng (4 thẻ thống kê chuyển thành 2×2 khi cửa sổ hẹp); toast thông báo; phím tắt hoạt động toàn cửa sổ.
- Nếu PowerShell lỗi: tự chuyển sang chế độ dự phòng (psutil + registry) và hiển thị cảnh báo thay vì “chết” ứng dụng.

## Ảnh chụp giao diện

Ảnh chụp trên máy thật: AMD Ryzen 3 3100, ASUS PRIME A320M-K, 16 GB DDR4, NVIDIA GeForce GTX 1660 6 GB, 5 ổ (1 SSD NVMe + 4 HDD), Windows 10 Pro 22H2.

| CPU | Mainboard & BIOS |
| --- | --- |
| ![CPU](src/assets/screenshots/cpu.png) | ![Mainboard](src/assets/screenshots/mainboard.png) |
| **RAM** | **Lưu trữ** |
| ![RAM](src/assets/screenshots/ram.png) | ![Lưu trữ](src/assets/screenshots/storage.png) |
| **Card đồ họa** | **Hệ điều hành** |
| ![GPU](src/assets/screenshots/gpu.png) | ![Hệ điều hành](src/assets/screenshots/os.png) |

## Yêu cầu hệ thống

- **Windows 10 / 11** (64-bit). Ứng dụng được thiết kế cho Windows; trên hệ điều hành khác chỉ chạy ở mức dự phòng.
- **Python 3.10 trở lên** (đã kiểm thử với Python 3.12).
- Windows PowerShell 5.1 (có sẵn trên Windows 10/11) hoặc PowerShell 7 (`pwsh`).
- Thư viện Python (xem `requirements.txt`):
  - [`PySide6`](https://pypi.org/project/PySide6/) ≥ 6.6 — giao diện Qt 6.
  - [`psutil`](https://pypi.org/project/psutil/) ≥ 5.9 — mức sử dụng RAM, số nhân CPU, thời gian khởi động, chế độ dự phòng.

## Cài đặt & chạy

```powershell
cd G:\GetInfo\src

# 1) (Khuyến nghị) Tạo môi trường ảo
python -m venv .venv
.\.venv\Scripts\activate

# 2) Cài thư viện
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

# 3) Chạy ứng dụng
python main.py
```

Hoặc chỉ cần nhấp đúp **`src\run.bat`** — script tự kiểm tra `PySide6`/`psutil`, tự cài nếu thiếu rồi mở ứng dụng bằng `pythonw`.

> **Lưu ý:** `PySide6` là gói lớn (~150–250 MB tải về). Nếu mạng chậm, có thể cài bản gọn hơn `PySide6-Essentials` (vẫn đủ cho ứng dụng này):
> `python -m pip install PySide6-Essentials psutil`

Chạy thử phần thu thập mà không mở giao diện (đứng trong `src`):

```powershell
python -X utf8 -m getinfo.collector
```

### Xuất file & vị trí lưu

Hộp thoại lưu mặc định mở trong thư mục **Documents** với tên dạng `cau-hinh-<TENMAY>-<YYYYMMDD-HHMMSS>.txt/.json`. Báo cáo TXT dùng UTF-8 có BOM; JSON dùng UTF-8 không escape tiếng Việt.

## Phím tắt

| Phím | Hành động |
| --- | --- |
| `F5` | Quét lại toàn bộ phần cứng |
| `Ctrl+Shift+C` | Copy toàn bộ thông tin vào clipboard |
| `Ctrl+S` | Xuất báo cáo TXT |
| `Ctrl+Shift+S` | Xuất dữ liệu JSON |

## Cách hoạt động

```text
main.py
  └─ MainWindow (PySide6)                         getinfo/main_window.py
       ├─ QThread + ScanWorker  ──►  collect_hardware_info()   getinfo/collector.py
       │                                   │
       │                                   ├─ powershell.exe -NoProfile -ExecutionPolicy Bypass -File collector.ps1
       │                                   │      (CIM/WMI + registry, ẩn cửa sổ, timeout 60 s)
       │                                   ├─ nvidia-smi (tuỳ chọn) → VRAM & driver hãng chính xác
       │                                   └─ psutil / registry / platform (dự phòng + mức sử dụng RAM)
       ├─ 7 trang nội dung (pages.py) + widget dùng chung (widgets.py) + theme QSS/SVG (theme.py)
       └─ formatter.py: báo cáo TXT, JSON, helper định dạng
```

- **Nguồn dữ liệu chính** (`getinfo/collector.ps1`): `Win32_Processor`, `Win32_BaseBoard`, `Win32_BIOS`, `Win32_ComputerSystem`, `Win32_ComputerSystemProduct`, `Win32_PhysicalMemory`, `Win32_PhysicalMemoryArray`, `Win32_VideoController`, registry `HardwareInformation.qwMemorySize` (VRAM), `Win32_DiskDrive` + `Win32_DiskDriveToDiskPartition` + `Win32_LogicalDiskToPartition`, `Get-PhysicalDisk` (MediaType/BusType/HealthStatus), `Win32_OperatingSystem`, registry `Windows NT\CurrentVersion`.
- **Chuẩn hoá** (`getinfo/collector.py`): làm sạch giá trị OEM rác (`To be filled by O.E.M.`, `Default string`…), ánh xạ mã SMBIOS sang DDR3/DDR4/DDR5/LPDDR…, nhận diện Windows 11 theo build ≥ 22000 ngay cả khi registry còn ghi “Windows 10”, tính tuổi BIOS, gộp ổ vật lý với phân vùng và `Get-PhysicalDisk`.
- **Luồng nền**: `ScanWorker` chạy trong `QThread`, phát tín hiệu `progress` / `finished` / `failed`; UI chỉ cập nhật qua signal nên luôn mượt. Khi đóng cửa sổ, chương trình chờ thread kết thúc an toàn (tối đa 8 giây).
- **Tự thích ứng**: 4 thẻ thống kê tự chuyển 4 cột → 2 cột khi vùng nội dung < 920 px.
- **Quyền riêng tư**: ứng dụng **không** đọc, không hiển thị và không xuất số serial phần cứng, Windows Product Key hay thông tin đăng nhập. Chỉ có tên máy (hostname) và tên người dùng hiện tại.

## Cấu trúc thư mục

Mã nguồn gom gọn trong `src\`, bản build để riêng trong `release\`.

```text
G:\GetInfo
├─ README.md                   # Tài liệu này
├─ src\                        # ===== MÃ NGUỒN =====
│  ├─ main.py                  # Điểm khởi chạy ứng dụng
│  ├─ requirements.txt         # PySide6, psutil
│  ├─ run.bat                  # Tự cài thư viện (nếu thiếu) rồi chạy app từ nguồn
│  ├─ build_exe.bat            # Đóng gói thành EXE, xuất sang ..\release\GetInfo
│  ├─ .gitignore
│  ├─ assets\
│  │  ├─ getinfo.ico           # Icon ứng dụng (16→256 px)
│  │  └─ screenshots\          # Ảnh chụp giao diện (7 trang)
│  ├─ getinfo\
│  │  ├─ __init__.py           # __version__
│  │  ├─ collector.ps1         # Script PowerShell thu thập dữ liệu thô (CIM/WMI + registry)
│  │  ├─ collector.py          # Gọi PowerShell, chuẩn hoá, dự phòng, nvidia-smi
│  │  ├─ formatter.py          # Định dạng số liệu, báo cáo TXT, JSON, helper
│  │  ├─ theme.py              # Màu sắc, QSS, icon SVG, logo, app icon
│  │  ├─ widgets.py            # Card, Badge, StatTile, TilesRow, UsageBar, Toast, Spinner…
│  │  ├─ pages.py              # 7 trang nội dung
│  │  └─ main_window.py        # Cửa sổ chính, sidebar, header, QThread, copy/export
│  └─ tests\
│     └─ test_getinfo.py       # 33 bài kiểm thử logic (không cần giao diện)
└─ release\                    # ===== BẢN BUILD =====
   └─ GetInfo\
      ├─ GetInfo.exe           # Chạy trực tiếp, không cần cài Python
      └─ _internal\            # Runtime Python, PySide6, psutil, getinfo\collector.ps1…
```

> Không tách rời `GetInfo.exe` khỏi thư mục `_internal\` — chép nguyên thư mục `release\GetInfo\` khi mang sang máy khác.

## Kiểm thử

Chạy trong thư mục `src`:

```powershell
cd G:\GetInfo\src
python -X utf8 -m unittest discover -s tests -v
```

Bộ test bao phủ: định dạng số liệu (bytes, RAM, tốc độ, cache, ngày giờ), chuẩn hoá CPU (AMD/Intel, nhiều socket), RAM (DDR3/4/5, khe trống, thiếu dữ liệu), GPU (card rời/onboard/ảo/cơ bản, VRAM từ registry / `nvidia-smi` / WMI bị cắt 4 GB), lưu trữ (SSD/HDD/NVMe, thứ tự ưu tiên ổ C:, phân vùng mồ côi), hệ điều hành (Windows 10/11, build, uptime), mainboard/Bios (tuổi BIOS, lọc giá trị OEM rác), chế độ dự phòng khi PowerShell lỗi, báo cáo TXT/JSON.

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
  main.py
```

Kết quả: `G:\GetInfo\release\GetInfo\GetInfo.exe` (dạng thư mục, ~111 MB, không cần cài Python trên máy đích). `collector.py` tự tìm `collector.ps1` trong `_MEIPASS`, nên **bắt buộc** phải có `--add-data "...\getinfo\collector.ps1;getinfo"`. Lưu ý: khi dùng `--specpath`, đường dẫn của `--icon` và `--add-data` phải là đường dẫn tuyệt đối (PyInstaller hiểu đường dẫn tương đối theo thư mục chứa file `.spec`).

### Bản build chạy được trên máy nào?

- **Không cần cài Python hay thư viện** trên máy đích: EXE đã đóng gói sẵn Python 3.12, PySide6 (Qt 6.9), psutil, `ucrtbase.dll`, `VCRUNTIME140.dll`, `VCRUNTIME140_1.dll`.
- **Windows 10 (1809 trở lên) / Windows 11, 64-bit (x64)** — đúng kiến trúc đã build (`PE x64`). Không chạy trên Windows 7/8/8.1, Windows 32-bit (x86), Linux hay macOS. Trên Windows 11 ARM64 có thể chạy qua lớp giả lập x64 của Windows (chưa kiểm thử).
- **Phải chép nguyên thư mục `release\GetInfo\`** (cả `GetInfo.exe` lẫn `_internal\`), không chỉ riêng file EXE.
- **PowerShell 5.1** có sẵn trên Windows 10/11 để lấy đủ thông tin; nếu bị chặn, app tự chuyển sang chế độ dự phòng (psutil/registry) kèm cảnh báo.
- **`nvidia-smi`** (đi kèm driver NVIDIA) là tuỳ chọn — chỉ dùng để lấy VRAM và driver hãng chính xác hơn cho card NVIDIA.
- EXE **chưa ký số (unsigned)**: lần đầu chạy trên máy khác, Windows SmartScreen có thể hiện “Windows protected your PC” → bấm **More info → Run anyway**. Một số trình diệt virus có thể cảnh báo nhầm với file PyInstaller.
- Không cần quyền Administrator cho hầu hết thông tin; nếu WMI bị hạn chế quyền, chạy EXE bằng *Run as administrator*.

## Giới hạn đã biết & giải thích

1. **Xung nhịp Boost của CPU**: WMI chỉ cung cấp `MaxClockSpeed` (xung nhịp danh định/tối đa do hãng công bố) và `CurrentClockSpeed`. Ứng dụng hiển thị trung thực các giá trị này và ghi chú rõ; xung nhịp Boost thực tế (ví dụ Ryzen 3 3100 có Boost 3.9 GHz) có thể cao hơn và **không** đọc được qua WMI. Muốn số Boost chính xác cần công cụ đọc MSR/CPU-Z, không nằm trong phạm vi ứng dụng.
2. **VRAM card đồ họa**: `Win32_VideoController.AdapterRAM` là số nguyên 32-bit nên bị cắt về ~4 GB với card ≥ 4 GB. GetInfo đối chiếu registry `HardwareInformation.qwMemorySize` và ưu tiên `nvidia-smi --query-gpu=name,memory.total,driver_version` (nếu máy có driver NVIDIA). Nếu cả hai đều không có, VRAM hiển thị “(WMI)” kèm cảnh báo. Card onboard (iGPU) dùng chung RAM hệ thống nên dung lượng hiển thị là phần driver báo cáo.
3. **Khe RAM**: `Win32_PhysicalMemoryArray.MemoryDevices` cho biết tổng số khe. Nếu firmware không báo cáo hoặc báo 0, ứng dụng hiển thị số khe đã cắm và ghi “Chưa rõ tổng số khe hỗ trợ” thay vì đoán bừa. Khe trống chỉ được vẽ khi xác định được tổng số khe.
4. **Tốc độ RAM “đang chạy”** (`ConfiguredClockSpeed`) thấp hơn tốc độ danh định (`Speed`) khi CPU/bo mạch giới hạn — ví dụ thanh DDR4 3000 chạy 2666 MHz trên A320M-K. Cả hai đều được hiển thị.
5. **Sức khỏe ổ cứng**: lấy từ `Get-PhysicalDisk.HealthStatus` (Tốt / Cảnh báo / Có lỗi). Một số cầu nối USB hoặc ổ ảo không báo cáo → “Không xác định”.
6. **Windows 11**: registry `ProductName` vẫn có thể ghi “Windows 10”; ứng dụng nhận diện theo `CurrentBuildNumber` ≥ 22000. Bản Windows Insider/Server có thể hiển thị tên hơi khác.
7. **Không hiển thị serial / product key** vì lý do riêng tư (xem trên). Thông tin ổ đĩa quang, phân vùng không có ký tự ổ đĩa hoặc phân vùng chưa định dạng bị bỏ qua.
8. **Chế độ dự phòng**: khi PowerShell bị chặn (Group Policy, antivirus…) ứng dụng vẫn chạy nhưng chỉ có thông tin cơ bản; biểu ngữ cảnh báo màu hổ phách sẽ xuất hiện ở Tổng quan và báo cáo ghi rõ nguồn “Dự phòng”.
9. **Yêu cầu hệ thống**: ứng dụng không cần quyền Administrator cho hầu hết thông tin; một số trường hợp đặc biệt (WMI bị hạn chế quyền) có thể cần chạy bằng quyền quản trị.

## Khắc phục sự cố

| Hiện tượng | Cách xử lý |
| --- | --- |
| `No module named 'PySide6'` | Chạy `python -m pip install -r requirements.txt` (hoặc dùng `run.bat`). |
| Lỗi font/tiếng Việt trên giao diện | Cài font **Segoe UI** (có sẵn trên Windows 10/11); không chạy trong môi trường thiếu font hệ thống. |
| Thanh bên dưới không hiện tên tiếng Việt khi in từ terminal | Dùng `python -X utf8 main.py` hoặc đặt `PYTHONIOENCODING=utf-8`. |
| Ứng dụng báo không chạy được PowerShell | Kiểm tra `powershell.exe -NoProfile -Command "$PSVersionTable"`. Nếu bị Group Policy chặn, ứng dụng sẽ tự dùng chế độ dự phòng. |
| Xuất hiện cảnh báo WMI nhưng vẫn có dữ liệu | Chuột phải `main.py` → *Run with Python* với quyền Administrator, sau đó nhấn **Quét lại** (`F5`). |
| File TXT bị lỗi font khi mở bằng Notepad cũ | File đã có UTF-8 BOM; với trình soạn thảo khác hãy chọn encoding UTF-8. |
| PyInstaller báo thiếu `collector.ps1` | Thêm lại `--add-data "getinfo\collector.ps1;getinfo"` khi build. |

## Giấy phép

Dự án phục vụ nhu cầu cá nhân: kiểm tra, nâng cấp và định giá máy tính. Bạn có thể tự do sửa đổi và sử dụng nội bộ.
