"""
ClassGuard — Trình khởi chạy 1-Click cho Giảng viên.
- Bấm chạy -> tự khởi động Classroom Hub Server cục bộ + tự mở Bảng điều khiển trên trình duyệt.
- Hiển thị cửa sổ trạng thái gọn nhẹ bằng tiếng Việt để giảng viên dễ dàng mở lại trang điều khiển
  hoặc tắt máy chủ khi kết thúc buổi dạy.
"""

from __future__ import annotations

import argparse
import time
import webbrowser

from .lecturer_server import ClassroomHub
from .protocol import DEFAULT_HTTP_PORT


def main() -> None:
    parser = argparse.ArgumentParser(description="ClassGuard — Ứng dụng Giảng viên")
    parser.add_argument("--port", type=int, default=DEFAULT_HTTP_PORT, help="Cổng chạy máy chủ cục bộ")
    parser.add_argument("--headless", action="store_true", help="Chạy không mở giao diện Tkinter")
    parser.add_argument("--no-browser", action="store_true", help="Không tự mở trình duyệt")
    args = parser.parse_args()

    hub = ClassroomHub(port=args.port)
    lan_ip, port = hub.start_server()
    local_url = f"http://127.0.0.1:{port}"
    lan_url = f"http://{lan_ip}:{port}"

    print("=" * 64)
    print("  CLASSGUARD — MÁY CHỦ GIẢNG VIÊN ĐÃ SẴN SÀNG!")
    print(f"  Bảng điều khiển : {local_url}")
    print(f"  Địa chỉ mạng LAN: {lan_url}")
    print("=" * 64)

    if not args.no_browser:
        try:
            webbrowser.open(local_url)
        except Exception:
            pass

    if args.headless:
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            pass
        finally:
            hub.stop_server()
        return

    # Cửa sổ nhỏ gọn, thân thiện cho giảng viên không chuyên CNTT
    try:
        import tkinter as tk
    except Exception:
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            hub.stop_server()
        return

    root = tk.Tk()
    root.title("ClassGuard — Máy Chủ Giảng Viên")
    root.geometry("500x275")
    root.resizable(False, False)
    root.configure(bg="#f8fafc")

    header = tk.Frame(root, bg="#1e3a8a", pady=12, padx=16)
    header.pack(fill="x")
    tk.Label(
        header,
        text="🎓 ClassGuard — Máy Chủ Giảng Viên",
        font=("Segoe UI", 13, "bold"),
        fg="#ffffff",
        bg="#1e3a8a",
    ).pack(anchor="w")

    body = tk.Frame(root, bg="#f8fafc", padx=18, pady=14)
    body.pack(fill="both", expand=True)

    tk.Label(
        body,
        text="🟢 Hệ thống đang chạy (Miễn phí • Hoạt động cục bộ trên Wi-Fi lớp)",
        font=("Segoe UI", 10, "bold"),
        fg="#15803d",
        bg="#f8fafc",
        wraplength=460,
        justify="left",
    ).pack(anchor="w")

    tk.Label(
        body,
        text=f"Địa chỉ phòng học LAN: {lan_ip}:{port}",
        font=("Segoe UI", 10),
        fg="#334155",
        bg="#f8fafc",
    ).pack(anchor="w", pady=(6, 14))

    tk.Button(
        body,
        text="🌐  Mở Bảng Điều Khiển Giảng Viên",
        command=lambda: webbrowser.open(local_url),
        font=("Segoe UI", 11, "bold"),
        bg="#2563eb",
        fg="#ffffff",
        relief="flat",
        pady=10,
        cursor="hand2",
    ).pack(fill="x", pady=(0, 8))

    def shutdown() -> None:
        hub.stop_server()
        root.destroy()

    tk.Button(
        body,
        text="⏹  Tắt Máy Chủ & Thoát",
        command=shutdown,
        font=("Segoe UI", 10, "bold"),
        bg="#e2e8f0",
        fg="#0f172a",
        relief="flat",
        pady=8,
        cursor="hand2",
    ).pack(fill="x")

    root.protocol("WM_DELETE_WINDOW", shutdown)
    root.mainloop()
