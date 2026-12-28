"""Lưu trữ trạng thái giao diện (RAM) dùng chung cho thư mục gui/."""

from __future__ import annotations

from typing import Any


class UIState:
    """Quản lý trạng thái tạm thời của GUI (peer, tin nhắn, trust, truyền file)."""

    # Các trạng thái Trust hợp lệ (khớp với tofu_engine.py và node.py)
    TRUST_STATES = frozenset({
        "NEW",
        "TRUSTED",
        "VERIFIED",
        "MISMATCH",
        "BLOCKED",
    })

    def __init__(self) -> None:
        # Peer đang được mở trong cửa sổ chat
        self.current_peer_id: str | None = None

        # Danh sách các peer đã biết: {peer_id: dict thông tin}
        self.peers: dict[str, dict[str, Any]] = {}

        # Lịch sử tin nhắn đang hiển thị theo peer_id
        self.messages: dict[str, list[Any]] = {}

        # Trạng thái kết nối mạng chung của app
        self.connection_status: str = "DISCONNECTED"

        # Trạng thái tin cậy TOFU của từng peer
        self.trust_status: dict[str, str] = {}

        # Trạng thái các phiên truyền file theo transfer_id
        self.transfers: dict[str, dict[str, Any]] = {}

    # ------------------------------------------------------------------
    # Peer
    # ------------------------------------------------------------------

    def add_peer(self, peer_id: str, peer_info: dict[str, Any]) -> None:
        """Thêm mới hoặc cập nhật thông tin peer (từ callback on_peer_discovered)."""
        if not peer_id:
            raise ValueError("peer_id không được để trống")
        if not isinstance(peer_info, dict):
            raise TypeError("peer_info phải là kiểu dict")

        existing = self.peers.get(peer_id, {})
        merged = {**existing, **peer_info, "peer_id": peer_id}
        self.peers[peer_id] = merged

        # Tự đồng bộ trust_state nếu node.py gửi kèm trong peer_info
        raw_trust = str(merged.get("trust_state", "")).strip().upper()
        if raw_trust in self.TRUST_STATES:
            self.trust_status[peer_id] = raw_trust
            merged["trust_state"] = raw_trust

    def remove_peer(self, peer_id: str) -> None:
        """Xóa peer khỏi danh sách hiển thị; bỏ chọn nếu đang mở."""
        self.peers.pop(peer_id, None)
        if self.current_peer_id == peer_id:
            self.current_peer_id = None

    def get_peer(self, peer_id: str) -> dict[str, Any] | None:
        info = self.peers.get(peer_id)
        return info.copy() if info is not None else None

    def get_peers(self) -> dict[str, dict[str, Any]]:
        """Trả về bản sao để GUI không vô tình sửa trực tiếp dữ liệu gốc."""
        return {pid: info.copy() for pid, info in self.peers.items()}

    def set_current_peer(self, peer_id: str | None) -> None:
        if peer_id is not None and peer_id not in self.peers:
            raise ValueError("Peer chưa tồn tại trong UIState")
        self.current_peer_id = peer_id

    # ------------------------------------------------------------------
    # Message (đã sửa lỗi chính tả massage -> message)
    # ------------------------------------------------------------------

    def add_message(self, peer_id: str, message: Any) -> None:
        """Thêm 1 tin nhắn vào khung chat của peer_id."""
        if not peer_id:
            raise ValueError("peer_id không được để trống")
        self.messages.setdefault(peer_id, []).append(message)

    def set_messages(self, peer_id: str, messages: list[Any]) -> None:
        """Nạp lại danh sách tin nhắn (ví dụ khi tải lịch sử từ node/storage)."""
        if not peer_id:
            raise ValueError("peer_id không được để trống")
        self.messages[peer_id] = list(messages)

    def get_messages(self, peer_id: str) -> tuple[Any, ...]:
        """Trả về tuple chỉ đọc cho GUI hiển thị."""
        return tuple(self.messages.get(peer_id, ()))

    def update_message_status(self, peer_id: str, message_id: str, status: str) -> bool:
        """Cập nhật trạng thái tin nhắn (sent / queued / delivered) theo message_id."""
        if not peer_id or not message_id:
            return False
        for msg in reversed(self.messages.get(peer_id, [])):
            if isinstance(msg, dict) and msg.get("message_id") == message_id:
                msg["status"] = status
                return True
        return False

    def clear_messages(self, peer_id: str) -> None:
        self.messages.pop(peer_id, None)

    # Alias tương thích ngược nếu file GUI khác vẫn còn gọi tên cũ
    @property
    def massages(self) -> dict[str, list[Any]]:
        return self.messages

    def add_massage(self, peer_id: str, message: Any) -> None:
        self.add_message(peer_id, message)

    def get_massage(self, peer_id: str) -> tuple[Any, ...]:
        return self.get_messages(peer_id)

    # ------------------------------------------------------------------
    # Connection
    # ------------------------------------------------------------------

    def set_connection_status(self, status: str) -> None:
        cleaned = str(status).strip().upper()
        if not cleaned:
            raise ValueError("Trạng thái kết nối không hợp lệ")
        self.connection_status = cleaned

    # ------------------------------------------------------------------
    # Trust (TOFU)
    # ------------------------------------------------------------------

    def update_trust_status(self, peer_id: str, status: str) -> None:
        if not peer_id:
            raise ValueError("peer_id không được để trống")

        cleaned = str(status).strip().upper()
        if cleaned not in self.TRUST_STATES:
            raise ValueError(f"Trust status không hợp lệ: {cleaned}")

        self.trust_status[peer_id] = cleaned
        if peer_id in self.peers:
            self.peers[peer_id]["trust_state"] = cleaned

    def update_trust(self, peer_id: str, status: str) -> None:
        self.update_trust_status(peer_id, status)

    def get_trust_status(self, peer_id: str) -> str:
        return self.trust_status.get(peer_id, "NEW")

    # ------------------------------------------------------------------
    # File transfer
    # ------------------------------------------------------------------

    def update_transfer(self, transfer_id: str, transfer_info: dict[str, Any]) -> None:
        """Tạo mới hoặc gộp cập nhật tiến độ cho phiên truyền file."""
        if not transfer_id:
            raise ValueError("transfer_id không được để trống")
        if not isinstance(transfer_info, dict):
            raise TypeError("transfer_info phải là kiểu dict")

        existing = self.transfers.get(transfer_id, {})
        self.transfers[transfer_id] = {**existing, **transfer_info, "transfer_id": transfer_id}

    def get_transfer(self, transfer_id: str | None = None) -> dict[str, Any] | None:
        if transfer_id is None:
            return {tid: info.copy() for tid, info in self.transfers.items()}
        info = self.transfers.get(transfer_id)
        return info.copy() if info is not None else None

    def remove_transfer(self, transfer_id: str) -> None:
        self.transfers.pop(transfer_id, None)

    def reset(self) -> None:
        """Xóa toàn bộ trạng thái tạm về mặc định."""
        self.current_peer_id = None
        self.peers.clear()
        self.messages.clear()
        self.connection_status = "DISCONNECTED"
        self.trust_status.clear()
        self.transfers.clear()