"""
filetransfer.py - GỬI / NHẬN FILE (Owner: Người A)

Vai trò : truyền file qua TCP mà không chặn chat.
Chỉ được import: state, ui. KHÔNG import chat.py (tránh lỗi import vòng tròn).
Frame   : FILE|<filename>|<size>|<raw bytes>

[VẤN ĐÁP - VÌ SAO PHẢI MỞ KẾT NỐI TCP RIÊNG CHO MỖI LẦN GỬI FILE]:
- Đề bài yêu cầu: "Chatting must keep working while a file is being transferred".
- Nếu dùng chung socket chat với định dạng `FILE|<name>|<size>|<raw bytes>`, ta buộc phải
  giữ `send_lock` suốt quá trình truyền file (vài chục giây) để frame `MSG` không chen
  byte vào giữa nội dung file -> làm chat bị đứng cứng.
- Giải pháp: mở một kết nối TCP riêng mở đầu bằng `HF|<my_name>|`, chạy trong thread riêng.
  Chat đi đường chat, file đi đường file, song song hoàn toàn không cản trở nhau.
"""
import os
import socket
import threading
import state
import ui


def _unique_path(directory, filename):
    """Trả về đường dẫn chưa tồn tại (thêm hậu tố _1, _2... nếu trùng tên để không ghi đè file cũ)."""
    base, ext = os.path.splitext(filename)
    candidate = os.path.join(directory, filename)
    counter = 1
    while os.path.exists(candidate):
        candidate = os.path.join(directory, f"{base}_{counter}{ext}")
        counter += 1
    return candidate


def _safe_basename(filename):
    """Lấy phần tên file cuối để chống tấn công Path Traversal."""
    # [VẤN ĐÁP - BẢO MẬT PATH TRAVERSAL]:
    # Nếu peer độc hại gửi tên file dạng `../../evil.txt`, os.path.basename cắt bỏ đường dẫn
    # chỉ giữ lại `evil.txt` để đảm bảo file luôn nằm trong thư mục `downloads/`.
    # Đồng thời từ chối tên rỗng, ".", ".." hoặc tên chứa '|'.
    cleaned = filename.replace("\\", "/")
    name = os.path.basename(cleaned).strip()
    if name in ("", ".", "..") or "|" in name:
        return None
    return name


def _format_size(size):
    """Định dạng kích thước file gọn để hiển thị thông báo."""
    if size >= 100_000:
        return f"{size / 1_000_000:.1f} MB"
    return f"{size} bytes"


def send_file(name, path):
    """Kiểm tra file ở main thread rồi tạo thread _send_file_worker để trả quyền gõ chat ngay."""
    if not os.path.isfile(path):
        ui.safe_print(f"[!] File not found: {path}")
        return

    basename = os.path.basename(path)
    if not basename or "|" in basename:
        ui.safe_print("[!] Invalid file name (cannot be empty or contain '|')")
        return

    threading.Thread(target=_send_file_worker, args=(name, path), daemon=True).start()


def _send_file_worker(name, path):
    """THREAD: mở kết nối TCP riêng, gửi HF + header FILE rồi đọc/gửi từng chunk nhị phân."""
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
        return

    sock = None
    try:
        sock = socket.create_connection((ip, port), timeout=5)
        sock.settimeout(None)

        # Báo cho tcp_receiver bên kia biết đây là kết nối truyền file, không phải chat
        sock.sendall(f"HF|{state.my_name}|".encode("utf-8"))

        size = os.path.getsize(path)
        basename = os.path.basename(path)
        header = f"FILE|{basename}|{size}|".encode("utf-8")
        sock.sendall(header)

        ui.safe_print(f"[*] Sending {basename} ({_format_size(size)}) ...")

        # [VẤN ĐÁP]: Mở ở chế độ nhị phân ("rb") và đọc từng chunk 64 KB thay vì f.read()
        # để không làm tràn RAM khi truyền file dung lượng lớn (hàng trăm MB).
        done = 0
        label = f"Sending {basename}"
        with open(path, "rb") as f:
            while True:
                chunk = f.read(state.CHUNK_SIZE)
                if not chunk:
                    break
                sock.sendall(chunk)
                done += len(chunk)
                ui.show_progress(label, done, size)

        if size == 0:
            ui.show_progress(label, 0, 0)

    except (OSError, ValueError) as e:
        ui.safe_print(f"[!] Transfer failed ({path}): {e}")
    finally:
        if sock is not None:
            try:
                sock.close()
            except OSError:
                pass


def receive_file(sock, filename, size):
    """Bên nhận: đọc ĐÚNG size byte và ghi vào DOWNLOAD_DIR; lỗi giữa chừng thì xóa file dở."""
    os.makedirs(state.DOWNLOAD_DIR, exist_ok=True)
    safe_name = _safe_basename(filename)
    if safe_name is None:
        ui.safe_print("[!] Rejected unsafe file name")
        return

    path = _unique_path(state.DOWNLOAD_DIR, safe_name)
    remaining = size
    done = 0
    label = f"Receiving {safe_name}"

    try:
        # [VẤN ĐÁP]: Đặt khối `with open(...)` BÊN TRONG `try:` để nếu có lỗi xảy ra giữa chừng,
        # Python tự động đóng file TRƯỚC khi nhảy vào khối `except` -> khi đó os.remove(path)
        # mới xóa được file dở trên Windows (Windows khóa không cho xóa file đang mở).
        with open(path, "wb") as f:
            while remaining > 0:
                # Chỉ recv tối đa `remaining` byte để không đọc lấn ra ngoài phạm vi file
                chunk = sock.recv(min(state.CHUNK_SIZE, remaining))
                if not chunk:
                    raise ConnectionError("Sender closed connection before transfer completed")
                f.write(chunk)
                done += len(chunk)
                remaining -= len(chunk)
                ui.show_progress(label, done, size)

        if size == 0:
            ui.show_progress(label, 0, 0)

        ui.safe_print(f"[*] Received {safe_name} ({_format_size(size)}) saved to {path}")
    except (OSError, ConnectionError) as e:
        if os.path.exists(path):
            try:
                os.remove(path)
            except OSError:
                pass
        ui.safe_print(f"[!] Receive failed, partial file deleted: {e}")
