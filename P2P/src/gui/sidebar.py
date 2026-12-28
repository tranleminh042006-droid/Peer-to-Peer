"""Cột trái: thông tin bản thân, kết nối thủ công IP:Port, quét LAN và danh sách peer."""

from __future__ import annotations

from typing import Any, Callable

import customtkinter as ctk

from gui.theme import COLORS, FONTS, WINDOW, get_trust_color


class Sidebar(ctk.CTkFrame):
    """Thanh bên trái quản lý danh sách peer và thao tác kết nối."""

    def __init__(
        self,
        master,
        on_select_peer: Callable[[str], None],
        on_connect: Callable[[str, int], None],
        on_discover: Callable[[], None],
        **kwargs,
    ) -> None:
        super().__init__(
            master,
            fg_color=COLORS["sidebar"],
            width=WINDOW["sidebar_width"],
            corner_radius=0,
            border_width=1,
            border_color=COLORS["border"],
            **kwargs,
        )
        self.grid_propagate(False)
        self._on_select_peer = on_select_peer
        self._on_connect = on_connect
        self._on_discover = on_discover
        self._all_peers: dict[str, dict[str, Any]] = {}
        self._current_peer_id: str | None = None

        self.grid_rowconfigure(4, weight=1)
        self.grid_columnconfigure(0, weight=1)

        # 1. Thẻ danh tính của máy mình
        profile_card = ctk.CTkFrame(
            self,
            fg_color=COLORS["surface"],
            corner_radius=10,
            border_width=1,
            border_color=COLORS["border"],
        )
        profile_card.grid(row=0, column=0, sticky="ew", padx=12, pady=(12, 8))

        self.app_title = ctk.CTkLabel(
            profile_card,
            text="P2P Chat",
            font=FONTS["app_title"],
            text_color=COLORS["primary"],
            anchor="w",
        )
        self.app_title.pack(fill="x", padx=12, pady=(8, 0))

        self.local_name_label = ctk.CTkLabel(
            profile_card,
            text="Đang khởi tạo...",
            font=FONTS["text"],
            text_color=COLORS["text"],
            anchor="w",
        )
        self.local_name_label.pack(fill="x", padx=12, pady=(2, 0))

        self.local_fp_label = ctk.CTkLabel(
            profile_card,
            text="FP: --",
            font=FONTS["small"],
            text_color=COLORS["muted"],
            anchor="w",
        )
        self.local_fp_label.pack(fill="x", padx=12, pady=(0, 8))

        # 2. Kết nối thủ công + Quét LAN
        conn_card = ctk.CTkFrame(self, fg_color="transparent")
        conn_card.grid(row=1, column=0, sticky="ew", padx=12, pady=4)
        conn_card.grid_columnconfigure(0, weight=3)
        conn_card.grid_columnconfigure(1, weight=2)

        self.ip_entry = ctk.CTkEntry(
            conn_card,
            placeholder_text="IP (vd 127.0.0.1)",
            font=FONTS["small"],
            height=32,
        )
        self.ip_entry.insert(0, "127.0.0.1")
        self.ip_entry.grid(row=0, column=0, sticky="ew", padx=(0, 4))

        self.port_entry = ctk.CTkEntry(
            conn_card,
            placeholder_text="Port",
            font=FONTS["small"],
            height=32,
        )
        self.port_entry.insert(0, "5001")
        self.port_entry.grid(row=0, column=1, sticky="ew")

        btn_row = ctk.CTkFrame(conn_card, fg_color="transparent")
        btn_row.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        btn_row.grid_columnconfigure((0, 1), weight=1)

        ctk.CTkButton(
            btn_row,
            text="Kết nối",
            height=32,
            font=FONTS["text"],
            fg_color=COLORS["primary"],
            hover_color=COLORS["primary_hover"],
            command=self._handle_connect,
        ).grid(row=0, column=0, sticky="ew", padx=(0, 4))

        ctk.CTkButton(
            btn_row,
            text="Quét LAN",
            height=32,
            font=FONTS["text"],
            fg_color=COLORS["surface_alt"],
            hover_color=COLORS["peer_selected"],
            text_color=COLORS["text"],
            command=self._on_discover,
        ).grid(row=0, column=1, sticky="ew", padx=(4, 0))

        # 3. Thanh tìm kiếm peer
        self.search_entry = ctk.CTkEntry(
            self,
            placeholder_text="Tìm peer theo tên hoặc IP...",
            font=FONTS["small"],
            height=30,
        )
        self.search_entry.grid(row=2, column=0, sticky="ew", padx=12, pady=(8, 4))
        self.search_entry.bind("<KeyRelease>", lambda _e: self._render_list())

        ctk.CTkLabel(
            self,
            text="DANH SÁCH PEER",
            font=FONTS["eyebrow"],
            text_color=COLORS["muted"],
            anchor="w",
        ).grid(row=3, column=0, sticky="ew", padx=14, pady=(6, 2))

        # 4. Danh sách peer cuộn được
        self.peer_list = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.peer_list.grid(row=4, column=0, sticky="nsew", padx=8, pady=(0, 8))

    def set_local_info(self, username: str, peer_id: str, fingerprint: str) -> None:
        self.local_name_label.configure(text=f"{username} ({peer_id[:8]})")
        short_fp = fingerprint[:23] + "..." if len(fingerprint) > 23 else fingerprint
        self.local_fp_label.configure(text=f"FP: {short_fp}")

    def update_peers(self, peers: dict[str, dict[str, Any]], current_peer_id: str | None) -> None:
        self._all_peers = peers
        self._current_peer_id = current_peer_id
        self._render_list()

    def _render_list(self) -> None:
        for child in self.peer_list.winfo_children():
            child.destroy()

        keyword = self.search_entry.get().strip().lower()
        items = sorted(
            self._all_peers.items(),
            key=lambda kv: (not bool(kv[1].get("connected")), str(kv[1].get("name", "")).lower()),
        )

        visible = 0
        for peer_id, info in items:
            name = str(info.get("name") or peer_id[:12])
            ip = str(info.get("ip", ""))
            port = info.get("port", "")
            if keyword and keyword not in name.lower() and keyword not in ip.lower() and keyword not in peer_id.lower():
                continue
            visible += 1
            self._create_peer_row(peer_id, name, f"{ip}:{port}" if ip else peer_id[:12], info)

        if visible == 0:
            ctk.CTkLabel(
                self.peer_list,
                text="Chưa có peer nào.\nBấm Quét LAN hoặc nhập IP:Port.",
                font=FONTS["small"],
                text_color=COLORS["muted"],
                justify="center",
            ).pack(pady=24)

    def _create_peer_row(self, peer_id: str, name: str, subtitle: str, info: dict[str, Any]) -> None:
        selected = peer_id == self._current_peer_id
        connected = bool(info.get("connected"))
        trust_state = str(info.get("trust_state", "NEW")).upper()

        row = ctk.CTkFrame(
            self.peer_list,
            fg_color=COLORS["peer_selected"] if selected else COLORS["surface"],
            corner_radius=10,
            border_width=1,
            border_color=COLORS["primary"] if selected else COLORS["border"],
        )
        row.pack(fill="x", padx=2, pady=4)

        dot_color = COLORS["success"] if connected else COLORS["muted"]
        top_line = ctk.CTkFrame(row, fg_color="transparent")
        top_line.pack(fill="x", padx=10, pady=(6, 0))

        ctk.CTkLabel(top_line, text="●", font=FONTS["small"], text_color=dot_color, width=14).pack(side="left")
        name_lbl = ctk.CTkLabel(
            top_line,
            text=name,
            font=FONTS["text"],
            text_color=COLORS["text"],
            anchor="w",
        )
        name_lbl.pack(side="left", fill="x", expand=True)

        trust_lbl = ctk.CTkLabel(
            top_line,
            text=trust_state,
            font=FONTS["eyebrow"],
            text_color=get_trust_color(trust_state),
        )
        trust_lbl.pack(side="right")

        sub_lbl = ctk.CTkLabel(
            row,
            text=subtitle,
            font=FONTS["small"],
            text_color=COLORS["muted"],
            anchor="w",
        )
        sub_lbl.pack(fill="x", padx=24, pady=(0, 6))

        for widget in (row, top_line, name_lbl, trust_lbl, sub_lbl):
            widget.bind("<Button-1>", lambda _e, pid=peer_id: self._on_select_peer(pid))

    def _handle_connect(self) -> None:
        ip = self.ip_entry.get().strip()
        raw_port = self.port_entry.get().strip()
        if not ip or not raw_port.isdigit():
            return
        self._on_connect(ip, int(raw_port))