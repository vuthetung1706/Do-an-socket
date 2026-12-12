"""
chat.py - CHAT QUA TCP (Owner: Người A)

Vai trò : framing, server lắng nghe, kết nối tới peer, thread nhận, gửi tin.
Chỉ được import: state, ui, filetransfer.
Frame   : HI|<name>|   HF|<name>|   MSG|<length>|<utf-8>   FILE|<filename>|<size>|<bytes>   BYE|

[VẤN ĐÁP - CHÍNH SÁCH KHI HAI BÊN CÙNG GÕ /chat NHAU CÙNG LÚC]:
    Khi A và B đồng thời kết nối tới nhau, giữa hai máy có 2 socket TCP.
    Chính sách của nhóm: GIỮ CẢ HAI SOCKET. Mỗi socket có thread tcp_receiver
    riêng, tin đến từ socket nào cũng tính là của peer đó. Khi gửi đi thì dùng
    socket đăng ký gần nhất trong state.connections[name]. Lúc một socket đóng,
    chỉ xóa khỏi state.connections nếu nó đúng là socket đang đăng ký
    (`state.connections.get(name) is sock`), tránh xóa nhầm socket mới.
"""
import socket
import threading
import time
import state
import ui
import filetransfer

MAX_HEADER_FIELD = 64  # Chặn dữ liệu rác không có dấu '|' làm tràn RAM khi đọc header
TYPING_THROTTLE_SEC = 2.0
TYPING_EXPIRE_SEC = 4.0

_typing_sent_lock = threading.Lock()
_last_typing_sent = (None, False, 0.0)
_typing_timers_lock = threading.Lock()
_typing_timers = {}


# ---------------- FRAMING ----------------
def recv_exact(sock, n):
    """Đọc ĐÚNG n byte (lặp recv). Peer đóng giữa chừng -> raise ConnectionError."""
    # [VẤN ĐÁP - VÌ SAO PHẢI VIẾT recv_exact]:
    # TCP là dòng byte (byte stream), lệnh sock.recv(n) chỉ trả về "TỐI ĐA n byte"
    # đang sẵn có trong buffer mạng (có thể ít hơn n nếu tin bị phân mảnh).
    # Ta phải lặp đến khi gom đủ đúng n byte. Nếu recv trả b"" nghĩa là bên kia đã đóng kết nối.
    data = bytearray()
    while len(data) < n:
        chunk = sock.recv(n - len(data))
        if not chunk:
            raise ConnectionError("Peer closed connection")
        data.extend(chunk)
    return bytes(data)


def recv_until(sock, delimiter=b"|"):
    """Đọc từng byte đến khi gặp delimiter, trả về bytes (không gồm delimiter)."""
    # [VẤN ĐÁP - VÌ SAO ĐỌC TỪNG BYTE MỘT (1 byte) KHI ĐỌC HEADER]:
    # Nếu đọc một cục lớn như recv(1024), ta có thể lỡ "ăn lẹm" mất phần đầu
    # của gói tin kế tiếp nằm ngay sau dấu '|'. Đọc từng byte đảm bảo dừng đúng ranh giới.
    buf = bytearray()
    while True:
        ch = recv_exact(sock, 1)
        if ch == delimiter:
            return bytes(buf)
        buf.extend(ch)
        if len(buf) > MAX_HEADER_FIELD:
            raise ValueError("Header field too long")


def send_msg(sock, text):
    """Gửi frame MSG. length = số BYTE UTF-8, không phải số ký tự."""
    # [VẤN ĐÁP - LỖI KINH ĐIỂN VỚI TIẾNG VIỆT]:
    # Một chữ tiếng Việt có dấu (vd 'à', 'ệ') chiếm 2-3 byte trong UTF-8.
    # Vì vậy BẮT BUỘC phải encode sang bytes trước rồi mới lấy len(body),
    # nếu dùng len(text) bên nhận dùng recv_exact sẽ bị đọc thiếu byte!
    body = text.encode("utf-8")
    header = f"MSG|{len(body)}|".encode("utf-8")
    sock.sendall(header + body)  # Dùng sendall (không dùng send) để gửi trọn toàn bộ bytes


def send_bye(sock):
    """Gửi frame BYE để báo cho peer biết mình rời cuộc trò chuyện sạch sẽ."""
    sock.sendall(b"BYE|")


def send_hi(sock):
    """Gửi frame nhận dạng (tên của mình) ngay sau connect()."""
    sock.sendall(f"HI|{state.my_name}|".encode("utf-8"))


def send_typing_frame(sock, is_typing):
    """Gửi frame TYPING|1| (đang nhập) hoặc TYPING|0| (ngừng nhập)."""
    flag = "1" if is_typing else "0"
    sock.sendall(f"TYPING|{flag}|".encode("utf-8"))


def read_frame(sock):
    """Đọc 1 frame từ TCP stream. Giải quyết vấn đề tin nhắn dính nhau hoặc bị cắt mảnh."""
    frame_type = recv_until(sock, b"|").decode("utf-8")

    if frame_type in ("HI", "HF"):
        name = recv_until(sock, b"|").decode("utf-8")
        if not name:
            raise ValueError("Empty peer name in handshake frame")
        return (frame_type, name)

    if frame_type == "MSG":
        length_str = recv_until(sock, b"|").decode("utf-8")
        length = int(length_str)
        if length < 0:
            raise ValueError("Negative message length")
        payload = recv_exact(sock, length)
        text = payload.decode("utf-8")
        return ("MSG", text)

    if frame_type == "FILE":
        # [VẤN ĐÁP]: Ở đây CHỈ đọc phần header (filename, size), KHÔNG đọc phần nội dung file
        # vào RAM vì file có thể nặng hàng trăm MB. Phần thân sẽ do filetransfer.receive_file
        # đọc từng chunk ghi thẳng xuống ổ đĩa.
        filename = recv_until(sock, b"|").decode("utf-8")
        size_str = recv_until(sock, b"|").decode("utf-8")
        size = int(size_str)
        if size < 0:
            raise ValueError("Negative file size")
        return ("FILE", filename, size)

    if frame_type == "TYPING":
        flag = recv_until(sock, b"|").decode("utf-8")
        if flag not in ("0", "1"):
            raise ValueError(f"Invalid TYPING flag: {flag}")
        return ("TYPING", flag == "1")

    if frame_type == "BYE":
        return ("BYE",)

    raise ValueError(f"Unknown frame type: {frame_type}")


def _safe_close_sock(sock):
    """Đóng socket an toàn."""
    # [VẤN ĐÁP - VÌ SAO GỌI shutdown(SHUT_RDWR) TRƯỚC close()]:
    # Khi một thread khác đang bị kẹt ở recv() trên socket này, chỉ gọi close() trên một số
    # HĐH không đánh thức recv() ngay. shutdown() ngắt cả 2 chiều TCP, ép recv() thoát tức thì.
    try:
        sock.shutdown(socket.SHUT_RDWR)
    except OSError:
        pass
    try:
        sock.close()
    except OSError:
        pass


# ---------------- SERVER ----------------
def start_server(port):
    """Tạo socket lắng nghe TCP + chạy thread tcp_acceptor. Trả về server socket."""
    server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server_sock.bind(("", port))
    server_sock.listen()
    server_sock.settimeout(1)  # Để vòng lặp accept() kiểm tra được state.running khi thoát app

    threading.Thread(target=tcp_acceptor, args=(server_sock,), daemon=True).start()
    return server_sock


def tcp_acceptor(server_sock):
    """THREAD: accept() liên tục, mỗi kết nối mới tạo 1 thread tcp_receiver riêng."""
    # [VẤN ĐÁP - VÌ SAO MỖI PEER CẦN 1 THREAD RECEIVER RIÊNG]:
    # Lệnh recv() của mỗi socket là lệnh chặn (blocking). Nếu chỉ có 1 thread chung cho mọi
    # peer thì khi đang chờ tin của Minh, máy sẽ không nhận được tin từ Huy cùng lúc.
    while state.running:
        try:
            conn, _ = server_sock.accept()
        except socket.timeout:
            continue
        except OSError:
            break

        threading.Thread(target=tcp_receiver, args=(conn,), daemon=True).start()


def identify_peer(sock):
    """Bên nhận: đọc frame đầu tiên để biết danh tính và mục đích kết nối ('chat' hay 'file')."""
    # [VẤN ĐÁP]: Khi server accept(), ta chỉ biết (IP, port tạm) của đối phương, chưa biết
    # tên người dùng (nhất là khi nhiều instance chạy chung IP 127.0.0.1) và chưa biết
    # đây là kết nối chat (HI) hay kết nối gửi file riêng (HF).
    frame = read_frame(sock)
    if frame[0] == "HI":
        return ("chat", frame[1])
    if frame[0] == "HF":
        return ("file", frame[1])
    raise ValueError(f"Expected HI or HF frame, got {frame[0]}")


def clear_peer_typing(name=None):
    """Tắt thông báo đang nhập của peer (hoặc của mọi peer nếu name=None)."""
    with _typing_timers_lock:
        if name is None:
            for timer in _typing_timers.values():
                timer.cancel()
            _typing_timers.clear()
        else:
            timer = _typing_timers.pop(name, None)
            if timer is not None:
                timer.cancel()

    if name is None:
        ui.set_peer_typing(None, False)
    else:
        with state.chat_lock:
            is_partner = (state.current_partner == name)
        if is_partner:
            ui.set_peer_typing(name, False)


def _handle_incoming_typing(name, is_typing):
    """Cập nhật trạng thái 'đang nhập' nếu peer đó là partner hiện tại, tự tắt sau 4s im lặng."""
    with state.chat_lock:
        is_partner = (state.current_partner == name)

    if not is_partner:
        return

    with _typing_timers_lock:
        old = _typing_timers.pop(name, None)
        if old is not None:
            old.cancel()
        if is_typing:
            timer = threading.Timer(TYPING_EXPIRE_SEC, clear_peer_typing, args=(name,))
            timer.daemon = True
            _typing_timers[name] = timer
            timer.start()

    ui.set_peer_typing(name, is_typing)


def notify_typing(text_buffer):
    """Gửi tín hiệu đang nhập tới current_partner (có tiết lưu 2s để tránh spam)."""
    global _last_typing_sent
    is_typing = bool(text_buffer) and not text_buffer.lstrip().startswith("/")

    with state.chat_lock:
        partner = state.current_partner
        sock = state.connections.get(partner) if partner else None
        lock = state.send_locks.get(partner) if partner else None

    now = time.monotonic()
    should_send = False
    with _typing_sent_lock:
        last_partner, last_state, last_ts = _last_typing_sent
        if partner is None or sock is None or lock is None:
            _last_typing_sent = (None, False, 0.0)
            return

        if is_typing:
            if last_partner != partner or not last_state or (now - last_ts) >= TYPING_THROTTLE_SEC:
                _last_typing_sent = (partner, True, now)
                should_send = True
        else:
            if last_partner == partner and last_state:
                _last_typing_sent = (partner, False, now)
                should_send = True

    if should_send:
        try:
            with lock:
                send_typing_frame(sock, is_typing)
        except OSError:
            pass


def _handle_incoming_msg(name, text):
    """Ghi tin đến vào history/unread dưới chat_lock, rồi mới in ra ngoài lock."""
    with state.chat_lock:
        state.history.setdefault(name, []).append((name, text))
        is_partner = (state.current_partner == name)
        unread_count = 0
        if not is_partner:
            unread_count = state.unread.get(name, 0) + 1
            state.unread[name] = unread_count

    # [VẤN ĐÁP]: Luôn nhả chat_lock trước khi gọi safe_print (vì safe_print lấy screen_lock)
    # để tránh giữ 2 lock lồng nhau gây Deadlock.
    if is_partner:
        clear_peer_typing(name)
        ui.safe_print(f"[{name}] {text}")
    else:
        ui.safe_print(f"[*] New message from {name} ({unread_count} unread)")


def tcp_receiver(sock, peer_name=None):
    """THREAD (mỗi kết nối 1 thread): đọc frame liên tục và xử lý.
    Nếu peer_name != None (được gọi từ connect_to_peer phía client), ta đã biết
    sẵn đối phương là ai nên không đọc frame HI/HF nữa.
    """
    kind = "chat" if peer_name is not None else None
    name = peer_name
    try:
        if peer_name is None:
            kind, name = identify_peer(sock)

        with state.peers_lock:
            is_duplicate = (name in state.duplicate_names)
        if is_duplicate:
            return

        # Nhánh kết nối riêng để nhận file: nhận đúng 1 file rồi đóng, KHÔNG đăng ký vào connections
        if kind == "file":
            frame = read_frame(sock)
            if frame[0] != "FILE":
                raise ValueError(f"Expected FILE frame, got {frame[0]}")
            _, filename, size = frame
            filetransfer.receive_file(sock, filename, size)
            return

        with state.chat_lock:
            state.connections[name] = sock
            state.send_locks.setdefault(name, threading.Lock())

        while state.running:
            frame = read_frame(sock)
            with state.peers_lock:
                if name in state.duplicate_names:
                    break
            ftype = frame[0]

            if ftype == "MSG":
                _handle_incoming_msg(name, frame[1])
            elif ftype == "TYPING":
                _handle_incoming_typing(name, frame[1])
            elif ftype == "BYE":
                clear_peer_typing(name)
                ui.safe_print(f"[*] {name} left the chat")
                break
            else:
                raise ValueError(f"Unexpected frame during chat: {ftype}")

    except (ConnectionError, OSError, ValueError) as e:
        # [VẤN ĐÁP - XỬ LÝ LỖI MẠNG]: Lỗi của peer nào chỉ kết thúc thread của peer đó,
        # báo thông báo ngắn gọn rồi quay về prompt, không làm crash toàn chương trình.
        if kind == "chat" and name is not None and state.running:
            with state.chat_lock:
                still_registered = (state.connections.get(name) is sock)
            if still_registered:
                clear_peer_typing(name)
                ui.safe_print(f"[*] {name} disconnected ({e})")
    finally:
        clear_ui = False
        if kind == "chat" and name is not None:
            with state.chat_lock:
                # Chỉ dọn dẹp nếu socket này vẫn là socket đang đăng ký cho `name`
                if state.connections.get(name) is sock:
                    del state.connections[name]
                    state.send_locks.pop(name, None)
                    if state.current_partner == name:
                        state.current_partner = None
                        clear_ui = True
        if clear_ui:
            clear_peer_typing(None)
        _safe_close_sock(sock)


# ---------------- CLIENT ----------------
def connect_to_peer(name):
    """Mở kết nối TCP tới peer (dùng lại nếu đã có). Trả về socket hoặc None nếu lỗi."""
    with state.peers_lock:
        is_duplicate = (name in state.duplicate_names)
    if is_duplicate:
        ui.safe_print(f"[!] Peer '{name}' is blocked due to duplicate name")
        return None

    with state.chat_lock:
        existing = state.connections.get(name)
    if existing is not None:
        return existing

    with state.peers_lock:
        peer_info = state.peers.get(name)
        if peer_info is not None:
            ip = peer_info["ip"]
            port = peer_info["port"]
        else:
            ip = None
            port = None

    if ip is None:
        ui.safe_print(f"[!] Peer '{name}' is offline or not found")
        return None

    try:
        # Đặt timeout=5s chỉ cho giai đoạn bắt tay kết nối (tránh treo khi peer vừa rớt mạng)
        sock = socket.create_connection((ip, port), timeout=5)
    except OSError as e:
        ui.safe_print(f"[!] Cannot connect to {name} ({ip}:{port}): {e}")
        return None

    # [VẤN ĐÁP - CẠM BẪY QUAN TRỌNG]:
    # create_connection(..., timeout=5) gắn timeout 5s vĩnh viễn lên socket. Phải gọi lại
    # settimeout(None) ngay sau khi nối xong, nếu không tcp_receiver sẽ bị timeout và ngắt
    # kết nối oan chỉ sau 5 giây hai bên im lặng không nhắn gì!
    sock.settimeout(None)

    try:
        send_hi(sock)
    except OSError as e:
        ui.safe_print(f"[!] Handshake failed with {name}: {e}")
        _safe_close_sock(sock)
        return None

    with state.chat_lock:
        state.connections[name] = sock
        state.send_locks.setdefault(name, threading.Lock())

    threading.Thread(target=tcp_receiver, args=(sock, name), daemon=True).start()
    return sock


def send_chat(name, text):
    """Gửi 1 tin tới peer và lưu vào history. Trả về True/False."""
    with state.chat_lock:
        sock = state.connections.get(name)
        lock = state.send_locks.get(name)

    if sock is None or lock is None:
        ui.safe_print(f"[!] Not connected to {name}")
        return False

    try:
        # [VẤN ĐÁP]: Dùng send_locks[name] đảm bảo tại 1 thời điểm chỉ 1 thread được gọi sendall
        # trên socket này, tránh việc byte của MSG và BYE bị trộn lẫn vào nhau.
        with lock:
            send_msg(sock, text)
    except OSError as e:
        ui.safe_print(f"[!] Failed to send to {name}: {e}")
        close_connection(name)
        return False

    with state.chat_lock:
        state.history.setdefault(name, []).append((state.my_name, text))
    return True


def show_unread(name):
    """In các tin chưa đọc của name rồi đặt state.unread[name] = 0."""
    with state.chat_lock:
        count = state.unread.get(name, 0)
        # Lấy đúng `count` phần tử cuối trong history; xử lý riêng count == 0 vì list[-0:] là cả list!
        entries = list(state.history.get(name, [])[-count:]) if count > 0 else []
        state.unread[name] = 0

    if count > 0:
        ui.safe_print(f"[*] Switched to {name} — {count} unread:")
        for sender, text in entries:
            ui.safe_print(f"[{sender}] {text}")


def close_connection(name):
    """Đóng socket và xóa name khỏi state.connections / send_locks."""
    with state.chat_lock:
        sock = state.connections.pop(name, None)
        state.send_locks.pop(name, None)
        if state.current_partner == name:
            state.current_partner = None

    if sock is not None:
        _safe_close_sock(sock)


def handle_duplicate_peer(name):
    """Ngắt kết nối và đóng phiên chat hiện tại nếu peer bị phát hiện trùng tên."""
    with state.chat_lock:
        sock = state.connections.get(name)
        lock = state.send_locks.get(name)
        was_partner = (state.current_partner == name)

    if sock is None and not was_partner:
        return

    if sock is not None and lock is not None:
        try:
            with lock:
                send_bye(sock)
        except OSError:
            pass

    close_connection(name)
    if was_partner:
        clear_peer_typing(None)
        ui.safe_print(f"[!] Chat with '{name}' closed due to duplicate name")
