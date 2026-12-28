"""Khung chat trung tâm: tiêu đề peer, danh sách tin nhắn và thanh nhập liệu."""

from __future__ import annotations

from tkinter import filedialog
from typing import Any, Callable

import customtkinter as ctk

from gui.chat_bubble import ChatBubble
from gui.theme import COLORS, FONTS, TRUST_LABELS, get_trust_color


class ChatBox(ctk.CTkFrame):
    """Khu vực hiển thị hội thoại và nhập tin nhắn / gửi file."""

    def __init__(
        self,
        master,
        on_send_message: Callable[[str], None],
        on_send_file: Callable[[str], None],
        on_typing: Callable[[], None] | None = None,
        **kwargs,
    ) -> None:
        super().__init__(master, fg_color=COLORS["chat"], corner_radius=0, **kwargs)
        self._on_send_message = on_send_message
        self._on_send_file = on_send_file
        self._on_typing = on_typing
        self._typing_job: str | None = None

        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)

        # 1. Header khung chat
        self.header = ctk.CTkFrame(
            self,
            fg_color=COLORS["header"],
            height=60,
            corner_radius=0,
            border_width=1,
            border_color=COLORS["border"],
        )
        self.header.grid(row=0, column=0, sticky="ew")
        self.header.grid_columnconfigure(0, weight=1)

        self.title_label = ctk.CTkLabel(
            self.header,
            text="Chọn một peer bên trái để bắt đầu chat",
            font=FONTS["section"],
            text_color=COLORS["text"],
            anchor="w",
        )
        self.title_label.grid(row=0, column=0, padx=16, pady=(10, 0), sticky="ew")

        self.subtitle_label = ctk.CTkLabel(
            self.header,
            text="Kết nối mã hóa đầu-cuối (RSA + AES-GCM)",
            font=FONTS["small"],
            text_color=COLORS["muted"],
            anchor="w",
        )
        self.subtitle_label.grid(row=1, column=0, padx=16, pady=(0, 8), sticky="ew")

        self.trust_badge = ctk.CTkLabel(
            self.header,
            text="",
            font=FONTS["eyebrow"],
            text_color=COLORS["muted"],
            anchor="e",
        )
        self.trust_badge.grid(row=0, column=1, rowspan=2, padx=16, sticky="e")

        # 2. Vùng cuộn hiển thị tin nhắn
        self.messages_frame = ctk.CTkScrollableFrame(
            self,
            fg_color=COLORS["chat"],
            corner_radius=0,
        )
        self.messages_frame.grid(row=1, column=0, sticky="nsew", padx=4, pady=4)

        self.empty_label = ctk.CTkLabel(
            self.messages_frame,
            text="Chưa có tin nhắn nào.",
            font=FONTS["text"],
            text_color=COLORS["muted"],
        )
        self.empty_label.pack(pady=40)

        # Thông báo đang gõ
        self.typing_label = ctk.CTkLabel(
            self,
            text="",
            font=FONTS["small"],
            text_color=COLORS["muted"],
            anchor="w",
            height=18,
        )
        self.typing_label.grid(row=2, column=0, sticky="ew", padx=16)

        # 3. Thanh nhập tin nhắn + nút gửi file
        self.input_bar = ctk.CTkFrame(
            self,
            fg_color=COLORS["header"],
            corner_radius=0,
            border_width=1,
            border_color=COLORS["border"],
        )
        self.input_bar.grid(row=3, column=0, sticky="ew")
        self.input_bar.grid_columnconfigure(1, weight=1)

        self.file_btn = ctk.CTkButton(
            self.input_bar,
            text="Gửi file",
            width=84,
            font=FONTS["text"],
            fg_color=COLORS["surface_alt"],
            hover_color=COLORS["peer_selected"],
            text_color=COLORS["text"],
            command=self._choose_file,
        )
        self.file_btn.grid(row=0, column=0, padx=(12, 6), pady=10)

        self.msg_entry = ctk.CTkEntry(
            self.input_bar,
            placeholder_text="Nhập tin nhắn...",
            font=FONTS["text"],
            fg_color=COLORS["surface"],
            border_color=COLORS["border"],
            text_color=COLORS["text"],
            height=38,
        )
        self.msg_entry.grid(row=0, column=1, padx=6, pady=10, sticky="ew")
        self.msg_entry.bind("<Return>", self._handle_enter)
        self.msg_entry.bind("<KeyRelease>", self._handle_key_release)

        self.send_btn = ctk.CTkButton(
            self.input_bar,
            text="Gửi",
            width=80,
            font=FONTS["text"],
            fg_color=COLORS["primary"],
            hover_color=COLORS["primary_hover"],
            command=self._submit_message,
        )
        self.send_btn.grid(row=0, column=2, padx=(6, 12), pady=10)

        self.set_input_enabled(False)

    def load_peer(self, peer_info: dict[str, Any] | None, messages: tuple[Any, ...]) -> None:
        """Hiển thị thông tin và toàn bộ lịch sử tin nhắn của peer đang chọn."""
        self.typing_label.configure(text="")
        if not peer_info:
            self.title_label.configure(text="Chọn một peer bên trái để bắt đầu chat")
            self.subtitle_label.configure(text="Kết nối mã hóa đầu-cuối (RSA + AES-GCM)")
            self.trust_badge.configure(text="")
            self._clear_bubbles("Chọn một peer để xem cuộc trò chuyện.")
            self.set_input_enabled(False)
            return

        name = peer_info.get("name") or peer_info.get("peer_id", "")[:12]
        ip = peer_info.get("ip", "")
        port = peer_info.get("port", "")
        connected = bool(peer_info.get("connected"))
        trust_state = str(peer_info.get("trust_state", "NEW")).upper()

        conn_text = "Đang trực tuyến" if connected else "Ngoại tuyến (tin nhắn sẽ xếp hàng)"
        addr_text = f"{ip}:{port} • {conn_text}" if ip else conn_text

        self.title_label.configure(text=name)
        self.subtitle_label.configure(text=addr_text)
        self.trust_badge.configure(
            text=TRUST_LABELS.get(trust_state, trust_state),
            text_color=get_trust_color(trust_state),
        )

        self._clear_bubbles()
        if not messages:
            self.empty_label = ctk.CTkLabel(
                self.messages_frame,
                text="Bắt đầu cuộc trò chuyện bằng cách nhập tin nhắn bên dưới.",
                font=FONTS["text"],
                text_color=COLORS["muted"],
            )
            self.empty_label.pack(pady=40)
        else:
            for msg in messages:
                if isinstance(msg, dict):
                    ChatBubble(self.messages_frame, msg).pack(fill="x", padx=6)
            self._scroll_to_bottom()

        self.set_input_enabled(trust_state != "BLOCKED")

    def append_message(self, message: dict[str, Any]) -> None:
        """Thêm nhanh 1 bong bóng tin nhắn mới vào cuối danh sách."""
        if getattr(self, "empty_label", None) is not None and self.empty_label.winfo_exists():
            self.empty_label.destroy()
        ChatBubble(self.messages_frame, message).pack(fill="x", padx=6)
        self._scroll_to_bottom()

    def show_typing(self, peer_name: str) -> None:
        """Hiển thị chữ 'đang nhập...' trong 3 giây."""
        self.typing_label.configure(text=f"{peer_name} đang nhập...")
        if self._typing_job is not None:
            try:
                self.after_cancel(self._typing_job)
            except Exception:
                pass
        self._typing_job = self.after(3000, lambda: self.typing_label.configure(text=""))

    def set_input_enabled(self, enabled: bool) -> None:
        state = "normal" if enabled else "disabled"
        self.msg_entry.configure(state=state)
        self.send_btn.configure(state=state)
        self.file_btn.configure(state=state)

    def _clear_bubbles(self, placeholder: str | None = None) -> None:
        for child in self.messages_frame.winfo_children():
            child.destroy()
        if placeholder:
            self.empty_label = ctk.CTkLabel(
                self.messages_frame,
                text=placeholder,
                font=FONTS["text"],
                text_color=COLORS["muted"],
            )
            self.empty_label.pack(pady=40)

    def _scroll_to_bottom(self) -> None:
        self.update_idletasks()
        try:
            self.messages_frame._parent_canvas.yview_moveto(1.0)
        except Exception:
            pass

    def _handle_enter(self, _event=None) -> None:
        self._submit_message()

    def _handle_key_release(self, event=None) -> None:
        if self._on_typing and event is not None and event.keysym not in ("Return", "Shift_L", "Shift_R"):
            if self.msg_entry.get().strip():
                self._on_typing()

    def _submit_message(self) -> None:
        text = self.msg_entry.get().strip()
        if not text:
            return
        self.msg_entry.delete(0, "end")
        self._on_send_message(text)

    def _choose_file(self) -> None:
        filepath = filedialog.askopenfilename(title="Chọn file muốn gửi")
        if filepath:
            self._on_send_file(filepath)