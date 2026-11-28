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
  trong `state.input_buffer`, khi có tin đến thì dùng mã ANSI `\r\033[K` xóa dòng,
  in tin mới, rồi vẽ lại `> ` + `state.input_buffer`.
"""
import os
import sys
import threading
import state

if os.name == "nt":
    import msvcrt

_prompt_active = False
_prompt_text = "> "
_progress_lock = threading.Lock()
_progress_last = {}


def enable_ansi():
    """Bật xử lý mã ANSI (như \\033[K) trên console Windows."""
    if os.name == "nt":
        os.system("")


def safe_print(text):
    """In 1 dòng thông báo/tin nhắn mà không làm vỡ dòng người dùng đang gõ dở."""
    msg = str(text)
    # [VẤN ĐÁP]: Dùng screen_lock bảo vệ trọn vẹn 3 bước (xóa -> in -> vẽ lại),
    # đảm bảo 2 thread không bao giờ in đan xen ký tự vào giữa dòng của nhau.
    with state.screen_lock:
        if _prompt_active:
            # 1. \r đưa con trỏ về đầu dòng, \033[K xóa sạch dòng nhập hiện tại
            # 2. In nội dung tin mới kèm xuống dòng
            sys.stdout.write(f"\r\033[K{msg}\n")
            # 3. Vẽ lại dấu nhắc "> " và phần chữ người dùng đã gõ dở
            sys.stdout.write(f"{_prompt_text}{state.input_buffer}")
        else:
            sys.stdout.write(f"{msg}\n")
        sys.stdout.flush()  # Ép đẩy ra màn hình ngay lập tức (tránh bị giữ trong buffer)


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

    # [VẤN ĐÁP]: Không gọi safe_print bên trong _progress_lock để giữ lock ngắn nhất có thể
    if line_to_print is not None:
        safe_print(line_to_print)


def _read_line_windows(prompt):
    """Đọc từng phím trên console Windows, giữ buffer để safe_print vẽ lại được."""
    global _prompt_active, _prompt_text

    with state.screen_lock:
        _prompt_text = prompt
        state.input_buffer = ""
        _prompt_active = True
        sys.stdout.write(prompt)
        sys.stdout.flush()

    try:
        while state.running:
            ch = msvcrt.getwch()  # Đọc ngay 1 ký tự Unicode khi nhấn, không chờ Enter

            # Phím đặc biệt (mũi tên, F1..F12): Windows sinh 2 mã liên tiếp, phải đọc bỏ mã thứ 2
            if ch in ("\x00", "\xe0"):
                msvcrt.getwch()
                continue

            # Trong chế độ raw của getwch(), Ctrl+C trả về '\x03' chứ không tự ném KeyboardInterrupt
            if ch == "\x03":
                raise KeyboardInterrupt

            # Ctrl+Z / Ctrl+D -> xem như EOF
            if ch in ("\x1a", "\x04"):
                return None

            # Enter: chốt buffer, tắt cờ prompt rồi trả về nguyên dòng
            if ch in ("\r", "\n"):
                with state.screen_lock:
                    result = state.input_buffer
                    state.input_buffer = ""
                    _prompt_active = False
                    sys.stdout.write("\n")
                    sys.stdout.flush()
                return result

            # Backspace: xóa ký tự cuối trong buffer và vẽ lại dòng
            if ch in ("\x08", "\x7f"):
                with state.screen_lock:
                    if state.input_buffer:
                        state.input_buffer = state.input_buffer[:-1]
                        sys.stdout.write(f"\r\033[K{prompt}{state.input_buffer}")
                        sys.stdout.flush()
                continue

            # Ký tự in được: nối vào buffer và in ra
            if ch.isprintable():
                with state.screen_lock:
                    state.input_buffer += ch
                    sys.stdout.write(ch)
                    sys.stdout.flush()
    finally:
        with state.screen_lock:
            state.input_buffer = ""
            _prompt_active = False


def read_line(prompt="> "):
    """Đọc 1 dòng người dùng gõ (chạy ở main thread). Fallback sang input() nếu không phải TTY Windows."""
    if os.name == "nt" and sys.stdin.isatty():
        return _read_line_windows(prompt)

    try:
        return input(prompt)
    except EOFError:
        return None
