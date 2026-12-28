"""ChatController — lớp điều phối trung tâm giữa P2PNode, UIState và GUI."""

from __future__ import annotations

import logging
import os
import time
from typing import Any, Callable

from gui.ui_state import UIState
from network.node import P2PNode

logger = logging.getLogger(__name__)


class ChatController:
    """Điều phối luồng dữ liệu hai chiều giữa tầng mạng (P2PNode) và giao diện (GUI).

    Trách nhiệm chính:
    - Khởi tạo và quản lý vòng đời P2PNode (start / stop / connect / disconnect).
    - Nhận toàn bộ callback từ P2PNode, chuẩn hóa dữ liệu và cập nhật UIState.
    - Xử lý mọi thao tác từ người dùng trên GUI (chọn peer, gửi tin, gửi file,
      xác minh TOFU, chặn/bỏ chặn) rồi thông báo cho lớp View vẽ lại.
    """

    def __init__(
        self,
        host: str = "0.0.0.0",
        port: int = 5000,
        username: str | None = None,
        *,
        state: UIState | None = None,
        ui_root: Any = None,
        node: P2PNode | None = None,
        contact_book: Any = None,
    ) -> None:
        self.host = host
        self.port = int(port)
        self.username = username or f"User-{self.port}"
        self.state = state or UIState()
        self.contact_book = contact_book
        self._ui_root = ui_root

        # Các hàm cập nhật giao diện do View (MainWindow / ChatApp) đăng ký
        self._view_callbacks: dict[str, Callable[..., Any]] = {}

        # Khởi tạo P2PNode với trọn bộ callback theo interface đã chốt trong node.py
        if node is not None:
            self.node = node
        else:
            self.node = P2PNode(
                host=self.host,
                port=self.port,
                username=self.username,
                ui_root=ui_root,
                on_peer_discovered=self.on_peer_discovered,
                on_message_received=self.on_message_received,
                on_transfer_progress=self.on_transfer_progress,
                on_transfer_complete=self.on_transfer_complete,
                on_trust_required=self.on_trust_required,
                on_error=self.on_error,
                on_connected=self.on_connected,
                on_disconnect=self.on_disconnect,
            )

        # Gắn thêm các callback phụ của P2PNode
        self.node.on_transfer_started = self.on_transfer_started
        self.node.on_message_status = self.on_message_status
        self.node.on_typing = self.on_typing

    # ------------------------------------------------------------------
    # Gắn kết với tầng Giao diện (View)
    # ------------------------------------------------------------------

    def set_ui_root(self, ui_root: Any) -> None:
        """Gắn cửa sổ customtkinter để P2PNode đẩy callback về main thread an toàn."""
        self._ui_root = ui_root
        if hasattr(self.node, "set_ui_root"):
            self.node.set_ui_root(ui_root)

    def bind_view(self, **callbacks: Callable[..., Any]) -> None:
        """Đăng ký các hàm render của GUI.

        Các tên callback hỗ trợ:
        - on_status_changed(text: str, level: str)
        - on_notice(text: str, level: str)
        - on_peers_updated(peers: dict, current_peer_id: str | None)
        - on_current_peer_changed(peer_info: dict | None, messages: tuple, latency_ms: float | None)
        - on_message_appended(peer_id: str, message: dict)
        - on_typing_indicator(peer_id: str, peer_name: str)
        - on_transfers_updated(transfers: dict)
        - on_trust_prompt(peer_id: str, peer_name: str, fingerprint: str, trust_state: str)
        """
        for name, fn in callbacks.items():
            if callable(fn):
                self._view_callbacks[name] = fn

    def get_ui_handlers(self) -> dict[str, Callable[..., Any]]:
        """Trả về bộ handler chuẩn để truyền trực tiếp vào MainWindow(handlers=...)."""
        return {
            "select_peer": self.select_peer,
            "connect": self.connect,
            "discover": self.discover_peers,
            "send_message": self.send_message_to_current,
            "send_file": self.send_file_to_current,
            "cancel_transfer": self.cancel_transfer,
            "trust": self.trust_peer,
            "block": self.block_peer,
            "unblock": self.unblock_peer,
            "disconnect": self.disconnect,
            "typing": self.notify_typing,
        }

    def _emit(self, name: str, *args: Any) -> None:
        cb = self._view_callbacks.get(name)
        if cb is None:
            return
        try:
            cb(*args)
        except Exception:
            logger.exception("[CONTROLLER] Lỗi khi gọi view callback %s", name)

    # ------------------------------------------------------------------
    # Vòng đời ứng dụng (Start / Stop) & thông tin cục bộ
    # ------------------------------------------------------------------

    def start(self) -> bool:
        """Khởi động node mạng và nạp danh sách peer ban đầu vào UIState."""
        ok = bool(self.node.start())
        if ok:
            self.state.set_connection_status("LISTENING")
            self._emit("on_status_changed", f"Đang lắng nghe trên {self.host}:{self.port}", "success")
        else:
            self.state.set_connection_status("ERROR")
            self._emit("on_status_changed", f"Không thể mở cổng {self.port}", "error")

        for peer_info in self.node.get_peers() or []:
            pid = peer_info.get("peer_id")
            if pid:
                self.state.add_peer(pid, peer_info)

        self._notify_peers_updated()
        return ok

    def stop(self) -> None:
        """Dừng node mạng an toàn và đặt lại trạng thái kết nối."""
        try:
            self.node.stop()
        finally:
            self.state.set_connection_status("DISCONNECTED")

    def get_local_info(self) -> dict[str, Any]:
        """Trả về thông tin danh tính của node hiện tại cho Sidebar/Header."""
        return {
            "username": self.username,
            "host": self.host,
            "port": self.port,
            "peer_id": self.node.get_local_peer_id(),
            "fingerprint": self.node.get_local_fingerprint(),
        }

    # ------------------------------------------------------------------
    # Hành động từ GUI -> gọi xuống P2PNode
    # ------------------------------------------------------------------

    def select_peer(self, peer_id: str | None) -> None:
        """Chọn peer đang xem và tự động nạp lịch sử chat từ node nếu chưa có trên RAM."""
        if peer_id is None:
            self.state.set_current_peer(None)
            self._notify_peers_updated()
            self._notify_current_peer()
            return

        if peer_id not in self.state.peers:
            self._emit("on_notice", "Peer không còn trong danh sách.", "warning")
            return

        self.state.set_current_peer(peer_id)

        if not self.state.get_messages(peer_id) and hasattr(self.node, "get_history"):
            raw_history = self.node.get_history(peer_id=peer_id, limit=200) or []
            normalized = [self._normalize_history_item(item) for item in raw_history]
            self.state.set_messages(peer_id, normalized)

        self._notify_peers_updated()
        self._notify_current_peer()

    def connect(self, ip: str, port: int) -> bool:
        """Chủ động kết nối tới ip:port."""
        ip = str(ip).strip()
        try:
            port_num = int(port)
        except (TypeError, ValueError):
            self._emit("on_notice", "Cổng kết nối không hợp lệ.", "error")
            return False

        self._emit("on_notice", f"Đang kết nối tới {ip}:{port_num}...", "info")
        ok = bool(self.node.connect(ip, port_num))
        if not ok:
            self._emit("on_notice", "Địa chỉ IP hoặc Port không hợp lệ.", "error")
        return ok

    def disconnect(self, peer_id: str) -> bool:
        """Ngắt kết nối hiện tại với peer_id."""
        if not peer_id:
            return False
        ok = bool(self.node.disconnect(peer_id))
        if ok:
            self._emit("on_notice", "Đã ngắt kết nối với peer.", "info")
        else:
            self._emit("on_notice", "Peer này hiện không có kết nối đang hoạt động.", "warning")
        return ok

    def discover_peers(self) -> None:
        """Gửi gói broadcast quét các peer cùng mạng LAN."""
        if hasattr(self.node, "discover_peers"):
            self.node.discover_peers()
        self._emit("on_notice", "Đang quét các máy cùng mạng LAN...", "info")

    def send_message(self, peer_id: str, text: str) -> bool:
        """Gửi tin nhắn tới peer_id và cập nhật ngay lên khung chat."""
        cleaned = str(text).strip()
        if not peer_id or not cleaned:
            return False

        if self.state.get_trust_status(peer_id) == "BLOCKED":
            self._emit("on_notice", "Không thể gửi tin vì peer này đang bị chặn.", "error")
            return False

        message_id = ""
        if hasattr(self.node, "send_to_peer"):
            status, mid = self.node.send_to_peer(peer_id, cleaned)
            if status == "blocked":
                self._emit("on_notice", "Người này đang bị chặn.", "error")
                return False
            if status == "failed":
                self._emit("on_notice", "Không gửi được tin nhắn (quá dài hoặc hàng đợi đã đầy).", "error")
                return False
            message_id = mid or ""
        else:
            ok = bool(self.node.send_message(peer_id, cleaned))
            if not ok:
                return False
            peer = self.state.get_peer(peer_id) or {}
            status = "sent" if peer.get("connected") else "queued"

        msg = self._build_message(
            direction="out",
            sender_name=self.username,
            text=cleaned,
            timestamp=time.time(),
            status=status,
            message_id=message_id,
        )
        self.state.add_message(peer_id, msg)

        if self.state.current_peer_id == peer_id:
            self._emit("on_message_appended", peer_id, msg)
        return True

    def send_message_to_current(self, text: str) -> bool:
        """Gửi tin nhắn tới peer đang mở trên cửa sổ chat."""
        if not self.state.current_peer_id:
            self._emit("on_notice", "Hãy chọn một peer trước khi nhắn tin.", "warning")
            return False
        return self.send_message(self.state.current_peer_id, text)

    def send_file(self, peer_id: str, filepath: str) -> str | None:
        """Gửi file tới peer_id; trả về transfer_id nếu bắt đầu thành công."""
        if not peer_id or not filepath:
            return None
        tid = self.node.send_file(peer_id, filepath)
        if not tid:
            self._emit("on_notice", "Không thể gửi file (hãy đảm bảo peer đang online).", "error")
        return tid

    def send_file_to_current(self, filepath: str) -> str | None:
        """Gửi file tới peer đang mở trên cửa sổ chat."""
        if not self.state.current_peer_id:
            self._emit("on_notice", "Hãy chọn một peer trước khi gửi file.", "warning")
            return None
        return self.send_file(self.state.current_peer_id, filepath)

    def cancel_transfer(self, transfer_id: str) -> bool:
        """Hủy một phiên gửi/nhận file đang chạy."""
        if not transfer_id:
            return False
        ok = bool(self.node.cancel_transfer(transfer_id))
        if ok:
            self.state.update_transfer(transfer_id, {"status": "failed"})
            self._emit("on_transfers_updated", self.state.get_transfer() or {})
        return ok

    def trust_peer(self, peer_id: str) -> bool:
        """Xác nhận tin cậy (TRUSTED) cho peer theo cơ chế TOFU."""
        if not peer_id:
            return False
        ok = bool(self.node.trust_peer(peer_id))
        if ok:
            self.state.update_trust_status(peer_id, "TRUSTED")
            self._notify_peers_updated()
            if self.state.current_peer_id == peer_id:
                self._notify_current_peer()
            self._emit("on_notice", "Đã đánh dấu Tin cậy cho peer.", "success")
        return ok

    def block_peer(self, peer_id: str) -> bool:
        """Chặn peer và ngắt kết nối hiện tại."""
        if not peer_id:
            return False
        ok = bool(self.node.block_peer(peer_id))
        if ok:
            self.state.update_trust_status(peer_id, "BLOCKED")
            self._notify_peers_updated()
            if self.state.current_peer_id == peer_id:
                self._notify_current_peer()
            self._emit("on_notice", "Đã chặn peer.", "warning")
        return ok

    def unblock_peer(self, peer_id: str) -> bool:
        """Bỏ chặn peer và đưa về trạng thái NEW để xác minh lại."""
        if not peer_id or not hasattr(self.node, "unblock_peer"):
            return False
        ok = bool(self.node.unblock_peer(peer_id))
        if ok:
            self.state.update_trust_status(peer_id, "NEW")
            self._notify_peers_updated()
            if self.state.current_peer_id == peer_id:
                self._notify_current_peer()
            self._emit("on_notice", "Đã bỏ chặn peer.", "info")
        return ok

    def notify_typing(self) -> None:
        """Gửi tín hiệu đang gõ tới peer đang mở."""
        if self.state.current_peer_id and hasattr(self.node, "send_typing"):
            self.node.send_typing(self.state.current_peer_id)

    # ------------------------------------------------------------------
    # Callback từ P2PNode đẩy lên (đã chạy trên UI main thread nếu có ui_root)
    # ------------------------------------------------------------------

    def on_peer_discovered(self, peer_info: dict[str, Any]) -> None:
        peer_id = peer_info.get("peer_id")
        if not peer_id:
            return

        self.state.add_peer(peer_id, peer_info)
        self._save_contact_metadata(peer_id, peer_info)

        self._notify_peers_updated()
        if self.state.current_peer_id == peer_id:
            self._notify_current_peer()

    def on_connected(self, peer_id: str, tcp_addr: str) -> None:
        self._emit("on_notice", f"Đã kết nối bảo mật với {tcp_addr}", "success")
        if self.state.current_peer_id == peer_id:
            self._notify_current_peer()

    def on_disconnect(self, tcp_addr: str) -> None:
        self._emit("on_notice", f"Ngắt kết nối: {tcp_addr}", "warning")
        self._notify_peers_updated()
        if self.state.current_peer_id:
            self._notify_current_peer()

    def on_message_received(self, peer_id: str, text: str, timestamp: float) -> None:
        if not peer_id:
            return
        peer = self.state.get_peer(peer_id) or {}
        sender_name = str(peer.get("name") or peer_id[:12])
        msg = self._build_message(
            direction="in",
            sender_name=sender_name,
            text=text,
            timestamp=timestamp,
            status="received",
        )
        self.state.add_message(peer_id, msg)

        if self.state.current_peer_id == peer_id:
            self._emit("on_message_appended", peer_id, msg)
        else:
            self._emit("on_notice", f"Tin nhắn mới từ {sender_name}", "info")

    def on_message_status(self, peer_id: str, message_id: str, status: str) -> None:
        if self.state.update_message_status(peer_id, message_id, status):
            if self.state.current_peer_id == peer_id:
                self._notify_current_peer()

    def on_typing(self, peer_id: str) -> None:
        if self.state.current_peer_id == peer_id:
            peer = self.state.get_peer(peer_id) or {}
            peer_name = str(peer.get("name") or peer_id[:12])
            self._emit("on_typing_indicator", peer_id, peer_name)

    def on_transfer_started(
        self, transfer_id: str, peer_id: str, filename: str, size: int, direction: str
    ) -> None:
        self.state.update_transfer(
            transfer_id,
            {
                "peer_id": peer_id,
                "filename": filename,
                "size": size,
                "direction": direction,
                "percent": 0,
                "status": "running",
            },
        )
        self._emit("on_transfers_updated", self.state.get_transfer() or {})

    def on_transfer_progress(self, transfer_id: str, percent: int) -> None:
        self.state.update_transfer(
            transfer_id,
            {"percent": max(0, min(100, int(percent))), "status": "running"},
        )
        self._emit("on_transfers_updated", self.state.get_transfer() or {})

    def on_transfer_complete(self, transfer_id: str, filepath: str, success: bool) -> None:
        self.state.update_transfer(
            transfer_id,
            {
                "filepath": filepath,
                "percent": 100 if success else 0,
                "status": "completed" if success else "failed",
            },
        )
        self._emit("on_transfers_updated", self.state.get_transfer() or {})

        fname = os.path.basename(filepath) if filepath else transfer_id[:8]
        if success:
            self._emit("on_notice", f"Truyền file thành công: {fname}", "success")
        else:
            self._emit("on_notice", f"Truyền file bị hủy/lỗi: {fname}", "error")

    def on_trust_required(self, peer_id: str, fingerprint: str, trust_state: str) -> None:
        peer = self.state.get_peer(peer_id) or {}
        peer_name = str(peer.get("name") or peer_id[:12])
        self._emit("on_trust_prompt", peer_id, peer_name, fingerprint, trust_state)

    def on_error(self, message: str) -> None:
        self._emit("on_notice", str(message), "error")

    # ------------------------------------------------------------------
    # Hàm tiện ích nội bộ
    # ------------------------------------------------------------------

    def _notify_peers_updated(self) -> None:
        self._emit("on_peers_updated", self.state.get_peers(), self.state.current_peer_id)

    def _notify_current_peer(self) -> None:
        pid = self.state.current_peer_id
        peer_info = self.state.get_peer(pid) if pid else None
        messages = self.state.get_messages(pid) if pid else ()
        latency = self.node.get_latency(pid) if (pid and hasattr(self.node, "get_latency")) else None
        self._emit("on_current_peer_changed", peer_info, messages, latency)

    def _save_contact_metadata(self, peer_id: str, peer_info: dict[str, Any]) -> None:
        """Tùy chọn: đồng bộ thông tin peer vào ContactBook nếu được truyền vào."""
        if self.contact_book is None or not hasattr(self.contact_book, "upsert"):
            return
        try:
            ip = peer_info.get("ip")
            port = peer_info.get("port")
            address = f"{ip}:{port}" if ip and port else None
            self.contact_book.upsert(
                peer_id,
                username=peer_info.get("name"),
                address=address,
                fingerprint=peer_info.get("fingerprint", ""),
                trust_state=peer_info.get("trust_state", "NEW"),
            )
        except Exception:
            logger.debug("[CONTROLLER] Không thể lưu contact_book cho %s", peer_id[:12])

    @staticmethod
    def _build_message(
        *,
        direction: str,
        sender_name: str,
        text: str,
        timestamp: float,
        status: str,
        message_id: str = "",
    ) -> dict[str, Any]:
        """Tạo dict tin nhắn thống nhất, tương thích cả ChatBubble lẫn history của node.py."""
        return {
            "message_id": message_id,
            "id": message_id,
            "direction": direction,
            "sender_name": sender_name,
            "sender": sender_name,
            "text": text,
            "content": text,
            "timestamp": timestamp,
            "ts": timestamp,
            "status": status,
        }

    def _normalize_history_item(self, item: dict[str, Any]) -> dict[str, Any]:
        """Chuyển bản ghi từ node.get_history() về cùng định dạng với tin nhắn mới."""
        return self._build_message(
            direction=str(item.get("direction", "in")),
            sender_name=str(item.get("sender_name") or item.get("sender") or "Peer"),
            text=str(item.get("text") or item.get("content") or ""),
            timestamp=float(item.get("timestamp") or item.get("ts") or 0.0),
            status=str(item.get("status", "")),
            message_id=str(item.get("message_id") or item.get("id") or ""),
        )