"""Dinh dang goi tin TCP: 4 byte do dai (big-endian) + chuoi JSON.

TCP la dong byte, khong tu tach goi, nen phai ghi do dai o dau de ben nhan biet
can doc bao nhieu byte.
"""

import json
import struct
import uuid
from datetime import datetime, timezone

from config import MAX_PACKET_SIZE


class PacketType:
    HANDSHAKE = "handshake"
    HANDSHAKE_ACK = "handshake_ack"
    SESSION_KEY = "session_key"
    MESSAGE = "message"
    PING = "ping"
    FILE_TYPES = ()     # file di ben trong goi MESSAGE nen khong can loai rieng


# Moi loai goi bat buoc co cac truong kieu chuoi sau
REQUIRED_TEXT = {
    PacketType.HANDSHAKE: ("username", "version", "public_key"),
    PacketType.HANDSHAKE_ACK: ("status", "public_key"),
    PacketType.SESSION_KEY: ("payload",),
    PacketType.MESSAGE: ("sender", "payload", "timestamp", "message_id"),
}


class ProtocolHandler:

    def create_packet(self, packet_type, sender, content, crypto=None):
        if crypto is not None:
            content = crypto.encrypt_text(content).decode("ascii")
        return {
            "type": packet_type,
            "sender": sender,
            "message_id": str(uuid.uuid4()),
            "payload": content,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    def serialize(self, packet):
        data = json.dumps(packet).encode("utf-8")
        return struct.pack("!I", len(data)) + data

    def validate_packet(self, packet):
        fields = REQUIRED_TEXT.get(packet.get("type"))
        if fields is None:
            return False
        return all(isinstance(packet.get(name), str) for name in fields)

    def decrypt_payload(self, packet, crypto=None):
        if crypto is None:
            raise ValueError("Chua co khoa phien")
        return crypto.decrypt_text(packet["payload"].encode("ascii"))

    def _receive_exact(self, sock, size):
        """Doc du `size` byte (1 lan recv co the tra ve it hon). None neu mat ket noi."""
        data = bytearray()
        while len(data) < size:
            part = sock.recv(size - len(data))
            if not part:
                return None
            data.extend(part)
        return bytes(data)

    def receive_packet(self, sock):
        """Doc 1 goi. Tra ve None neu ket noi dong hoac goi khong hop le."""
        header = self._receive_exact(sock, 4)
        if header is None:
            return None
        length = struct.unpack("!I", header)[0]
        if length == 0 or length > MAX_PACKET_SIZE:
            return None
        body = self._receive_exact(sock, length)
        if body is None:
            return None
        try:
            packet = json.loads(body.decode("utf-8"))
        except ValueError:
            return None
        return packet if isinstance(packet, dict) else None
