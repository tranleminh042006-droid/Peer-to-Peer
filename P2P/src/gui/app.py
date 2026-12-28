"""Khởi chạy giao diện CustomTkinter và gắn kết MainWindow với ChatController."""

from __future__ import annotations

from controller.chat_controller import ChatController
from gui.main_window import MainWindow
from gui.win_compat import enable_windows_dpi_awareness


class ChatApp:
    """Lớp khởi chạy ứng dụng P2P Chat theo mô hình tách riêng Controller và View."""

    def __init__(self, host: str = "0.0.0.0", port: int = 5000, username: str | None = None) -> None:
        enable_windows_dpi_awareness()

        self.controller = ChatController(host=host, port=port, username=username)
        self.window = MainWindow(
            handlers=self.controller.get_ui_handlers(),
            title=f"P2P Chat — {self.controller.username} (:{self.controller.port})",
        )

        # Gắn ui_root để callback từ thread mạng tự chạy an toàn trên UI main thread
        self.controller.set_ui_root(self.window)

        # Nối tín hiệu từ Controller -> các widget của MainWindow
        self.controller.bind_view(
            on_status_changed=self.window.status_bar.set_status,
            on_notice=self.window.status_bar.show_notice,
            on_peers_updated=self._on_peers_updated,
            on_current_peer_changed=self._on_current_peer_changed,
            on_message_appended=lambda _pid, msg: self.window.chat_box.append_message(msg),
            on_typing_indicator=lambda _pid, name: self.window.chat_box.show_typing(name),
            on_transfers_updated=self.window.transfer_panel.update_transfers,
            on_trust_prompt=self._on_trust_prompt,
        )

        self.window.protocol("WM_DELETE_WINDOW", self._on_close)

    def run(self) -> None:
        self.controller.start()
        local = self.controller.get_local_info()
        self.window.sidebar.set_local_info(
            local["username"],
            local["peer_id"],
            local["fingerprint"],
        )
        self.window.mainloop()

    def _on_peers_updated(self, peers: dict, current_peer_id: str | None) -> None:
        connected = sum(1 for info in peers.values() if info.get("connected"))
        self.window.sidebar.update_peers(peers, current_peer_id)
        self.window.status_bar.set_peer_count(connected, len(peers))

    def _on_current_peer_changed(self, peer_info: dict | None, messages: tuple, latency_ms: float | None) -> None:
        self.window.chat_box.load_peer(peer_info, messages)
        self.window.peer_details.update_peer(peer_info, latency_ms=latency_ms)

    def _on_trust_prompt(self, peer_id: str, peer_name: str, fingerprint: str, trust_state: str) -> None:
        self.window.show_trust_dialog(
            peer_id=peer_id,
            peer_name=peer_name,
            fingerprint=fingerprint,
            trust_state=trust_state,
            on_trust=self.controller.trust_peer,
            on_block=self.controller.block_peer,
        )

    def _on_close(self) -> None:
        try:
            self.controller.stop()
        finally:
            self.window.destroy()