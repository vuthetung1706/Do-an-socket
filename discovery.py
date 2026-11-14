"""
discovery.py - PHÁT HIỆN PEER BẰNG UDP (Owner: Người A)

Vai trò : broadcast sự hiện diện, lắng nghe, quản lý state.peers, timeout.
Chỉ được import: state, ui.
Gói tin : HELLO|<name>|<tcp_port>|<status>
"""
import state
import ui


def build_hello():
    """Trả về bytes của gói HELLO từ state.my_name, state.my_tcp_port, state.my_status."""
    # TODO
    pass


def parse_hello(data):
    """Phân tích gói UDP. Trả về (name, tcp_port, status) hoặc None nếu sai định dạng."""
    # TODO: decode, split("|"), kiểm tra đủ 4 phần, phần đầu == "HELLO", port là số
    pass


def udp_broadcaster():
    """THREAD: gửi HELLO mỗi state.BROADCAST_INTERVAL giây."""
    # TODO: socket UDP + SO_BROADCAST
    # TODO: while state.running: sendto tới 255.255.255.255 (và 127.255.255.255 để test 1 máy)
    # Lưu ý: đọc state.my_status MỖI vòng để /status có hiệu lực ngay
    pass


def udp_listener():
    """THREAD: nhận HELLO và cập nhật state.peers."""
    # TODO: socket UDP, SO_REUSEADDR (+ SO_REUSEPORT nếu có), bind(("", UDP_PORT))
    # TODO: settimeout để còn kiểm tra state.running
    # TODO: bỏ qua gói của chính mình
    # TODO: trong peers_lock: thêm/cập nhật peer (ip lấy từ địa chỉ gói), last_seen = time.time()
    # TODO: peer mới -> ui.safe_print("[*] X is online") (nên in SAU khi nhả lock)
    pass


def peer_cleaner():
    """THREAD: xóa peer quá state.PEER_TIMEOUT giây không nghe."""
    # TODO: mỗi ~1 giây, trong peers_lock duyệt (trên bản sao list) và xóa peer hết hạn
    # TODO: in "[*] X went offline" sau khi nhả lock
    pass


def start():
    """Khởi động 3 thread trên (daemon=True). lanchat.py chỉ cần gọi hàm này."""
    # TODO
    pass


def get_sorted_peers():
    """Trả về list [(name, info), ...] theo thứ tự ổn định để /list đánh số 1,2,3."""
    # TODO: lấy trong peers_lock, sắp xếp theo tên
    pass


def resolve_peer(arg):
    """Đổi '2' hoặc 'Minh' thành tên peer. Trả về tên hoặc None nếu không tìm thấy."""
    # TODO: nếu arg là số -> theo thứ tự get_sorted_peers(); ngược lại -> so tên
    pass
