"""Thanh trạng thái dưới cùng: cổng lắng nghe, số peer, thông báo và đổi Light/Dark."""

from __future__ import annotations

import customtkinter as ctk

from gui.theme import COLORS, DEFAULT_APPEARANCE_MODE, FONTS


class StatusBar(ctk.CTkFrame):
    """Thanh trạng thái toàn cửa sổ."""

    def __init__(self, master, **kwargs) -> None:
        super().__init__(
            master,
            fg_color=COLORS["header"],
            height=34,
            corner_radius=0,
            border_width=1,
            border_color=COLORS["border"],
            **kwargs,
        )
        self.grid_columnconfigure(1, weight=1)

        self._mode = DEFAULT_APPEARANCE_MODE

        self.status_label = ctk.CTkLabel(
            self,
            text="Đang khởi động...",
            font=FONTS["small"],
            text_color=COLORS["muted"],
            anchor="w",
        )
        self.status_label.grid(row=0, column=0, padx=14, pady=4, sticky="w")

        self.notice_label = ctk.CTkLabel(
            self,
            text="",
            font=FONTS["small"],
            text_color=COLORS["warning"],
            anchor="center",
        )
        self.notice_label.grid(row=0, column=1, padx=8, pady=4, sticky="ew")

        self.peer_count_label = ctk.CTkLabel(
            self,
            text="Peer: 0 online / 0",
            font=FONTS["small"],
            text_color=COLORS["muted"],
            anchor="e",
        )
        self.peer_count_label.grid(row=0, column=2, padx=10, pady=4, sticky="e")

        self.theme_btn = ctk.CTkButton(
            self,
            text="Chế độ Tối",
            width=92,
            height=24,
            font=FONTS["small"],
            fg_color=COLORS["surface_alt"],
            hover_color=COLORS["peer_selected"],
            text_color=COLORS["text"],
            command=self._toggle_theme,
        )
        self.theme_btn.grid(row=0, column=3, padx=(4, 12), pady=4)

    def set_status(self, text: str, level: str = "info") -> None:
        color_map = {
            "success": COLORS["success"],
            "warning": COLORS["warning"],
            "error": COLORS["danger"],
            "info": COLORS["muted"],
        }
        self.status_label.configure(text=text, text_color=color_map.get(level, COLORS["muted"]))

    def show_notice(self, text: str, level: str = "warning", duration_ms: int = 5000) -> None:
        color = COLORS["danger"] if level == "error" else (
            COLORS["success"] if level == "success" else COLORS["warning"]
        )
        self.notice_label.configure(text=text, text_color=color)
        if duration_ms > 0:
            self.after(duration_ms, lambda: self.notice_label.configure(text=""))

    def set_peer_count(self, connected: int, total: int) -> None:
        self.peer_count_label.configure(text=f"Peer: {connected} online / {total}")

    def _toggle_theme(self) -> None:
        self._mode = "Dark" if self._mode == "Light" else "Light"
        ctk.set_appearance_mode(self._mode)
        self.theme_btn.configure(text="Chế độ Sáng" if self._mode == "Dark" else "Chế độ Tối")