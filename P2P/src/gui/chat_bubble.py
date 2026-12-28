"""Widget hiển thị từng bong bóng tin nhắn trong khung chat."""

from __future__ import annotations

from datetime import datetime
from typing import Any

import customtkinter as ctk

from gui.theme import COLORS, FONTS


def _format_time(ts: Any) -> str:
    if isinstance(ts, (int, float)) and ts > 0:
        return datetime.fromtimestamp(ts).strftime("%H:%M")
    if isinstance(ts, str) and ts.strip():
        return ts.strip()
    return ""


class ChatBubble(ctk.CTkFrame):
    """Bong bóng tin nhắn căn phải (gửi đi) hoặc căn trái (nhận về)."""

    def __init__(self, master, message: dict[str, Any], **kwargs) -> None:
        super().__init__(master, fg_color="transparent", **kwargs)

        direction = str(message.get("direction", "in")).lower()
        is_outgoing = direction in ("out", "sent", "me")
        text = str(message.get("text") or message.get("content") or "")
        sender = str(message.get("sender_name") or ("Bạn" if is_outgoing else "Peer"))
        time_str = _format_time(message.get("timestamp"))
        status = str(message.get("status", "")).lower()

        bubble_color = COLORS["sent_bubble"] if is_outgoing else COLORS["received_bubble"]
        anchor = "e" if is_outgoing else "w"

        bubble = ctk.CTkFrame(
            self,
            fg_color=bubble_color,
            corner_radius=14,
            border_width=1,
            border_color=COLORS["border"],
        )
        bubble.pack(anchor=anchor, padx=10, pady=4)

        if not is_outgoing:
            ctk.CTkLabel(
                bubble,
                text=sender,
                font=FONTS["eyebrow"],
                text_color=COLORS["primary"],
                anchor="w",
            ).pack(fill="x", padx=12, pady=(6, 0))

        ctk.CTkLabel(
            bubble,
            text=text,
            font=FONTS["message"],
            text_color=COLORS["text"],
            justify="left",
            anchor="w",
            wraplength=460,
        ).pack(fill="x", padx=12, pady=(6 if is_outgoing else 2, 2))

        meta_parts = [p for p in [time_str, self._status_text(status) if is_outgoing else ""] if p]
        if meta_parts:
            ctk.CTkLabel(
                bubble,
                text="  •  ".join(meta_parts),
                font=FONTS["small"],
                text_color=COLORS["muted"],
                anchor="e" if is_outgoing else "w",
            ).pack(fill="x", padx=12, pady=(0, 6))

    @staticmethod
    def _status_text(status: str) -> str:
        mapping = {
            "delivered": "Đã nhận",
            "sent": "Đã gửi",
            "queued": "Đang chờ online",
            "failed": "Lỗi gửi",
        }
        return mapping.get(status, "")