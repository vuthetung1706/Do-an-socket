"""
test_framing.py - Kiểm thử framing TCP (7 ca theo Tuần 3, Bài 3.2).
Chạy: python test_framing.py
"""
import socket
import threading
import time
import chat


def test_1_basic_msg():
    a, b = socket.socketpair()
    try:
        a.sendall(b"MSG|5|hello")
        assert chat.read_frame(b) == ("MSG", "hello")
    finally:
        a.close()
        b.close()


def test_2_vietnamese_utf8():
    a, b = socket.socketpair()
    try:
        chat.send_msg(a, "xin chào")
        assert chat.read_frame(b) == ("MSG", "xin chào")
    finally:
        a.close()
        b.close()


def test_3_two_frames_glued():
    a, b = socket.socketpair()
    try:
        a.sendall(b"MSG|3|aaaMSG|3|bbb")
        assert chat.read_frame(b) == ("MSG", "aaa")
        assert chat.read_frame(b) == ("MSG", "bbb")
    finally:
        a.close()
        b.close()


def test_4_fragmented_delivery():
    a, b = socket.socketpair()
    raw = "MSG|15|tin nhắn dài!".encode("utf-8")
    # Sửa lại length đúng số byte UTF-8
    body = "tin nhắn dài!".encode("utf-8")
    raw = f"MSG|{len(body)}|".encode("utf-8") + body

    def sender():
        for i in range(0, len(raw), 2):
            a.sendall(raw[i:i + 2])
            time.sleep(0.005)

    t = threading.Thread(target=sender)
    t.start()
    try:
        assert chat.read_frame(b) == ("MSG", "tin nhắn dài!")
    finally:
        t.join()
        a.close()
        b.close()


def test_5_closed_mid_frame():
    a, b = socket.socketpair()
    try:
        a.sendall(b"MSG|10|abc")
        a.close()
        try:
            chat.read_frame(b)
            assert False, "Expected ConnectionError"
        except ConnectionError:
            pass
    finally:
        b.close()


def test_6_unknown_frame_type():
    a, b = socket.socketpair()
    try:
        a.sendall(b"XYZ|123|abc")
        try:
            chat.read_frame(b)
            assert False, "Expected ValueError"
        except ValueError:
            pass
    finally:
        a.close()
        b.close()


def test_7_header_too_long():
    a, b = socket.socketpair()
    try:
        a.sendall(b"A" * 100)
        try:
            chat.read_frame(b)
            assert False, "Expected ValueError"
        except ValueError:
            pass
    finally:
        a.close()
        b.close()


def test_8_typing_frame():
    a, b = socket.socketpair()
    try:
        chat.send_typing_frame(a, True)
        chat.send_typing_frame(a, False)
        assert chat.read_frame(b) == ("TYPING", True)
        assert chat.read_frame(b) == ("TYPING", False)
    finally:
        a.close()
        b.close()


def main():
    tests = [
        test_1_basic_msg,
        test_2_vietnamese_utf8,
        test_3_two_frames_glued,
        test_4_fragmented_delivery,
        test_5_closed_mid_frame,
        test_6_unknown_frame_type,
        test_7_header_too_long,
        test_8_typing_frame,
    ]
    for fn in tests:
        fn()
        print(f"[PASS] {fn.__name__}")
    print("All 8 framing tests passed!")


if __name__ == "__main__":
    main()
