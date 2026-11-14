"""
lanchat.py - ĐIỂM VÀO & LỆNH CLI (Owner: Người B)

Vai trò : argparse, khởi động các module, xử lý lệnh người dùng, vòng lặp nhập.
Được import tất cả. File này chỉ GỌI hàm của module khác, không tự mở socket
hay tự phân tích frame (thấy mình viết sock.recv ở đây = sai chỗ, chuyển sang chat.py).

Chạy: python lanchat.py --name Quan --port 5000
"""
import state
import ui
import discovery
import chat
import filetransfer


def parse_args():
    """--name (bắt buộc, không chứa '|'), --port (mặc định 5000)."""
    # TODO: argparse
    pass


def cmd_list():
    """/list: in ' 1. Minh (192.168.1.12) online' cho từng peer."""
    # TODO: dùng discovery.get_sorted_peers()
    pass


def cmd_chat(arg):
    """/chat <tên|số>: chọn peer, kết nối, đặt current_partner, hiện tin chưa đọc."""
    # TODO: discovery.resolve_peer -> chat.connect_to_peer -> state.current_partner (trong chat_lock)
    # TODO: in "[*] Connected to ..." rồi chat.show_unread
    pass


def cmd_send(arg):
    """/send <file>: gửi file cho current_partner."""
    # TODO: kiểm tra đã có partner chưa -> filetransfer.send_file
    pass


def cmd_leave():
    """/leave: gửi BYE, đóng chat hiện tại, current_partner = None."""
    # TODO
    pass


def cmd_status(arg):
    """/status <online|away>: cập nhật state.my_status."""
    # TODO: kiểm tra giá trị hợp lệ
    pass


def cmd_help():
    """/help: in danh sách lệnh."""
    # TODO
    pass


def cmd_quit():
    """/quit: gửi BYE tới mọi kết nối, state.running = False, đóng socket."""
    # TODO
    pass


def handle_input(line):
    """Dòng bắt đầu bằng '/' là lệnh, còn lại là tin nhắn tới current_partner."""
    # TODO: bỏ qua dòng rỗng
    # TODO: tách lệnh + tham số -> gọi cmd_* (if/elif hoặc dict); lệnh lạ -> gợi ý /help
    # TODO: tin nhắn: cần current_partner -> chat.send_chat, in lại "[Tên mình] ..."
    pass


def input_loop():
    """Vòng lặp ở main thread: ui.read_line -> handle_input, đến khi state.running = False."""
    # TODO
    pass


def main():
    # TODO 1: parse_args, gán state.my_name / state.my_tcp_port
    # TODO 2: ui.enable_ansi()
    # TODO 3: chat.start_server(port), discovery.start()
    # TODO 4: in "[*] Listening on TCP port ..." và "[*] Broadcasting presence on UDP port ..."
    # TODO 5: input_loop()
    # TODO 6: bắt KeyboardInterrupt -> cmd_quit() để thoát gọn
    pass


if __name__ == "__main__":
    main()
