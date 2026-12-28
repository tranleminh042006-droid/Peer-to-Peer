"""Panel hiển thị tiến độ các phiên gửi/nhận file đang chạy hoặc vừa xong."""

from __future__ import annotations

from typing import Any, Callable

import customtkinter as ctk

from gui.theme import COLORS, FONTS


class TransferPanel(ctk.CTkFrame):
    """Thanh tiến trình truyền file nằm gọn phía dưới khung chat."""

    def __init__(self, master, on_cancel: Callable[[str], None], **kwargs) -> None:
        super().__init__(
            master,
            fg_color=COLORS["header"],
            corner_radius=0,
            border_width=1,
            border_color=COLORS["border"],
            **kwargs,
        )
        self._on_cancel = on_cancel
        self._rows_frame = ctk.CTkFrame(self, fg_color="transparent")
        self._rows_frame.pack(fill="x", padx=12, pady=6)

    def update_transfers(self, transfers: dict[str, dict[str, Any]]) -> None:
        for child in self._rows_frame.winfo_children():
            child.destroy()

        if not transfers:
            self.grid_remove()
            return

        self.grid()
        ctk.CTkLabel(
            self._rows_frame,
            text="TRUYỀN FILE",
            font=FONTS["eyebrow"],
            text_color=COLORS["muted"],
            anchor="w",
        ).pack(fill="x", pady=(0, 4))

        for tid, info in list(transfers.items())[-4:]:
            self._render_row(tid, info)

    def _render_row(self, transfer_id: str, info: dict[str, Any]) -> None:
        filename = str(info.get("filename") or transfer_id[:8])
        direction = "Gửi" if info.get("direction") == "out" else "Nhận"
        percent = max(0, min(100, int(info.get("percent", 0))))
        status = str(info.get("status", "running")).lower()

        row = ctk.CTkFrame(self._rows_frame, fg_color=COLORS["surface"], corner_radius=8)
        row.pack(fill="x", pady=3)
        row.grid_columnconfigure(1, weight=1)

        status_map = {
            "running": f"{percent}%",
            "completed": "Hoàn tất",
            "failed": "Thất bại / Đã hủy",
        }
        title = f"[{direction}] {filename}"
        ctk.CTkLabel(row, text=title, font=FONTS["small"], text_color=COLORS["text"], anchor="w").grid(
            row=0, column=0, padx=10, pady=6, sticky="w"
        )

        bar = ctk.CTkProgressBar(row, height=8, progress_color=COLORS["primary"])
        bar.set(percent / 100.0)
        bar.grid(row=0, column=1, padx=8, pady=6, sticky="ew")

        status_color = COLORS["success"] if status == "completed" else (
            COLORS["danger"] if status == "failed" else COLORS["muted"]
        )
        ctk.CTkLabel(
            row,
            text=status_map.get(status, f"{percent}%"),
            font=FONTS["small"],
            text_color=status_color,
        ).grid(row=0, column=2, padx=8, pady=6)

        if status == "running":
            ctk.CTkButton(
                row,
                text="Hủy",
                width=54,
                height=24,
                font=FONTS["small"],
                fg_color=COLORS["danger"],
                command=lambda t=transfer_id: self._on_cancel(t),
            ).grid(row=0, column=3, padx=(0, 8), pady=4)