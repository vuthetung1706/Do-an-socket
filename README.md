# LAN Chat & File Sharing (P2P)

Ứng dụng chat và truyền file ngang hàng (Peer-to-Peer) chạy trên console, sử dụng đồng thời giao thức **UDP Broadcast** (khám phá peer & trạng thái) và **TCP** (nhắn tin tin cậy có framing & truyền file).

## Yêu cầu

- Python **3.10** trở lên (chỉ sử dụng thư viện chuẩn của Python, không cần cài thư viện ngoài).
- Hệ điều hành Windows (hỗ trợ chống vỡ dòng nhập bằng `msvcrt` + ANSI) hoặc Linux/macOS (fallback `input()`).

## Cài đặt

Không cần cài đặt thêm gói ngoài. Kiểm tra phiên bản Python:

```bash
python --version
```

## Cách chạy

Mỗi người dùng chạy cùng một chương trình với tên riêng và cổng TCP lắng nghe:

```bash
python lanchat.py --name Quan --port 5000
```

## Test trên một máy (nhiều terminal)

Mở 2–3 cửa sổ terminal, chạy với `--name` và `--port` khác nhau:

```bash
python lanchat.py --name Quan --port 5001
python lanchat.py --name Minh --port 5002
python lanchat.py --name Lan --port 5003
```

## Test trên nhiều máy (cùng mạng LAN / Wi-Fi)

1. Đảm bảo các máy kết nối cùng một mạng LAN hoặc Wi-Fi (tránh Wi-Fi công cộng bật *Client/AP Isolation*; có thể dùng Hotspot điện thoại để demo).
2. Cho phép Python đi qua **Windows Defender Firewall** trên mạng Private để nhận được gói UDP broadcast và kết nối TCP.
3. Mỗi máy chọn một `--name` khác nhau (có thể dùng cùng `--port 5000` vì khác IP).

## Các lệnh hỗ trợ

| Lệnh | Mô tả |
| :--- | :--- |
| `/list` | Hiển thị danh sách người dùng đang online |
| `/chat <tên\|số>` | Mở cuộc trò chuyện TCP với người dùng đã chọn |
| `<nội dung>` | Gửi tin nhắn tới người đang chat |
| `/send <file>` | Gửi file tới người đang chat (lưu vào `downloads/`) |
| `/leave` | Đóng cuộc trò chuyện hiện tại |
| `/status <online\|away>` | Đổi trạng thái hoạt động (phát qua UDP) |
| `/help` | Xem danh sách lệnh |
| `/quit` | Thoát chương trình |

## Cấu trúc thư mục (6 file chính)

- `state.py`: Chứa hằng số cấu hình, biến trạng thái dùng chung và các `Lock` (`peers_lock`, `chat_lock`, `screen_lock`, `send_locks`).
- `ui.py`: Xử lý đọc phím và in an toàn (`safe_print` với `\r\033[K`, `show_progress`, `read_line`).
- `discovery.py`: Phát hiện peer bằng UDP broadcast (`HELLO`), lắng nghe, quản lý timeout (`10s`).
- `chat.py`: Giao thức framing trên TCP (`HI`, `HF`, `MSG`, `FILE`, `BYE`), server acceptor/receiver và client chat.
- `filetransfer.py`: Gửi và nhận file trên kết nối TCP riêng biệt, chống path traversal và xóa file dở khi gián đoạn.
- `lanchat.py`: Điểm vào chương trình (`parse_args`), điều phối lệnh CLI và vòng lặp chính.

## Giao thức tóm tắt

- **UDP Discovery (port 9999, mỗi 3s, timeout 10s):**
  - `HELLO|<name>|<tcp_port>|<status>`
- **TCP Framing:**
  - `HI|<name>|`: Nhận dạng kết nối chat
  - `HF|<name>|`: Nhận dạng kết nối gửi file riêng
  - `MSG|<length_in_bytes>|<utf-8 text>`: Tin nhắn văn bản
  - `TYPING|<1|0>|`: Báo trạng thái đang nhập (`1`) hoặc ngừng nhập (`0`)
  - `FILE|<filename>|<size_in_bytes>|<raw bytes>`: Truyền file nhị phân
  - `BYE|`: Thông báo rời cuộc trò chuyện / thoát

## Hạn chế đã biết

- Chưa mã hóa nội dung tin nhắn / file trên đường truyền (nâng cấp hướng TLS ở phiên bản sau).
- UDP Broadcast chỉ hoạt động trong cùng một subnet mạng cục bộ (không đi qua router sang mạng khác).
- Chưa xác thực danh tính người dùng (nếu hai máy cố tình đặt trùng `--name` sẽ hiển thị cảnh báo).
