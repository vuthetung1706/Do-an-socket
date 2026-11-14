"""
chat.py - CHAT QUA TCP (Owner: Người A)

Vai trò : framing, server lắng nghe, kết nối tới peer, thread nhận, gửi tin.
Chỉ được import: state, ui, filetransfer.
Frame   : MSG|<length>|<utf-8>   BYE|   (FILE do filetransfer xử lý phần thân)
          + 1 frame nhận dạng sau connect(), vd HI|<name>|  (nhóm tự chốt)
"""
import state
import ui
import filetransfer


# ---------------- FRAMING ----------------
def recv_exact(sock, n):
    """Đọc ĐÚNG n byte (lặp recv). Peer đóng giữa chừng -> raise ConnectionError."""
    # TODO
    pass


def recv_until(sock, delimiter=b"|"):
    """Đọc từng byte đến khi gặp delimiter, trả về bytes (không gồm delimiter)."""
    # TODO: đặt giới hạn độ dài tối đa của header để chống dữ liệu rác
    pass


def send_msg(sock, text):
    """Gửi frame MSG. length = số BYTE UTF-8, không phải số ký tự."""
    # TODO
    pass


def send_bye(sock):
    """Gửi frame BYE."""
    # TODO
    pass


def send_hi(sock):
    """Gửi frame nhận dạng (tên của mình) ngay sau connect()."""
    # TODO
    pass


def read_frame(sock):
    """Đọc 1 frame. Trả về tuple theo loại: ("MSG", text) | ("FILE", filename, size) | ("BYE",) ..."""
    # TODO: với FILE chỉ đọc header, phần byte do filetransfer.receive_file đọc tiếp
    # TODO: type lạ -> raise ValueError
    pass


# ---------------- SERVER ----------------
def start_server(port):
    """Tạo socket lắng nghe + chạy thread tcp_acceptor. Trả về server socket."""
    # TODO: SO_REUSEADDR, bind(("", port)), listen()
    pass


def tcp_acceptor(server_sock):
    """THREAD: accept() liên tục, mỗi kết nối mới tạo 1 thread tcp_receiver."""
    # TODO
    pass


def identify_peer(sock):
    """Bên nhận: đọc frame nhận dạng đầu tiên, trả về tên đối phương."""
    # TODO: nghĩ trước trường hợp 2 người /chat nhau cùng lúc (2 socket) xử lý thế nào
    pass


def tcp_receiver(sock):
    """THREAD (mỗi peer 1 thread): đọc frame liên tục và xử lý."""
    # TODO: nhận dạng người gửi
    # TODO: MSG  -> nếu là current_partner: ui.safe_print ngay
    #               ngược lại: lưu history, unread += 1, in "[*] New message from X (n unread)"
    # TODO: FILE -> filetransfer.receive_file(sock, filename, size)
    # TODO: BYE  -> báo đối phương rời, dọn dẹp
    # TODO: bắt (ConnectionError, OSError, ValueError): báo ngắt kết nối, close_connection
    pass


# ---------------- CLIENT ----------------
def connect_to_peer(name):
    """Mở kết nối TCP tới peer (dùng lại nếu đã có). Trả về socket hoặc None nếu lỗi."""
    # TODO: lấy ip, port từ state.peers (có lock)
    # TODO: create_connection có timeout, try/except -> báo lỗi, KHÔNG crash
    # TODO: send_hi, lưu state.connections + state.send_locks, tạo thread tcp_receiver
    pass


def send_chat(name, text):
    """Gửi 1 tin tới peer và lưu vào history. Trả về True/False."""
    # TODO: dùng state.send_locks[name] quanh send_msg; lỗi -> close_connection
    pass


def show_unread(name):
    """In các tin chưa đọc của name rồi đặt state.unread[name] = 0."""
    # TODO: in "[*] Switched to X - n unread:" rồi các tin
    pass


def close_connection(name):
    """Đóng socket và xóa name khỏi state.connections / send_locks."""
    # TODO: nhớ xử lý state.current_partner nếu đang chat với người này
    pass
