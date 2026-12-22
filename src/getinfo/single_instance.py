"""Cơ chế đơn phiên bản (single instance) cho GetInfo trên Windows.

Sử dụng ``CreateMutexW`` với tên ``Global\\GetInfo_SingleInstance_Mutex``.
Nếu đã có tiến trình GetInfo đang chạy (GetLastError() == ERROR_ALREADY_EXISTS),
tìm cửa sổ cũ bằng ``FindWindowW`` (hoặc quét ``EnumWindows`` theo tiêu đề) và
đưa lên trước bằng ``SetForegroundWindow`` trước khi tiến trình mới thoát.
"""

from __future__ import annotations

import ctypes
import sys
import time

IS_WINDOWS = sys.platform == "win32"
ERROR_ALREADY_EXISTS = 183
SW_SHOW = 5
SW_RESTORE = 9

__all__ = [
    "ERROR_ALREADY_EXISTS",
    "SingleInstanceGuard",
    "bring_existing_to_front",
]


class SingleInstanceGuard:
    """Giữ mutex hệ thống trong suốt vòng đời ứng dụng."""

    def __init__(self, mutex_name: str) -> None:
        self.mutex_name = mutex_name
        self._handle: int | None = None
        self.already_running = False
        self.mutex_used = mutex_name

    # ------------------------------------------------------------------
    def acquire(self) -> bool:
        """Trả về True nếu giành được quyền chạy, False nếu đã có instance khác."""
        if not IS_WINDOWS:
            return True
        try:
            from ctypes import wintypes

            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            kernel32.CreateMutexW.argtypes = [wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR]
            kernel32.CreateMutexW.restype = wintypes.HANDLE
        except Exception:
            return True  # Không chặn ứng dụng nếu API hệ thống không khả dụng.

        handle = kernel32.CreateMutexW(None, False, self.mutex_name)
        last_error = ctypes.get_last_error()
        if not handle and self.mutex_name.startswith("Global\\"):
            # Một số cấu hình hạn chế quyền tạo đối tượng Global -> thử Local.
            self.mutex_used = self.mutex_name.replace("Global\\", "Local\\", 1)
            handle = kernel32.CreateMutexW(None, False, self.mutex_used)
            last_error = ctypes.get_last_error()

        if not handle:
            # Không tạo được mutex: vẫn cho ứng dụng chạy thay vì chặn oan.
            return True

        self._handle = int(handle)
        if last_error == ERROR_ALREADY_EXISTS:
            self.already_running = True
            self.release()
            return False
        return True

    def release(self) -> None:
        """Đóng handle mutex an toàn (gọi trong closeEvent / atexit)."""
        if not self._handle or not IS_WINDOWS:
            self._handle = None
            return
        try:
            from ctypes import wintypes

            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
            kernel32.CloseHandle.restype = wintypes.BOOL
            kernel32.CloseHandle(wintypes.HANDLE(self._handle))
        except Exception:
            pass
        finally:
            self._handle = None


def _find_window_by_title_fragment(user32, fragment: str) -> int:
    """Quét các cửa sổ đang hiển thị, tìm cửa sổ có tiêu đề chứa ``fragment``."""
    from ctypes import wintypes

    found: list[int] = []
    EnumWindowsProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def _callback(hwnd, _lparam):  # pragma: no cover - gọi từ Windows API
        try:
            if not user32.IsWindowVisible(hwnd):
                return True
            length = user32.GetWindowTextLengthW(hwnd)
            if length <= 0:
                return True
            buffer = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buffer, length + 1)
            if fragment.lower() in buffer.value.lower():
                found.append(int(hwnd))
                return False
        except Exception:
            pass
        return True

    try:
        user32.EnumWindows(EnumWindowsProc(_callback), 0)
    except Exception:
        pass
    return found[0] if found else 0


def bring_existing_to_front(title: str, fragment: str = "GetInfo v", timeout: float = 1.5) -> bool:
    """Đưa cửa sổ GetInfo đang chạy lên trước. Trả về True nếu tìm thấy."""
    if not IS_WINDOWS:
        return False
    try:
        from ctypes import wintypes

        user32 = ctypes.WinDLL("user32", use_last_error=True)
        user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
        user32.FindWindowW.restype = wintypes.HWND
        user32.IsWindowVisible.argtypes = [wintypes.HWND]
        user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
        user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
        user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
        user32.SetForegroundWindow.argtypes = [wintypes.HWND]
        user32.BringWindowToTop.argtypes = [wintypes.HWND]
        user32.IsIconic.argtypes = [wintypes.HWND]
    except Exception:
        return False

    deadline = time.monotonic() + max(0.0, timeout)
    while True:
        hwnd = 0
        try:
            hwnd = int(user32.FindWindowW(None, title) or 0)
        except Exception:
            hwnd = 0
        if not hwnd:
            hwnd = _find_window_by_title_fragment(user32, fragment)
        if hwnd:
            try:
                if user32.IsIconic(hwnd):
                    user32.ShowWindow(hwnd, SW_RESTORE)
                else:
                    user32.ShowWindow(hwnd, SW_SHOW)
                user32.BringWindowToTop(hwnd)
                user32.SetForegroundWindow(hwnd)
                return True
            except Exception:
                return False
        if time.monotonic() >= deadline:
            return False
        time.sleep(0.12)
