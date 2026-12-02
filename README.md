# 🎓 ClassGuard — Phần Mềm Giám Sát Học Tập & Điểm Danh Tự Động cho Giảng Đường Đại Học

[![Build Windows Executables](https://github.com/ViperLe/Classguard/actions/workflows/build-windows.yml/badge.svg)](https://github.com/ViperLe/Classguard/actions/workflows/build-windows.yml)
![Platform](https://img.shields.io/badge/Platform-Windows%2010%2F11-0078D6)
![Python](https://img.shields.io/badge/Python-3.9%2B%20(Zero%20Dependencies)-3776AB)
![License](https://img.shields.io/badge/License-MIT%20(Mi%E1%BB%85n%20ph%C3%AD%20cho%20Gi%E1%BA%A3ng%20vi%C3%AAn)-16a34a)

**ClassGuard** là phần mềm **miễn phí 100%** dành cho giảng viên đại học, viết hoàn toàn bằng **Python thuần (0 thư viện ngoài bắt buộc)**, thiết kế tối giản để **mọi thầy cô và sinh viên không chuyên CNTT** đều dùng được ngay trong 10 giây.

👉 **Xem hướng dẫn chi tiết từng bước (dành cho Giảng viên & Sinh viên) tại: [HUONG_DAN_SU_DUNG.md](./HUONG_DAN_SU_DUNG.md)**

---

## ✨ Tính năng nổi bật

- **🚨 Cảnh báo im lặng Mức 2 (không làm ồn lớp) + Mức 1 & Mức 3 tùy chọn:**
  - Thẻ sinh viên mở mạng xã hội / game / giải trí tự động nhảy lên đầu màn hình Giảng viên và **nhấp nháy đỏ** kèm lý do & thời lượng (VD: `Nguyễn Văn A — Mở mạng xã hội (Tiktok) • 45 giây`).
  - Có nút **🔔 Nhắc riêng (Mức 1)** và **🔊 Hú loa cảnh báo (Mức 3)** trực tiếp trên từng sinh viên.
- **📷 Điểm danh chống gian lận thông minh:**
  - **Tự động dò tìm phòng học trên Wi-Fi/LAN** (sinh viên không cần nhập IP).
  - **Mã QR động + Mã 6 số đổi mỗi 8 giây** chiếu toàn màn hình (chống chụp gửi qua Zalo).
  - Hỗ trợ **tín hiệu siêu âm phòng học (18.5 kHz)**, kiểm tra **Wi-Fi BSSID** bộ phát phòng học và **Device Binding** (1 MSSV gắn 1 thiết bị).
- **📊 Chấm tự động Điểm chuyên cần (10% học phần):**
  - Lấy việc **ở lớp 100%, không lẻn ra ngoài về sớm** làm yếu tố quyết định điểm chuyên cần.
  - Watchdog phát hiện tắt ứng dụng / rời lớp sớm sau 18 giây.
  - Xuất trực tiếp ra bảng **Excel CSV tiếng Việt** chuẩn UTF-8 BOM.
- **🎯 Tương tác & Minh bạch:**
  - Chế độ **Nghe giảng / Thực hành (Lab) / Kiểm tra (cấm AI)**, nút **☕ Giờ giải lao**, **👀 Chú ý lên bảng (60s)**, **📊 Câu hỏi nhanh 30s (Quick Poll)** và **📈 Biểu đồ tập trung thời gian thực**.
  - Tự ngắt giám sát hoàn toàn khi hết tiết; tuyệt đối không lưu nội dung phím gõ (không keylogger), không chụp ảnh màn hình.
- **🛡 Chống bẻ khóa & Bảo vệ toàn vẹn học thuật:**
  - Ký mật mã **HMAC-SHA256 + Rolling Challenge + Sequence** trên từng gói tin Heartbeat.
  - Tự kiểm tra mã băm **SHA-256** các mô-đun giám sát lõi / bản `.exe` phát hành và cảnh báo máy ảo (VM).
  - Tích hợp thông báo đạo đức học thuật & bảo mật rõ ràng trong mã nguồn lõi.

---

## 🚀 Cách dùng nhanh trong 30 giây

### Cách 1: Tải bản `.exe` (Không cần cài Python)
1. Tải gói `ClassGuard_Windows_Bundle.zip` tại trang **Releases** (hoặc tab **Actions** -> bản build thành công mới nhất).
2. Giải nén:
   - Giảng viên bấm đúp **`ClassGuard_GiangVien.exe`** (giữ cùng thư mục với `student_release_digest.txt`).
   - Sinh viên bấm đúp **`ClassGuard_SinhVien.exe`**.

### Cách 2: Chạy trực tiếp bằng Python 3.9+ (0 thư viện cần cài)
- **Giảng viên:** Bấm đúp `Chay_GiangVien.bat` (hoặc chạy `python run_lecturer.py`).
- **Sinh viên:** Bấm đúp `Chay_SinhVien.bat` (hoặc chạy `python run_student.py`).

### Cách 3: Tự đóng gói thành file `.exe` trên máy Windows
Chạy tệp **`build_windows.bat`** -> nhận ngay 2 file `.exe` độc lập trong thư mục `dist/`.

---

## 🧪 Kiểm thử tự động

```bash
python -m unittest discover -s tests -v
```

---

## 📂 Cấu trúc dự án

```text
classguard/
├── HUONG_DAN_SU_DUNG.md          # Tài liệu hướng dẫn chi tiết cho Giảng viên & Sinh viên
├── README.md                     # Giới thiệu tổng quan trên GitHub
├── LICENSE                       # Giấy phép MIT (Miễn phí cho giáo dục)
├── Chay_GiangVien.bat            # Khởi chạy 1-click trên Windows (Giảng viên)
├── Chay_SinhVien.bat             # Khởi chạy 1-click trên Windows (Sinh viên)
├── build_windows.bat             # Đóng gói tự động ra 2 file .exe độc lập
├── run_lecturer.py               # Điểm vào ứng dụng Giảng viên
├── run_student.py                # Điểm vào ứng dụng Sinh viên
├── .github/workflows/
│   └── build-windows.yml         # Tự động test & biên dịch bản .exe Windows trên GitHub
├── classguard/
│   ├── integrity.py              # Thông báo đạo đức, kiểm tra SHA-256, HMAC, Device Binding, Anti-VM
│   ├── protocol.py               # Quy tắc giám sát, mã QR/PIN động 8s, công thức điểm chuyên cần 10%
│   ├── win_monitor.py            # Giám sát Windows Native (Win32 ctypes — đã bỏ chuyển tab liên tục)
│   ├── qrcode_pure.py            # Bộ tạo mã QR chuẩn ISO/IEC 18004 thuần Python
│   ├── audio_beacon.py           # Âm cảnh báo Mức 3 & sóng siêu âm phòng học 18.5 kHz
│   ├── lan_discovery.py          # Tự động dò phòng học qua UDP Broadcast & đọc Wi-Fi BSSID
│   ├── database.py               # SQLite cục bộ & xuất Excel CSV tiếng Việt (UTF-8 BOM)
│   ├── lecturer_server.py        # Classroom Hub Server & Watchdog chống rời lớp sớm
│   ├── dashboard_ui.py           # Giao diện Dashboard Giảng viên tiếng Việt (100% offline)
│   ├── lecturer_app.py           # Trình khởi chạy thân thiện cho Giảng viên
│   ├── student_client.py         # Lõi kết nối Heartbeat ký mật mã của Sinh viên
│   └── student_app.py            # Ứng dụng Desktop Tkinter cho Sinh viên
└── tests/
    └── test_classguard.py        # Bộ kiểm thử đơn vị & tích hợp đầu-cuối
```
