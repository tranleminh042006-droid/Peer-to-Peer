"""Cấu hình màu sắc, font chữ và kích thước dùng chung cho GUI."""

from __future__ import annotations

import customtkinter as ctk

COLORS = {
    # background
    "window": ("#F4F8FF", "#101827"),
    "header": ("#FFFFFF", "#172338"),
    "sidebar": ("#F8FAFF", "#18263B"),
    "chat": ("#EEF4FF", "#111C2E"),

    # panel
    "surface": ("#FFFFFF", "#1B2A41"),
    "surface_alt": ("#E5EDFF", "#293B56"),
    "peer_selected": ("#DDEBFF", "#2C4566"),
    "border": ("#D7E3F5", "#354966"),

    # text
    "text": ("#17253A", "#F4F7FF"),
    "muted": ("#63748D", "#A8B8D0"),

    # primary
    "primary": ("#3978F6", "#5B91FF"),
    "primary_hover": ("#2865E0", "#76A4FF"),

    # message
    "accent": ("#DDF7EE", "#244B4B"),
    "accent_text": ("#087E69", "#8DE8CE"),
    "sent_bubble": ("#DCE8FF", "#254D87"),
    "received_bubble": ("#FFFFFF", "#21334A"),

    # status
    "success": ("#07866F", "#57D6B5"),
    "warning": ("#B96A11", "#FFC36A"),
    "danger": ("#C4455C", "#FF8392"),
}

FONTS = {
    "app_title": ("Segoe UI", 17, "bold"),
    "section": ("Segoe UI", 14, "bold"),
    "eyebrow": ("Segoe UI", 10, "bold"),
    "text": ("Segoe UI", 12),
    "message": ("Segoe UI", 12),
    "avatar": ("Segoe UI", 25, "bold"),
    "small": ("Segoe UI", 10),
    "mono": ("Consolas", 11),
}

WINDOW = {
    "title": "P2P Chat",
    "width": 1360,
    "height": 820,
    "min_width": 1060,
    "min_height": 660,
    "sidebar_width": 280,
    "details_width": 280,
}

DEFAULT_APPEARANCE_MODE = "Light"
DEFAULT_COLOR_THEME = "blue"

TRUST_LABELS = {
    "NEW": "Mới (Chưa xác minh)",
    "TRUSTED": "Đã tin cậy",
    "VERIFIED": "Đã xác minh",
    "MISMATCH": "Cảnh báo đổi khóa!",
    "BLOCKED": "Đã chặn",
}


def apply_theme(mode: str | None = None) -> None:
    """Khởi tạo giao diện CustomTkinter theo theme mặc định."""
    ctk.set_appearance_mode(mode or DEFAULT_APPEARANCE_MODE)
    ctk.set_default_color_theme(DEFAULT_COLOR_THEME)


def get_trust_color(status: str) -> tuple[str, str]:
    """Trả về cặp màu (Light, Dark) tương ứng trạng thái TOFU."""
    key = str(status or "NEW").strip().upper()
    if key in ("TRUSTED", "VERIFIED"):
        return COLORS["success"]
    if key in ("MISMATCH", "BLOCKED"):
        return COLORS["danger"]
    return COLORS["warning"]