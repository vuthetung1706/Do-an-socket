"""
filetransfer.py - GỬI / NHẬN FILE (Owner: Người A)

Vai trò : truyền file qua TCP mà không chặn chat.
Chỉ được import: state, ui. KHÔNG import chat.py (tránh import vòng):
tự vòng lặp sock.recv(min(CHUNK_SIZE, còn_lại)) và tự dựng header b"FILE|...".
Frame   : FILE|<filename>|<size>|<raw bytes>

Cần chốt (và ghi vào báo cáo): dùng chung socket chat (bắt buộc send_locks)
hay mở kết nối TCP riêng cho mỗi lần gửi file.
"""
import state
import ui


def send_file(name, path):
    """Kiểm tra file rồi tạo thread _send_file_worker. Trả về ngay, không chặn chat."""
    # TODO: os.path.isfile? không có -> ui.safe_print lỗi và return
    # TODO: tên file không được chứa "|"
    # TODO: Thread(target=_send_file_worker, daemon=True).start()
    pass


def _send_file_worker(name, path):
    """THREAD: gửi header rồi từng chunk, gọi ui.show_progress sau mỗi chunk."""
    # TODO: header FILE|<basename>|<size>|
    # TODO: mở 'rb', đọc từng CHUNK_SIZE, sendall, cộng dồn số byte đã gửi
    # TODO: lỗi giữa chừng -> báo lỗi, đóng kết nối liên quan
    pass


def receive_file(sock, filename, size):
    """Bên nhận: đọc ĐÚNG size byte và ghi vào DOWNLOAD_DIR."""
    # TODO: tạo thư mục downloads (exist_ok=True)
    # TODO: os.path.basename(filename) để chống path traversal ("../")
    # TODO: xử lý trùng tên (xem _unique_path)
    # TODO: nhận theo chunk, ghi file, gọi ui.show_progress
    # TODO: lỗi/ngắt giữa chừng -> đóng file, os.remove(file dở), báo lỗi
    pass


def _unique_path(directory, filename):
    """Trả về đường dẫn chưa tồn tại (thêm hậu tố _1, _2... nếu trùng tên)."""
    # TODO
    pass
