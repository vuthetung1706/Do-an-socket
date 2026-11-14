"""
ui.py - MÀN HÌNH CONSOLE (Owner: Người B)

Vai trò : mọi thứ liên quan đến in ra / đọc vào ở console.
Chỉ được import: state.
Quy tắc : file khác KHÔNG gọi print() trực tiếp, chỉ gọi safe_print / show_progress.

Giai đoạn: tuần 2-3 làm bản đơn giản (print/input) nhưng GIỮ NGUYÊN TÊN HÀM;
tuần 4 thay phần thân bằng bản chống vỡ dòng nhập, các file khác không phải sửa.
"""
import state


def enable_ansi():
    """Bật mã ANSI trên Windows (os.system("") hoặc colorama). Gọi 1 lần ở main."""
    # TODO: bật ANSI; trên Linux/Mac không cần làm gì
    pass


def safe_print(text):
    """In 1 dòng thông báo/tin nhắn mà không phá dòng đang gõ.
    Được gọi từ NHIỀU thread -> phải dùng state.screen_lock."""
    # TODO (tuần 2-3): chỉ cần print(text)
    # TODO (tuần 4), trong with state.screen_lock:
    #   1. in "\r\033[K" để xóa dòng nhập hiện tại
    #   2. in text kèm newline
    #   3. in lại "> " + state.input_buffer (end="", flush=True)
    pass


def show_progress(label, done, total):
    """Hiển thị tiến độ %, dùng chung cho gửi và nhận file."""
    # TODO: tính phần trăm; chỉ cập nhật khi % thay đổi (tránh spam)
    # TODO: khi done == total thì in "100% Done."
    # Gợi ý: cần quyết định ghi đè 1 dòng (\r) hay in dòng mới; cân nhắc
    #        việc chat vẫn đang chạy song song khi file đang truyền
    pass


def read_line(prompt="> "):
    """Đọc 1 dòng người dùng gõ (chạy ở main thread). Trả về chuỗi hoặc None nếu EOF."""
    # CÁCH A (prompt_toolkit): PromptSession + patch_stdout()
    # CÁCH B (thủ công):
    #   - đọc từng phím (msvcrt.getwch() trên Windows)
    #   - cập nhật state.input_buffer, vẽ lại dòng trong screen_lock
    #   - Enter: trả về buffer rồi xóa buffer; Backspace: bỏ ký tự cuối
    # Bản tạm tuần 2-3: input(prompt)
    pass
