"""Cửa sổ chính ghép 3 cột (Sidebar, ChatBox + TransferPanel, PeerDetails) và StatusBar."""

from __future__ import annotations

from typing import Any, Callable

import customtkinter as ctk

from gui.chat_box import ChatBox
from gui.peer_details import PeerDetails
from gui.sidebar import Sidebar
from gui.status_bar import StatusBar
from gui.theme import COLORS, WINDOW, apply_theme
from gui.transfer_panel import TransferPanel
from gui.trust_dialog import TrustDialog
from gui.win_compat import configure_window


class MainWindow(ctk.CTk):
    """Giao diện chính của ứng dụng P2P Chat."""

    def __init__(self, handlers: dict[str, Callable], title: str | None = None) -> None:
        apply_theme()
        super().__init__()
        configure_window(self)

        self.title(title or WINDOW["title"])
        self.geometry(f"{WINDOW['width']}x{WINDOW['height']}")
        self.minsize(WINDOW["min_width"], WINDOW["min_height"])
        self.configure(fg_color=COLORS["window"])

        self.grid_rowconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=0)
        self.grid_columnconfigure(0, weight=0)
        self.grid_columnconfigure(1, weight=1)
        self.grid_columnconfigure(2, weight=0)

        # Cột trái: danh sách peer
        self.sidebar = Sidebar(
            self,
            on_select_peer=handlers["select_peer"],
            on_connect=handlers["connect"],
            on_discover=handlers["discover"],
        )
        self.sidebar.grid(row=0, column=0, sticky="nsew")

        # Cột giữa: khung chat + bảng tiến trình truyền file
        center = ctk.CTkFrame(self, fg_color=COLORS["chat"], corner_radius=0)
        center.grid(row=0, column=1, sticky="nsew")
        center.grid_rowconfigure(0, weight=1)
        center.grid_rowconfigure(1, weight=0)
        center.grid_columnconfigure(0, weight=1)

        self.chat_box = ChatBox(
            center,
            on_send_message=handlers["send_message"],
            on_send_file=handlers["send_file"],
            on_typing=handlers.get("typing"),
        )
        self.chat_box.grid(row=0, column=0, sticky="nsew")

        self.transfer_panel = TransferPanel(center, on_cancel=handlers["cancel_transfer"])
        self.transfer_panel.grid(row=1, column=0, sticky="ew")
        self.transfer_panel.grid_remove()

        # Cột phải: chi tiết bảo mật của peer
        self.peer_details = PeerDetails(
            self,
            on_trust=handlers["trust"],
            on_block=handlers["block"],
            on_unblock=handlers["unblock"],
            on_disconnect=handlers["disconnect"],
            on_reconnect=handlers["connect"],
        )
        self.peer_details.grid(row=0, column=2, sticky="nsew")

        # Đáy cửa sổ: thanh trạng thái
        self.status_bar = StatusBar(self)
        self.status_bar.grid(row=1, column=0, columnspan=3, sticky="ew")

        self._active_trust_dialog: TrustDialog | None = None

    def show_trust_dialog(
        self,
        peer_id: str,
        peer_name: str,
        fingerprint: str,
        trust_state: str,
        on_trust: Callable[[str], None],
        on_block: Callable[[str], None],
    ) -> None:
        if self._active_trust_dialog is not None and self._active_trust_dialog.winfo_exists():
            self._active_trust_dialog.destroy()
        self._active_trust_dialog = TrustDialog(
            self,
            peer_id=peer_id,
            peer_name=peer_name,
            fingerprint=fingerprint,
            trust_state=trust_state,
            on_trust=on_trust,
            on_block=on_block,
        )