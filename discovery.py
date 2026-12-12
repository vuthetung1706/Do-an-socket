"""
discovery.py - PHÁT HIỆN PEER BẰNG UDP (Owner: Người A)

Vai trò : broadcast sự hiện diện, lắng nghe, quản lý state.peers, timeout.
Chỉ được import: state, ui.
Gói tin : HELLO|<name>|<tcp_port>|<status>

[VẤN ĐÁP - VÌ SAO DÙNG UDP CHO DISCOVERY]:
- Mô hình P2P không có server trung tâm giữ danh sách người dùng; lúc mới mở app
  máy chưa biết IP của ai để kết nối TCP 1-1.
- UDP Broadcast cho phép gửi 1 datagram tới toàn mạng LAN (`255.255.255.255`) mà
  không cần bắt tay kết nối trước. Mất vài gói UDP cũng không sao vì cứ 3s gửi lại.
"""
import socket
import threading
import time
import state
import ui

_on_duplicate_peer = None


def set_duplicate_callback(callback):
    """Đăng ký callback gọi khi phát hiện trùng tên peer (vd: để chat.py đóng phiên chat)."""
    global _on_duplicate_peer
    _on_duplicate_peer = callback


def build_hello():
    """Trả về bytes của gói HELLO từ state.my_name, state.my_tcp_port, state.my_status."""
    msg = f"HELLO|{state.my_name}|{state.my_tcp_port}|{state.my_status}"
    return msg.encode("utf-8")


def parse_hello(data):
    """Phân tích gói UDP. Trả về (name, tcp_port, status) hoặc None nếu sai định dạng."""
    try:
        text = data.decode("utf-8")
        parts = text.split("|")
        if len(parts) != 4 or parts[0] != "HELLO":
            return None

        name = parts[1].strip()
        port_str = parts[2].strip()
        status = parts[3].strip()

        if not name or not port_str.isdigit():
            return None

        port = int(port_str)
        if port <= 0 or port > 65535 or status not in ("online", "away"):
            return None

        return (name, port, status)
    except Exception:
        return None


def udp_broadcaster():
    """THREAD: gửi HELLO mỗi state.BROADCAST_INTERVAL (3s)."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    # [VẤN ĐÁP]: Phải bật SO_BROADCAST vì mặc định HĐH chặn gửi tới địa chỉ broadcast
    # để tránh nghẽn mạng (broadcast storm).
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)

    try:
        while state.running:
            # [VẤN ĐÁP]: Tạo lại gói HELLO ở MỖI vòng lặp để khi user gõ `/status away`,
            # tối đa 3 giây sau các peer khác nhận ngay được trạng thái mới.
            msg = build_hello()

            # Gửi tới mọi máy thật trong cùng subnet LAN/Wi-Fi
            try:
                sock.sendto(msg, ("255.255.255.255", state.UDP_PORT))
            except OSError:
                pass

            # Gửi thêm broadcast nội bộ để test nhiều instance trên 1 máy khi offline
            # (bọc try/except OSError vì một số HĐH/card mạng có thể từ chối 127.255.255.255)
            try:
                sock.sendto(msg, ("127.255.255.255", state.UDP_PORT))
            except OSError:
                pass

            time.sleep(state.BROADCAST_INTERVAL)
    finally:
        sock.close()
def _get_local_ips():
    """Lấy tập IP của máy hiện tại để không nhầm 127.0.0.1 của máy mình với IP máy khác."""
    ips = {"127.0.0.1"}
    try:
        for ip in socket.gethostbyname_ex(socket.gethostname())[2]:
            ips.add(ip)
    except OSError:
        pass
    return ips


def _is_same_endpoint(ip_a, port_a, ip_b, port_b, local_ips):
    """Cùng port và cùng IP, hoặc cả hai IP đều thuộc chính máy này (LAN + 127.0.0.1)."""
    if port_a != port_b:
        return False
    return ip_a == ip_b or (ip_a in local_ips and ip_b in local_ips)


def _update_peer_entry(name, sender_ip, tcp_port, status, now, name_sources, warned_dup_names, local_ips=None):
    """Cập nhật peer hợp lệ hoặc loại bỏ cả hai nếu phát hiện trùng tên từ nhiều nguồn."""
    if local_ips is None:
        local_ips = {"127.0.0.1"}
    sources = name_sources.setdefault(name, {})
    matched_key = next(
        (key for key in sources if _is_same_endpoint(key[0], key[1], sender_ip, tcp_port, local_ips)),
        None,
    )
    if matched_key is None:
        sources[(sender_ip, tcp_port)] = now
    elif matched_key[0] == "127.0.0.1" and sender_ip != "127.0.0.1":
        sources.pop(matched_key)
        sources[(sender_ip, tcp_port)] = now
    else:
        sources[matched_key] = now

    sources = {k: t for k, t in sources.items() if now - t <= state.PEER_TIMEOUT}
    name_sources[name] = sources

    if len(sources) > 1:
        with state.peers_lock:
            state.peers.pop(name, None)
            state.duplicate_names.add(name)
        if _on_duplicate_peer is not None:
            _on_duplicate_peer(name)
        if name not in warned_dup_names:
            warned_dup_names.add(name)
            ui.safe_print(f"[!] Duplicate name '{name}' detected -> ignored both")
        return

    warned_dup_names.discard(name)
    is_new = False
    with state.peers_lock:
        state.duplicate_names.discard(name)
        if name not in state.peers:
            is_new = True
        state.peers[name] = {
            "ip": sender_ip,
            "port": tcp_port,
            "status": status,
            "last_seen": now,
        }

    # [VẤN ĐÁP]: Luôn in SAU khi đã nhả peers_lock để tránh giữ khóa lâu hoặc deadlock với screen_lock.
    if is_new:
        ui.safe_print(f"[*] {name} is online")


def udp_listener():
    """THREAD: nhận HELLO và cập nhật state.peers."""
    sock_lis = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    # [VẤN ĐÁP]: SO_REUSEADDR (+ SO_REUSEPORT trên Linux/Mac) cho phép nhiều tiến trình
    # trên cùng 1 máy tính bind vào chung cổng UDP 9999 mà không bị lỗi "Address already in use".
    sock_lis.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    if hasattr(socket, "SO_REUSEPORT"):
        sock_lis.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)

    sock_lis.bind(("", state.UDP_PORT))
    # [VẤN ĐÁP]: Phải đặt timeout=1s vì recvfrom() là lệnh chặn (blocking). Nếu không có
    # timeout, khi user gõ /quit (state.running = False), thread vẫn kẹt mãi ở recvfrom().
    sock_lis.settimeout(1)
    warned_duplicate = set()
    local_ips = _get_local_ips()
    name_sources = {}      # name -> {(ip, tcp_port): last_seen}
    warned_dup_names = set()

    try:
        while state.running:
            try:
                data, addr = sock_lis.recvfrom(1024)
            except socket.timeout:
                continue
            except OSError:
                break

            info = parse_hello(data)
            if info is None:
                continue

            name, tcp_port, status = info
            # [VẤN ĐÁP]: Gói HELLO không mang IP mà bên nhận lấy IP nguồn từ addr[0] do HĐH trả về.
            # Lợi ích: máy gửi không cần tự dò IP (tránh lấy nhầm IP card ảo VMware/VPN) và không giả mạo IP.
            sender_ip = addr[0]

            # [VẤN ĐÁP]: Gói broadcast dội ngược lại chính máy mình -> phải bỏ qua gói trùng tên mình.
            # Nếu khác cổng TCP thì chắc chắn là một instance khác đang đặt trùng tên -> cảnh báo nhẹ.
            if name == state.my_name:
                if tcp_port == state.my_tcp_port:
                    local_ips.add(sender_ip)
                else:
                    dup_key = (sender_ip, tcp_port)
                    if dup_key not in warned_duplicate:
                        warned_duplicate.add(dup_key)
                        ui.safe_print(f"[!] Warning: peer at {sender_ip}:{tcp_port} is also using name '{name}'")
                continue

            _update_peer_entry(
                name, sender_ip, tcp_port, status, time.time(),
                name_sources, warned_dup_names, local_ips,
            )
    finally:
        sock_lis.close()


def peer_cleaner():
    """THREAD: xóa peer quá state.PEER_TIMEOUT (10s) không nghe thấy."""
    while state.running:
        time.sleep(1)
        now = time.time()
        expired_peers = []

        # [VẤN ĐÁP]: Vì sao timeout 10s trong khi broadcast 3s?
        # Để chịu được việc rớt 2-3 gói UDP liên tiếp hoặc trễ mạng mà không bị chớp tắt online/offline.
        with state.peers_lock:
            # Duyệt trên bản sao list(...) để không bị lỗi RuntimeError khi del phần tử trong dict
            for name, info in list(state.peers.items()):
                if now - info["last_seen"] > state.PEER_TIMEOUT:
                    expired_peers.append(name)
                    del state.peers[name]

        for name in expired_peers:
            ui.safe_print(f"[*] {name} went offline")


def start():
    """Khởi động 3 thread discovery (daemon=True để tự tắt khi chương trình chính thoát)."""
    threading.Thread(target=udp_broadcaster, daemon=True).start()
    threading.Thread(target=udp_listener, daemon=True).start()
    threading.Thread(target=peer_cleaner, daemon=True).start()


def get_sorted_peers():
    """Trả về list [(name, info), ...] sắp theo tên để /list đánh số 1,2,3 ổn định."""
    with state.peers_lock:
        items = list(state.peers.items())
    return sorted(items, key=lambda p: p[0])


def resolve_peer(arg):
    """Đổi '2' hoặc 'Minh' thành tên peer. Trả về tên hoặc None nếu không tìm thấy."""
    sorted_peers = get_sorted_peers()

    if arg.isdigit():
        idx = int(arg) - 1
        if 0 <= idx < len(sorted_peers):
            return sorted_peers[idx][0]
        return None

    for name, _ in sorted_peers:
        if name.lower() == arg.lower():
            return name

    return None
