"""
state.py - DỮ LIỆU DÙNG CHUNG (Owner: Người B)

Vai trò : kho dữ liệu + hằng số + lock dùng chung cho cả chương trình.
Không làm: không mở socket, không in màn hình, KHÔNG import file nào khác của dự án.

QUY ƯỚC BẮT BUỘC cho mọi file khác:
    import state            # đúng
    state.my_status = "away"
    # KHÔNG viết: from state import my_status  (sẽ nhận bản sao, gán lại không cập nhật)

Gỡ comment và điền giá trị khi bắt đầu làm. Tên biến + cấu trúc là "hợp đồng"
giữa hai người, đổi tên thì phải báo người kia.
"""
# import threading

# ---------------- HẰNG SỐ CẤU HÌNH ----------------
# UDP_PORT = ...             # cổng UDP broadcast, vd 9999
# BROADCAST_INTERVAL = ...   # giây giữa 2 lần broadcast (đề: 3)
# PEER_TIMEOUT = ...         # giây không nghe thì coi là offline (đề: 10)
# DOWNLOAD_DIR = ...         # thư mục lưu file nhận, "downloads"
# CHUNK_SIZE = ...           # kích thước mỗi lần đọc/gửi file, vd 4096

# ---------------- THÔNG TIN BẢN THÂN ----------------
# my_name = ""               # từ --name
# my_tcp_port = 0            # từ --port
# my_status = "online"       # "online" | "away"
# running = True             # đặt False khi /quit để mọi thread tự thoát

# ---------------- DỮ LIỆU CHIA SẺ GIỮA CÁC THREAD ----------------
# peers = {}                 # name -> {"ip": str, "port": int, "status": str, "last_seen": float}
# connections = {}           # name -> socket TCP đang mở
# history = {}               # name -> list các dòng tin nhắn
# unread = {}                # name -> int số tin chưa đọc
# current_partner = None     # str | None, người đang chat
# send_locks = {}            # name -> threading.Lock (chống 2 thread gửi xen kẽ trên 1 socket)

# ---------------- LOCK ----------------
# peers_lock = threading.Lock()    # bảo vệ: peers
# chat_lock = threading.Lock()     # bảo vệ: connections, history, unread, current_partner
# screen_lock = threading.Lock()   # bảo vệ: mọi thao tác in ra màn hình

# ---------------- UI ----------------
# input_buffer = ""          # chữ người dùng đang gõ dở (ui.py dùng để vẽ lại dòng nhập)
