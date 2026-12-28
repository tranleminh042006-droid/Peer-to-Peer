"""Điểm khởi chạy ứng dụng chat LAN P2P (ChatApp + MainWindow + ChatController).

Đặt file này ở thư mục gốc của project (cùng cấp với config.py, gui/, controller(s)/, network/).

Cách chạy:
    python main.py                              # cổng mặc định trong config.py
    python main.py 5001                         # chạy ở cổng 5001 (tiện test 2 cửa sổ trên 1 máy)
    python main.py 5001 Alice                   # cổng 5001, tên hiển thị Alice
    python main.py --port 5001 --name Alice --host 0.0.0.0
"""

from __future__ import annotations

import argparse
import logging

import customtkinter as ctk

from config import DEFAULT_LISTEN_PORT
from gui.app import ChatApp


def parse_args(argv: list[str] | None = None) -> tuple[str, int, str]:
    """Hỗ trợ cả tham số vị trí (python main.py 5001 Alice) lẫn cờ (--port, --name, --host)."""
    parser = argparse.ArgumentParser(description="Chạy node P2P LAN Chat")
    parser.add_argument("pos_port", nargs="?", type=int, help="Cổng TCP lắng nghe (vd 5000, 5001)")
    parser.add_argument("pos_name", nargs="?", type=str, help="Tên hiển thị (vd Alice)")
    parser.add_argument("-p", "--port", type=int, default=None, help="Cổng TCP lắng nghe")
    parser.add_argument("-u", "--name", type=str, default=None, help="Tên hiển thị")
    parser.add_argument("--host", type=str, default="0.0.0.0", help="Địa chỉ bind (mặc định 0.0.0.0)")
    args = parser.parse_args(argv)

    port = args.port if args.port is not None else (
        args.pos_port if args.pos_port is not None else DEFAULT_LISTEN_PORT
    )
    if not 1 <= port <= 65535:
        parser.error("Cổng phải nằm trong khoảng 1..65535")

    name = args.name or args.pos_name or f"User-{port}"
    return args.host, port, name.strip() or f"User-{port}"


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] (%(threadName)s) %(message)s",
        datefmt="%H:%M:%S",
    )

    host, port, username = parse_args()

    # Có thể bỏ 2 dòng này (và import customtkinter) nếu gui/main_window.py đã tự cấu hình theme
    ctk.set_appearance_mode("System")
    ctk.set_default_color_theme("blue")

    app = ChatApp(host=host, port=port, username=username)

    try:
        app.run()
    except KeyboardInterrupt:
        try:
            app.controller.stop()
        finally:
            try:
                app.window.destroy()
            except Exception:
                pass


if __name__ == "__main__":
    main()