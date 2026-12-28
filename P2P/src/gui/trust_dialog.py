"""Hộp thoại xác minh TOFU khi kết nối peer mới (NEW) hoặc phát hiện đổi khóa (MISMATCH)."""

from __future__ import annotations

from typing import Callable

import customtkinter as ctk

from gui.theme import COLORS, FONTS


class TrustDialog(ctk.CTkToplevel):
    """Cửa sổ popup yêu cầu người dùng đối chiếu fingerprint để Tin cậy hoặc Chặn."""

    def __init__(
        self,
        master,
        peer_id: str,
        peer_name: str,
        fingerprint: str,
        trust_state: str,
        on_trust: Callable[[str], None],
        on_block: Callable[[str], None],
    ) -> None:
        super().__init__(master)
        self._peer_id = peer_id
        self._on_trust = on_trust
        self._on_block = on_block

        is_mismatch = str(trust_state).upper() == "MISMATCH"
        self.title("Cảnh báo bảo mật TOFU" if is_mismatch else "Xác minh Peer mới")
        self.geometry("480x310")
        self.resizable(False, False)
        self.configure(fg_color=COLORS["window"])

        # Giữ popup nổi trên cửa sổ chính
        self.transient(master)
        self.grab_set()

        header_color = COLORS["danger"] if is_mismatch else COLORS["warning"]
        heading = "CẢNH BÁO: KHÓA CÔNG KHAI ĐÃ THAY ĐỔI!" if is_mismatch else "Peer mới chưa được xác minh"
        desc = (
            "Fingerprint của peer này khác với lần kết nối trước. Có thể máy kia vừa tạo lại khóa "
            "hoặc đang có tấn công nghe lén (MITM). Hãy đối chiếu kỹ trước khi tin cậy."
            if is_mismatch
            else "Hãy đối chiếu mã Fingerprint bên dưới với người dùng kia trước khi bấm Tin cậy."
        )

        ctk.CTkLabel(self, text=heading, font=FONTS["section"], text_color=header_color).pack(
            padx=20, pady=(18, 6), anchor="w"
        )
        ctk.CTkLabel(
            self,
            text=desc,
            font=FONTS["small"],
            text_color=COLORS["muted"],
            wraplength=440,
            justify="left",
        ).pack(padx=20, pady=(0, 12), anchor="w")

        card = ctk.CTkFrame(
            self,
            fg_color=COLORS["surface"],
            corner_radius=10,
            border_width=1,
            border_color=COLORS["border"],
        )
        card.pack(fill="x", padx=20, pady=4)

        ctk.CTkLabel(card, text=f"Tên: {peer_name}", font=FONTS["text"], text_color=COLORS["text"], anchor="w").pack(
            fill="x", padx=12, pady=(10, 2)
        )
        ctk.CTkLabel(card, text=f"Peer ID: {peer_id}", font=FONTS["small"], text_color=COLORS["muted"], anchor="w").pack(
            fill="x", padx=12, pady=2
        )
        ctk.CTkLabel(
            card,
            text=f"Fingerprint:\n{fingerprint}",
            font=FONTS["mono"],
            text_color=COLORS["primary"],
            justify="left",
            anchor="w",
            wraplength=410,
        ).pack(fill="x", padx=12, pady=(4, 10))

        btn_row = ctk.CTkFrame(self, fg_color="transparent")
        btn_row.pack(fill="x", padx=20, pady=(16, 14))
        btn_row.grid_columnconfigure((0, 1, 2), weight=1)

        ctk.CTkButton(
            btn_row,
            text="Tin cậy",
            fg_color=COLORS["success"],
            text_color="#FFFFFF",
            command=self._accept,
        ).grid(row=0, column=0, padx=4, sticky="ew")

        ctk.CTkButton(
            btn_row,
            text="Chặn",
            fg_color=COLORS["danger"],
            text_color="#FFFFFF",
            command=self._block,
        ).grid(row=0, column=1, padx=4, sticky="ew")

        ctk.CTkButton(
            btn_row,
            text="Để sau",
            fg_color=COLORS["surface_alt"],
            text_color=COLORS["text"],
            command=self.destroy,
        ).grid(row=0, column=2, padx=4, sticky="ew")

    def _accept(self) -> None:
        self._on_trust(self._peer_id)
        self.destroy()

    def _block(self) -> None:
        self._on_block(self._peer_id)
        self.destroy()