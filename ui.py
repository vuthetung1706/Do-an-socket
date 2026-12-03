"""
ui.py - MÀN HÌNH CONSOLE (Owner: Người B)

Vai trò : mọi thứ liên quan đến in ra / đọc vào ở console.
Chỉ được import: state.
Quy tắc : file khác KHÔNG gọi print() trực tiếp, chỉ gọi safe_print / show_progress.

[VẤN ĐÁP - VÌ SAO KHÔNG DÙNG input() THUẦN]:
- Console truyền thống không có ô nhập riêng; nếu một thread nền in tin nhắn đúng lúc
  người dùng đang gõ dở bằng input(), chữ sẽ bị chen ngang và input() không biết
  đoạn đang gõ dở là gì để vẽ lại.
- Giải pháp (Mục 4.3 đề bài): dùng msvcrt.getwch() đọc từng phím, giữ chữ đang gõ
  trong `state.input_buffer`, khi có tin đến hoặc trạng thái đang nhập
  thì dùng mã ANSI `\r\033[K` (và `\033[1A` nếu có dòng đang nhập) xóa vùng tạm ở đáy,
  in tin cố định, rồi vẽ lại trạng thái đang nhập + dòng `> ` + `state.input_buffer`.
"""
import os
import shutil
import sys
import threading
import state

if os.name == "nt":
    import msvcrt

_prompt_active = False
_prompt_text = "> "
_typing_peer = None
_drawn_status_count = 0   # Số dòng trạng thái tạm (typing) đang vẽ phía trên prompt
_typing_callback = None   # Callback báo cho chat.py khi user đang gõ
_progress_lock = threading.Lock()
_progress_last = {}


def _is_interactive_tty():
    """Chỉ dùng điều khiển con trỏ ANSI nhiều dòng khi chạy trên console thật."""
    return os.name == "nt" and sys.stdin.isatty() and sys.stdout.isatty()


def _fit_line(text):
    """Cắt ngắn dòng trạng thái vừa 1 hàng terminal để tránh xuống hàng làm lệch mã ANSI \\033[1A."""
    cols = shutil.get_terminal_size((80, 24)).columns
    limit = max(20, cols - 1)
    if len(text) <= limit:
        return text
    return text[:limit - 3] + "..."


def _clear_bottom_locked():
    """Xóa sạch prompt hiện tại và dòng trạng thái tạm ngay phía trên nó (gọi trong screen_lock)."""
    global _drawn_status_count
    sys.stdout.write("\r\033[K")
    for _ in range(_drawn_status_count):
        sys.stdout.write("\033[1A\r\033[K")
    _drawn_status_count = 0


def _render_bottom_locked():
    """Vẽ lại dòng trạng thái đang nhập (nếu có) và dòng prompt (gọi trong screen_lock)."""
    global _drawn_status_count
    lines = []
    if _typing_peer:
        lines.append(_fit_line(f"[*] {_typing_peer} đang nhập..."))

    for line in lines:
        sys.stdout.write(line + "\n")
    _drawn_status_count = len(lines)

    if _prompt_active:
        sys.stdout.write(f"{_prompt_text}{state.input_buffer}")
    sys.stdout.flush()


def enable_ansi():
    """Bật xử lý mã ANSI (như \\033[K, \\033[1A) trên console Windows."""
    if os.name == "nt":
        os.system("")


def set_typing_callback(callback):
    """Đăng ký hàm nhận nội dung buffer mỗi khi người dùng gõ phím."""
    global _typing_callback
    _typing_callback = callback


def set_peer_typing(name, is_typing):
    """Cập nhật dòng '[*] <name> đang nhập...' tại chỗ mà không làm trôi lịch sử chat."""
    global _typing_peer
    new_val = name if is_typing else None

    if not _is_interactive_tty():
        _typing_peer = new_val
        return

    with state.screen_lock:
        if _typing_peer == new_val:
            return
        _clear_bottom_locked()
        _typing_peer = new_val
        _render_bottom_locked()


def safe_print(text):
    """In 1 dòng thông báo/tin nhắn cố định mà không làm vỡ dòng đang gõ."""
    msg = str(text)
    with state.screen_lock:
        if _is_interactive_tty():
            _clear_bottom_locked()
            sys.stdout.write(f"{msg}\n")
            _render_bottom_locked()
        else:
            sys.stdout.write(f"{msg}\n")
            sys.stdout.flush()


def show_progress(label, done, total):
    """Hiển thị tiến độ %, cập nhật theo từng mốc 10% để tránh spam màn hình khi chat."""
    if total <= 0:
        pct = 100
    else:
        pct = min(100, done * 100 // total)
    milestone = pct // 10

    line_to_print = None
    with _progress_lock:
        last = _progress_last.get(label, -1)
        if done >= total:
            _progress_last.pop(label, None)
            line_to_print = f"[*] {label} ... 100% Done."
        elif milestone != last and milestone > 0:
            _progress_last[label] = milestone
            line_to_print = f"[*] {label} ... {milestone * 10}%"

    if line_to_print is not None:
        safe_print(line_to_print)


def _notify_typing(text):
    """Gọi callback bên ngoài screen_lock để tránh giữ khóa khi gửi mạng."""
    if _typing_callback is not None:
        _typing_callback(text)


def _read_line_windows(prompt):
    """Đọc từng phím trên console Windows, giữ buffer để safe_print vẽ lại được."""
    global _prompt_active, _prompt_text

    with state.screen_lock:
        _clear_bottom_locked()
        _prompt_text = prompt
        state.input_buffer = ""
        _prompt_active = True
        _render_bottom_locked()

    try:
        while state.running:
            ch = msvcrt.getwch()

            if ch in ("\x00", "\xe0"):
                msvcrt.getwch()
                continue

            if ch == "\x03":
                raise KeyboardInterrupt

            if ch in ("\x1a", "\x04"):
                return None

            if ch in ("\r", "\n"):
                with state.screen_lock:
                    _clear_bottom_locked()
                    result = state.input_buffer
                    state.input_buffer = ""
                    _prompt_active = False
                    if result.strip().startswith("/"):
                        sys.stdout.write(f"{prompt}{result}\n")
                    _render_bottom_locked()
                _notify_typing("")
                return result

            if ch in ("\x08", "\x7f"):
                buf_snapshot = None
                with state.screen_lock:
                    if state.input_buffer:
                        state.input_buffer = state.input_buffer[:-1]
                        sys.stdout.write(f"\r\033[K{prompt}{state.input_buffer}")
                        sys.stdout.flush()
                        buf_snapshot = state.input_buffer
                if buf_snapshot is not None:
                    _notify_typing(buf_snapshot)
                continue

            if ch.isprintable():
                with state.screen_lock:
                    state.input_buffer += ch
                    sys.stdout.write(ch)
                    sys.stdout.flush()
                    buf_snapshot = state.input_buffer
                _notify_typing(buf_snapshot)
    finally:
        with state.screen_lock:
            state.input_buffer = ""
            _prompt_active = False


def read_line(prompt="> "):
    """Đọc 1 dòng người dùng gõ (chạy ở main thread). Fallback sang input() nếu không phải TTY Windows."""
    if _is_interactive_tty():
        return _read_line_windows(prompt)

    try:
        return input(prompt)
    except EOFError:
        return None
