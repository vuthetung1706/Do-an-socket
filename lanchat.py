"""
lanchat.py - ĐIỂM VÀO & LỆNH CLI (Owner: Người B)

Vai trò : argparse, khởi động các module, xử lý lệnh người dùng, vòng lặp nhập.
Được import tất cả.

[VẤN ĐÁP - KIẾN TRÚC TÁCH FILE]:
    lanchat.py đóng vai trò "nhạc trưởng" (chỉ điều phối lệnh và gọi hàm từ
    discovery.py, chat.py, filetransfer.py, ui.py), không tự mở socket hay tự
    phân tích frame. Cách tách module giúp phân công nhóm rõ ràng và dễ bảo trì.

Chạy: python lanchat.py --name Quan --port 5000
"""
import argparse
import state
import ui
import discovery
import chat
import filetransfer


def parse_args():
    """Đọc tham số dòng lệnh: --name (bắt buộc, không chứa '|'), --port (mặc định 5000)."""
    parser = argparse.ArgumentParser(description="LAN Chat & File Sharing (P2P)")
    parser.add_argument("--name", required=True, help="Tên hiển thị của bạn")
    parser.add_argument("--port", type=int, default=5000, help="Cổng TCP lắng nghe (mặc định 5000)")
    args = parser.parse_args()

    # [VẤN ĐÁP]: Ký tự '|' là dấu phân cách các trường trong giao thức HELLO/HI/MSG/FILE,
    # nên phải cấm tên chứa '|' ngay từ đầu để không làm sai cấu trúc gói tin.
    name = args.name.strip()
    if not name or "|" in name:
        parser.error("Tên không được rỗng và không chứa ký tự '|'")

    if args.port <= 0 or args.port > 65535:
        parser.error("Port phải nằm trong khoảng 1..65535")

    return args


def cmd_list():
    """/list: in ' 1. Minh (192.168.1.12) online' cho từng peer."""
    peers = discovery.get_sorted_peers()
    if not peers:
        ui.safe_print("[*] No users online")
        return

    for idx, (name, info) in enumerate(peers, start=1):
        ui.safe_print(f" {idx}. {name} ({info['ip']}) {info['status']}")


def cmd_chat(arg):
    """/chat <tên|số>: chọn peer, kết nối TCP, đặt current_partner, hiện tin chưa đọc."""
    target = arg.strip()
    if not target:
        ui.safe_print("[!] Cú pháp: /chat <tên|số>")
        return

    name = discovery.resolve_peer(target)
    if name is None:
        ui.safe_print(f"[!] Không tìm thấy '{target}'. Gõ /list để xem danh sách.")
        return

    sock = chat.connect_to_peer(name)
    if sock is None:
        return

    with state.peers_lock:
        peer_info = state.peers.get(name)
        ip = peer_info["ip"] if peer_info else None
        port = peer_info["port"] if peer_info else None

    if ip is None:
        try:
            ip, port = sock.getpeername()
        except OSError:
            ip, port = "?", "?"

    chat.notify_typing("")
    with state.chat_lock:
        state.current_partner = name
    chat.clear_peer_typing()

    ui.safe_print(f"[*] Connected to {name} ({ip}:{port})")
    chat.show_unread(name)


def cmd_send(arg):
    """/send <file>: gửi file cho current_partner."""
    path = arg.strip().strip('"').strip("'").strip()
    if not path:
        ui.safe_print("[!] Cú pháp: /send <đường dẫn file>")
        return

    with state.chat_lock:
        partner = state.current_partner

    if partner is None:
        ui.safe_print("[!] Chưa có chat đang mở. Hãy dùng /chat <tên|số> trước.")
        return

    filetransfer.send_file(partner, path)


def cmd_leave():
    """/leave: gửi BYE, đóng chat hiện tại, đặt current_partner = None."""
    with state.chat_lock:
        partner = state.current_partner
        sock = state.connections.get(partner) if partner else None
        lock = state.send_locks.get(partner) if partner else None

    if partner is None:
        ui.safe_print("[!] Bạn chưa mở cuộc trò chuyện nào.")
        return

    chat.notify_typing("")
    if sock is not None and lock is not None:
        try:
            with lock:
                chat.send_bye(sock)
        except OSError:
            pass

    chat.close_connection(partner)
    chat.clear_peer_typing()
    ui.safe_print(f"[*] Left chat with {partner}")


def cmd_status(arg):
    """/status <online|away>: cập nhật state.my_status (broadcaster tự phát lại ở chu kỳ kế tiếp)."""
    status = arg.strip().lower()
    if status not in ("online", "away"):
        ui.safe_print("[!] Cú pháp: /status <online|away>")
        return

    state.my_status = status
    ui.safe_print(f"[*] Status changed to {status}")


def cmd_help():
    """/help: in danh sách lệnh."""
    ui.safe_print("Commands:")
    ui.safe_print("  /list                 - Show online users")
    ui.safe_print("  /chat <name|number>   - Open chat with a user")
    ui.safe_print("  <any text>            - Send message to current chat partner")
    ui.safe_print("  /send <file>          - Send file to current chat partner")
    ui.safe_print("  /leave                - Close the current chat")
    ui.safe_print("  /status <online|away> - Change your online status")
    ui.safe_print("  /help                 - Show all commands")
    ui.safe_print("  /quit                 - Exit the program")


def cmd_quit():
    """/quit: gửi BYE tới mọi kết nối đang mở, đặt state.running = False, đóng socket."""
    ui.safe_print("[*] Quitting...")
    # [VẤN ĐÁP]: Chụp bản sao danh sách tên kết nối trong chat_lock, rồi nhả khóa trước khi
    # gửi BYE và đóng từng socket (tránh giữ chat_lock trong lúc gửi qua mạng).
    with state.chat_lock:
        names = list(state.connections.keys())

    for name in names:
        with state.chat_lock:
            sock = state.connections.get(name)
            lock = state.send_locks.get(name)
        if sock is not None and lock is not None:
            try:
                with lock:
                    chat.send_bye(sock)
            except OSError:
                pass
        chat.close_connection(name)

    state.running = False


def handle_input(line):
    """Dòng bắt đầu bằng '/' là lệnh, còn lại là tin nhắn tới current_partner."""
    stripped = line.strip()
    if not stripped:
        return

    if stripped.startswith("/"):
        parts = stripped.split(maxsplit=1)
        cmd = parts[0].lower()
        arg = parts[1] if len(parts) > 1 else ""

        if cmd == "/list":
            cmd_list()
        elif cmd == "/chat":
            cmd_chat(arg)
        elif cmd == "/send":
            cmd_send(arg)
        elif cmd == "/leave":
            cmd_leave()
        elif cmd == "/status":
            cmd_status(arg)
        elif cmd == "/help":
            cmd_help()
        elif cmd == "/quit":
            cmd_quit()
        else:
            ui.safe_print(f"[!] Unknown command '{cmd}'. Type /help for commands.")
        return

    text = line.rstrip("\r\n")
    with state.chat_lock:
        partner = state.current_partner

    if partner is None:
        ui.safe_print("[!] No active chat. Use /list and /chat <name|number> first.")
        return

    if chat.send_chat(partner, text):
        ui.safe_print(f"[{state.my_name}] {text}")


def input_loop():
    """Vòng lặp ở main thread: ui.read_line -> handle_input, đến khi state.running = False."""
    while state.running:
        line = ui.read_line("> ")
        if line is None:
            cmd_quit()
            break
        handle_input(line)


def main():
    """Điểm vào chính của chương trình LAN Chat."""
    args = parse_args()
    state.my_name = args.name.strip()
    state.my_tcp_port = args.port

    ui.enable_ansi()
    ui.set_typing_callback(chat.notify_typing)
    discovery.set_duplicate_callback(chat.handle_duplicate_peer)
    # [VẤN ĐÁP]: Khởi động đồng thời cả phần server TCP (lắng nghe kết nối đến)
    # và phần UDP discovery (quảng bá/tìm kiếm peer), rồi mới chạy vòng lặp nhập lệnh.
    server_sock = chat.start_server(state.my_tcp_port)
    discovery.start()

    ui.safe_print(f"[*] Listening on TCP port {state.my_tcp_port}")
    ui.safe_print(f"[*] Broadcasting presence on UDP port {state.UDP_PORT}")

    try:
        input_loop()
    except KeyboardInterrupt:
        cmd_quit()
    finally:
        state.running = False
        try:
            server_sock.close()
        except OSError:
            pass


if __name__ == "__main__":
    main()
    