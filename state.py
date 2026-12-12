"""
state.py - DỮ LIỆU DÙNG CHUNG (Owner: Người B)

Vai trò : kho dữ liệu + hằng số + lock dùng chung cho cả chương trình.
Không làm: không mở socket, không in màn hình, KHÔNG import file nào khác của dự án.

[VẤN ĐÁP - QUY ƯỚC IMPORT]:
    Luôn viết `import state` và truy cập `state.my_status`, KHÔNG viết
    `from state import my_status`. Lý do: `from ... import ...` chỉ tạo một biến
    tham chiếu tới giá trị tại thời điểm import; khi file khác gán lại
    `state.my_status = "away"`, biến đã import kiểu cũ vẫn giữ giá trị "online".
"""
import threading

# ---------------- HẰNG SỐ CẤU HÌNH ----------------
UDP_PORT = 9999             # Cổng UDP dùng chung để mọi máy broadcast/lắng nghe gói HELLO
BROADCAST_INTERVAL = 3      # Chu kỳ phát HELLO (3s theo yêu cầu đề)
PEER_TIMEOUT = 10           # Quá 10s không nghe thấy -> coi như offline (chịu được rớt 2-3 gói UDP)
DOWNLOAD_DIR = "downloads"  # Thư mục cố định lưu file nhận
CHUNK_SIZE = 65536          # 64 KB/lần đọc-gửi: đủ nhỏ để tiết kiệm RAM, đủ lớn để truyền file nhanh

# ---------------- THÔNG TIN BẢN THÂN ----------------
my_name = ""                # Từ tham số --name
my_tcp_port = 0             # Từ tham số --port (cổng lắng nghe TCP cho chat & file)
my_status = "online"        # "online" | "away" (được broadcaster đọc lại mỗi 3s)
running = True              # Cờ dừng toàn cục: đặt False khi /quit để mọi vòng lặp thread tự thoát

# ---------------- DỮ LIỆU CHIA SẺ GIỮA CÁC THREAD ----------------
peers = {}                  # name -> {"ip": str, "port": int, "status": str, "last_seen": float}
duplicate_names = set()     # Tập tên peer đang bị trùng (bảo vệ bởi peers_lock)
connections = {}            # name -> socket TCP chat đang mở
history = {}                # name -> list các cặp (sender, text) lưu lịch sử để xem lại unread
unread = {}                 # name -> int số tin chưa đọc khi người gửi != current_partner
current_partner = None      # str | None, người đang mở chat hiện tại
send_locks = {}             # name -> threading.Lock (tránh 2 thread sendall xen kẽ byte trên 1 socket)

# ---------------- LOCK ----------------
# [VẤN ĐÁP - VÌ SAO TÁCH 3 LOCK RIÊNG + send_locks]:
# Không dùng 1 Lock chung cho mọi thứ vì các thao tác chậm (in màn hình, gửi qua mạng)
# sẽ làm tắc các luồng khác (ví dụ: đang gửi tin nhắn lại chặn luồng discovery cập nhật peers).
# Quy tắc tránh Deadlock: chỉ giữ lock để đọc/ghi nhanh trong RAM, nhả lock rồi mới in/gửi mạng.
peers_lock = threading.Lock()    # Bảo vệ: state.peers
chat_lock = threading.Lock()     # Bảo vệ: connections, history, unread, current_partner, send_locks
screen_lock = threading.Lock()   # Bảo vệ: mọi thao tác ghi/vẽ lại trên màn hình console

# ---------------- UI ----------------
input_buffer = ""           # Lưu chuỗi người dùng đang gõ dở để ui.safe_print vẽ lại không bị mất
