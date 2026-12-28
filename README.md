# P2PChat: Ứng dụng chat ngang hàng trong mạng LAN

P2PChat cho phép các máy trong cùng mạng LAN tự tìm thấy nhau, nhắn tin và gửi file trực tiếp mà không cần máy chủ trung gian. Ứng dụng viết bằng Python, giao diện dùng customtkinter.

## Tính năng

Trên giao diện:

- Tự tìm peer trong LAN bằng UDP broadcast, hoặc kết nối thủ công bằng IP và cổng.
- Nhắn tin 1-1, xem lại lịch sử chat.
- Gửi file tối đa 100 MB, có thanh tiến độ và nút hủy.
- Tin cậy, chặn hoặc ngắt kết nối một peer.

Ở tầng mạng (`network/node.py`):

- Ping đo độ trễ, xác nhận đã nhận tin, tự kết nối lại.
- Hàng đợi tin nhắn cho peer offline (giữ 24 giờ, tối đa 100 tin mỗi peer).
- Giới hạn tốc độ gửi và chống phát lại tin cũ.
- Chat nhóm, báo "đang nhập" và trao đổi danh sách peer (PEX). Ba phần này chưa có trên giao diện.

## Bảo mật

- Mỗi máy có một cặp khóa RSA 2048 bit. Peer ID là mã SHA-256 của public key.
- Hai bên xác thực nhau bằng challenge-response khi bắt tay.
- Tin nhắn và dữ liệu file được mã hóa bằng Fernet với khóa phiên trao đổi qua RSA-OAEP. Khóa phiên được đổi định kỳ.
- Gói tìm peer mang token JWT (RS256) để kiểm tra người gửi.
- TOFU: ghi nhớ fingerprint từ lần gặp đầu và cảnh báo khi fingerprint bị đổi.

## Cài đặt

Yêu cầu Python 3.9 trở lên và các máy ở cùng một mạng LAN.

```bash
git clone https://github.com/tranhuultai/012012301310_Group04_UDM09.git
cd 012012301310_Group04_UDM09/P2PChat   # thư mục chứa main.py
pip install -r requirements.txt
```

Trên Linux, nếu thiếu tkinter: `sudo apt install python3-tk`.

## Chạy chương trình

```bash
python main.py                  # cổng 5000, tên User-5000
python main.py 5001 Alice       # cổng 5001, tên Alice
python main.py --port 5002 --name Bob
```

Thử trên một máy: mở hai terminal, chạy hai lệnh với hai cổng khác nhau (ví dụ 5001 và 5002). Ở cửa sổ thứ nhất, nhập `127.0.0.1` và `5002` rồi bấm **Kết nối**.

## Cách sử dụng

1. Bấm **Quét LAN** để tìm peer, hoặc nhập IP và cổng rồi bấm **Kết nối**.
2. Lần đầu gặp một peer, so sánh fingerprint với người đó qua kênh khác rồi chọn tin cậy hoặc chặn.
3. Chọn peer ở danh sách bên trái, nhập tin nhắn và bấm **Gửi**.
4. Bấm **Gửi file** để chuyển file. File nhận về nằm trong `downloads/` (hoặc `downloads_<cổng>/`).

## Cấu hình

Các giá trị chính trong `config.py`:

| Tên | Mặc định | Ý nghĩa |
|---|---|---|
| `DEFAULT_LISTEN_PORT` | 5000 | Cổng TCP để chat và gửi file |
| `DISCOVERY_PORT` | 50000 | Cổng UDP để tìm peer |
| `PRESENCE_INTERVAL` | 5 | Chu kỳ phát tín hiệu online (giây) |
| `PEER_TIMEOUT` | 20 | Quá thời gian này thì coi peer là offline (giây) |
| `PROTOCOL_VERSION` | "1.0" | Hai máy khác phiên bản sẽ không kết nối được |

## Cấu trúc thư mục

```
P2PChat/
├── main.py            # Giao diện và điểm khởi chạy
├── config.py          # Cấu hình chung
├── requirements.txt
├── network/           # node.py (kết nối TCP), discovery.py (tìm peer)
├── message/           # protocol.py: định dạng gói tin
├── security/          # RSA, Fernet, JWT
├── identity/          # Khóa và peer ID của máy
├── trust/             # TOFU
└── storage/           # Lưu file JSON, danh bạ
```

Gói tin TCP gồm 4 byte độ dài (big-endian), theo sau là chuỗi JSON.

## Xử lý sự cố

- **Không thấy peer:** cho phép Python qua tường lửa (UDP 50000 và cổng TCP đang dùng). Một số Wi-Fi công cộng chặn broadcast, khi đó hãy kết nối thủ công.
- **Không mở được cổng:** cổng đang bị chương trình khác dùng, hãy chọn cổng khác. Trên macOS, cổng 5000 thường bị AirPlay Receiver chiếm.

## Hạn chế

- Chỉ hoạt động trong mạng LAN.
- File gửi đến được nhận tự động, không hỏi người dùng.
- Private key và lịch sử chat lưu trên máy không mã hóa. Không commit `data/` và các file `*.db` (đã có trong `.gitignore`).
- Chưa có nút bỏ chặn trên giao diện.

| | | |
| | | |
| | | |
