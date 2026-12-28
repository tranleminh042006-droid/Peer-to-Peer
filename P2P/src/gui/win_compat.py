"""Hỗ trợ hiển thị sắc nét (High-DPI) và icon taskbar trên Windows."""

from __future__ import annotations

import ctypes
import sys


def enable_windows_dpi_awareness(app_id: str = "P2PChat.SecureMessenger.1.0") -> None:
    """Bật nhận diện DPI trên Windows để chữ/giao diện không bị mờ."""
    if sys.platform != "win32":
        return

    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass

    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)
    except Exception:
        pass


def configure_window(root) -> None:
    """Áp dụng tinh chỉnh bổ sung cho cửa sổ gốc nếu cần."""
    if sys.platform != "win32":
        return
    try:
        root.update_idletasks()
    except Exception:
        pass