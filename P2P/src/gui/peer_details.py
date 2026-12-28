"""Cột phải: thông tin chi tiết peer, fingerprint TOFU và các nút Tin cậy/Chặn/Ngắt."""

from __future__ import annotations

from typing import Any, Callable

import customtkinter as ctk

from gui.theme import COLORS, FONTS, TRUST_LABELS, WINDOW, get_trust_color


class PeerDetails(ctk.CTkFrame):
    """Panel thông tin bảo mật và thao tác quản lý peer đang chọn."""

    def __init__(
        self,
        master,
        on_trust: Callable[[str], None],
        on_block: Callable[[str], None],
        on_unblock: Callable[[str], None],
        on_disconnect: Callable[[str], None],
        on_reconnect: Callable[[str, int], None],
        **kwargs,
    ) -> None:
        super().__init__(
            master,
            fg_color=COLORS["sidebar"],
            width=WINDOW["details_width"],
            corner_radius=0,
            border_width=1,
            border_color=COLORS["border"],
            **kwargs,
        )
        self.grid_propagate(False)
        self._on_trust = on_trust
        self._on_block = on_block
        self._on_unblock = on_unblock
        self._on_disconnect = on_disconnect
        self._on_reconnect = on_reconnect
        self._peer_info: dict[str, Any] | None = None

        self.content = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.content.pack(fill="both", expand=True, padx=10, pady=10)

        self.update_peer(None)

    def update_peer(self, peer_info: dict[str, Any] | None, latency_ms: float | None = None) -> None:
        self._peer_info = peer_info
        for child in self.content.winfo_children():
            child.destroy()

        if not peer_info:
            ctk.CTkLabel(
                self.content,
                text="Chi tiết Peer",
                font=FONTS["section"],
                text_color=COLORS["text"],
            ).pack(pady=(20, 6))
            ctk.CTkLabel(
                self.content,
                text="Chọn một peer để xem mã xác thực (fingerprint) và trạng thái TOFU.",
                font=FONTS["small"],
                text_color=COLORS["muted"],
                wraplength=220,
                justify="center",
            ).pack(pady=4)
            return

        peer_id = str(peer_info.get("peer_id", ""))
        name = str(peer_info.get("name") or peer_id[:12])
        ip = str(peer_info.get("ip", ""))
        port = peer_info.get("port", "")
        fingerprint = str(peer_info.get("fingerprint") or "Chưa có")
        trust_state = str(peer_info.get("trust_state", "NEW")).upper()
        connected = bool(peer_info.get("connected"))

        # Avatar chữ cái đầu
        avatar = ctk.CTkLabel(
            self.content,
            text=name[:1].upper(),
            font=FONTS["avatar"],
            width=64,
            height=64,
            corner_radius=32,
            fg_color=COLORS["surface_alt"],
            text_color=COLORS["primary"],
        )
        avatar.pack(pady=(12, 8))

        ctk.CTkLabel(self.content, text=name, font=FONTS["section"], text_color=COLORS["text"]).pack()
        ctk.CTkLabel(
            self.content,
            text=TRUST_LABELS.get(trust_state, trust_state),
            font=FONTS["eyebrow"],
            text_color=get_trust_color(trust_state),
        ).pack(pady=(2, 12))

        # Khối thông số
        self._add_info_row("Trạng thái", "Đang kết nối" if connected else "Ngoại tuyến")
        self._add_info_row("Địa chỉ", f"{ip}:{port}" if ip else "Không rõ")
        self._add_info_row("Peer ID", peer_id or "--", mono=True)
        self._add_info_row("Fingerprint (SHA-256)", fingerprint, mono=True)
        if latency_ms is not None:
            self._add_info_row("Độ trễ (Ping)", f"{latency_ms:.0f} ms")

        # Các nút hành động
        actions = ctk.CTkFrame(self.content, fg_color="transparent")
        actions.pack(fill="x", pady=(14, 6))

        if trust_state != "TRUSTED":
            ctk.CTkButton(
                actions,
                text="Tin cậy (Trust)",
                fg_color=COLORS["success"],
                text_color="#FFFFFF",
                font=FONTS["text"],
                command=lambda: self._on_trust(peer_id),
            ).pack(fill="x", pady=4)

        if trust_state == "BLOCKED":
            ctk.CTkButton(
                actions,
                text="Bỏ chặn",
                fg_color=COLORS["warning"],
                text_color="#FFFFFF",
                font=FONTS["text"],
                command=lambda: self._on_unblock(peer_id),
            ).pack(fill="x", pady=4)
        else:
            ctk.CTkButton(
                actions,
                text="Chặn Peer",
                fg_color=COLORS["danger"],
                text_color="#FFFFFF",
                font=FONTS["text"],
                command=lambda: self._on_block(peer_id),
            ).pack(fill="x", pady=4)

        if connected:
            ctk.CTkButton(
                actions,
                text="Ngắt kết nối",
                fg_color=COLORS["surface_alt"],
                hover_color=COLORS["peer_selected"],
                text_color=COLORS["text"],
                font=FONTS["text"],
                command=lambda: self._on_disconnect(peer_id),
            ).pack(fill="x", pady=4)
        elif ip and port:
            ctk.CTkButton(
                actions,
                text="Kết nối lại",
                fg_color=COLORS["primary"],
                hover_color=COLORS["primary_hover"],
                font=FONTS["text"],
                command=lambda: self._on_reconnect(ip, int(port)),
            ).pack(fill="x", pady=4)

    def _add_info_row(self, label: str, value: str, mono: bool = False) -> None:
        box = ctk.CTkFrame(
            self.content,
            fg_color=COLORS["surface"],
            corner_radius=8,
            border_width=1,
            border_color=COLORS["border"],
        )
        box.pack(fill="x", pady=4)
        ctk.CTkLabel(box, text=label, font=FONTS["eyebrow"], text_color=COLORS["muted"], anchor="w").pack(
            fill="x", padx=10, pady=(6, 0)
        )
        ctk.CTkLabel(
            box,
            text=value,
            font=FONTS["mono"] if mono else FONTS["small"],
            text_color=COLORS["text"],
            anchor="w",
            justify="left",
            wraplength=220,
        ).pack(fill="x", padx=10, pady=(2, 6))