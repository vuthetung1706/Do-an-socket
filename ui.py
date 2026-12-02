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
  trong `state.input_buffer`, khi có tin đến / tiến độ file / trạng thái đang nhập
  thì dùng mã ANSI `\r\033[K` và `\033[1A` xóa vùng trạng thái tạm ở đáy console,
  in tin cố định (nếu có), rồi vẽ lại thanh trạng thái + dòng `> ` + `state.input_buffer`.
"""
import os
import shutil
import sys
import state

if os.name == "nt":
    import msvcrt

_prompt_active = False
_prompt_text = "> "
_typing_peer = None
_progress_bars = {}       # label -> (last_pct, formatted_line)
_drawn_status_count = 0   # Số dòng trạng thái tạm (typing + progress) đang vẽ phía trên prompt
_typing_callback = None   # Callback báo cho chat.py khi user đang gõ


def _is_interactive_tty():
    """Chỉ dùng điều khiển con trỏ ANSI nhiều dòng khi chạy trên console thật."""
    return os.name == "nt" and sys.stdin.isatty() and sys.stdout.isatty()


def _bar_chars():
    """Chọn ký tự thanh tiến độ (█/░ nếu console hỗ trợ UTF-8, ngược lại dùng #/-)."""
    enc = sys.stdout.encoding or "utf-8"
    try:
        "█░".encode(enc)
        return "█", "░"
    except (UnicodeEncodeError, LookupError):
        return "#", "-"


def _fit_line(text):
    """Cắt ngắn dòng trạng thái vừa 1 hàng terminal để tránh xuống hàng làm lệch mã ANSI \\033[1A."""
    cols = shutil.get_terminal_size((80, 24)).columns
    limit = max(20, cols - 1)
    if len(text) <= limit:
        return text
    return text[:limit - 3] + "..."


def _format_progress_bar(label, pct, done_suffix=""):
    """Tạo chuỗi thanh tiến độ ngang 20 ô: [*] Sending a.png [██████████░░░░░░░░░░] 50%."""
    fill_ch, empty_ch = _bar_chars()
    width = 20
    filled = max(0, min(width, (pct * width) // 100))
    bar = (fill_ch * filled) + (empty_ch * (width - filled))
    tail = f" [{bar}] {pct}%{done_suffix}"

    cols = shutil.get_terminal_size((80, 24)).columns
    max_label = max(10, cols - 1 - 4 - len(tail))  # 4 ký tự cho "[*] "
    short_label = label if len(label) <= max_label else label[:max_label - 3] + "..."
    return f"[*] {short_label}{tail}"


def _clear_bottom_locked():
    """Xóa sạch prompt hiện tại và các dòng trạng thái tạm ngay phía trên nó (gọi trong screen_lock)."""
    global _drawn_status_count
    sys.stdout.write("\r\033[K")
    for _ in range(_drawn_status_count):
        sys.stdout.write("\033[1A\r\033[K")
    _drawn_status_count = 0


def _render_bottom_locked():
    """Vẽ lại vùng trạng thái tạm (typing, progress bar) và dòng prompt (gọi trong screen_lock)."""
    global _drawn_status_count
    lines = []
    if _typing_peer:
        lines.append(_fit_line(f"[*] {_typing_peer} đang nhập..."))
    for _, line in _progress_bars.values():
        lines.append(_fit_line(line))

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
    """In 1 dòng thông báo/tin nhắn cố định mà không làm vỡ dòng đang gõ hay thanh tiến độ."""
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
    """Hiển thị thanh tiến độ ngang cập nhật tại chỗ trên 1 dòng; xong 100% thì chốt thành dòng cố định."""
    pct = 100 if total <= 0 else min(100, (done * 100) // total)

    if not _is_interactive_tty():
        # Fallback khi chạy qua pipe (test tự động): in theo mốc 20% để không spam log
        with state.screen_lock:
            prev_pct, _ = _progress_bars.get(label, (-1, ""))
            if done >= total:
                _progress_bars.pop(label, None)
                sys.stdout.write(_format_progress_bar(label, 100, " Done.") + "\n")
                sys.stdout.flush()
            elif pct // 20 != prev_pct // 20 and pct > 0:
                _progress_bars[label] = (pct, "")
                sys.stdout.write(_format_progress_bar(label, pct) + "\n")
                sys.stdout.flush()
        return

    with state.screen_lock:
        if done >= total:
            _clear_bottom_locked()
            _progress_bars.pop(label, None)
            sys.stdout.write(_format_progress_bar(label, 100, " Done.") + "\n")
            _render_bottom_locked()
            return

        prev_pct, _ = _progress_bars.get(label, (-1, ""))
        # Cập nhật thanh ngang mỗi khi tăng tối thiểu 2% để mượt mà không quá tải console
        if pct == prev_pct or (prev_pct >= 0 and pct - prev_pct < 2):
            return

        _clear_bottom_locked()
        _progress_bars[label] = (pct, _format_progress_bar(label, pct))
        _render_bottom_locked()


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
                    # Chỉ in lại dòng đã gõ nếu người dùng gõ lệnh '/', tin nhắn chat sẽ do handle_input in kèm tên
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
