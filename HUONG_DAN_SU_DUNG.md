# 📘 HƯỚNG DẪN SỬ DỤNG CHI TIẾT — CLASSGUARD (PHIÊN BẢN WINDOWS)

Tài liệu này được viết theo ngôn ngữ **đơn giản, dễ hiểu nhất** dành cho **Thầy/Cô giảng viên và Sinh viên không chuyên về Công nghệ thông tin**.

---

## MỤC LỤC
1. [Tải và cài đặt phần mềm (2 cách)](#1-tải-và-cài-đặt-phần-mềm-2-cách)
2. [Hướng dẫn dành cho GIẢNG VIÊN (từng bước trên lớp)](#2-hướng-dẫn-dành-cho-giảng-viên-từng-bước-trên-lớp)
3. [Hướng dẫn dành cho SINH VIÊN (điểm danh trong 10 giây)](#3-hướng-dẫn-dành-cho-sinh-viên-điểm-danh-trong-10-giây)
4. [Cách tính Điểm chuyên cần (10% học phần) & Xuất Excel](#4-cách-tính-điểm-chuyên-cần-10-học-phần--xuất-excel)
5. [Các hành vi được giám sát & Cam kết quyền riêng tư](#5-các-hành-vi-được-giám-sát--cam-kết-quyền-riêng-tư)
6. [Xử lý các tình huống thường gặp trên giảng đường (FAQ)](#6-xử-lý-các-tình-huống-thường-gặp-trên-giảng-đường-faq)
7. [Dành cho người muốn tự đóng gói file `.exe` trên Windows](#7-dành-cho-người-muốn-tự-đóng-gói-file-exe-trên-windows)

---

## 1. Tải và cài đặt phần mềm (2 cách)

### ✅ Cách 1: Dùng bản `.exe` bấm đúp chạy ngay (Khuyên dùng — KHÔNG cần cài Python)
1. Vào mục **Releases** (bên phải trang GitHub của dự án) và tải tệp **`ClassGuard_Windows_Bundle.zip`** mới nhất.
2. Giải nén tệp `.zip` ra một thư mục (ví dụ `Desktop\ClassGuard`). Bên trong có:
   - **`ClassGuard_GiangVien.exe`** (kèm tệp `student_release_digest.txt` để cùng thư mục): Dùng cho **Thầy/Cô Giảng viên**.
   - **`ClassGuard_SinhVien.exe`**: Gửi cho **Sinh viên** trong lớp cài/chạy trên laptop Windows.
3. Khi mở lần đầu trên Windows:
   - Nếu Windows hiện bảng xanh *"Windows protected your PC"* -> bấm **More info (Thông tin thêm)** -> bấm **Run anyway (Vẫn chạy)**.
   - Nếu hiện cửa sổ **Windows Defender Firewall** hỏi quyền mạng -> tick chọn **Private networks** và **Public networks** (mạng trường) -> bấm **Allow access (Cho phép truy cập)**. *(Bước này chỉ cần làm 1 lần duy nhất để máy sinh viên nhìn thấy máy giảng viên qua Wi-Fi trường).*

### 💻 Cách 2: Chạy trực tiếp từ mã nguồn Python (nếu máy đã cài Python 3.9+)
- **Không cần cài thêm bất kỳ thư viện nào (`pip install` = 0)!**
- Tải mã nguồn về máy, giải nén:
  - Giảng viên bấm đúp **`Chay_GiangVien.bat`**.
  - Sinh viên bấm đúp **`Chay_SinhVien.bat`**.

---

## 2. Hướng dẫn dành cho GIẢNG VIÊN (từng bước trên lớp)

### Bước 1: Mở phần mềm & Kết nối Wi-Fi trường
1. Kết nối laptop của thầy/cô vào **Wi-Fi của trường/phòng học**.
2. Bấm đúp **`ClassGuard_GiangVien.exe`** (hoặc `Chay_GiangVien.bat`).
3. Trình duyệt web sẽ **tự động mở Bảng điều khiển Giảng viên**. *(Nếu lỡ tay đóng trình duyệt, chỉ cần bấm nút **"🌐 Mở Bảng Điều Khiển Giảng Viên"** ở cửa sổ nhỏ đang chạy).*

### Bước 2: Nhập danh sách sinh viên của lớp (làm 1 lần đầu học kỳ)
1. Bấm nút **"📋 Nhập Danh Sách Lớp (Sĩ số)"**.
2. Copy cột `MSSV` và `Họ và tên` từ file Excel danh sách lớp, dán vào ô nhập (mỗi dòng 1 sinh viên theo dạng `MSSV, Họ và tên` hoặc dán trực tiếp từ Excel có dấu Tab đều được).
3. Bấm **"💾 Lưu danh sách"**.
   - Nhờ bước này, thầy/cô sẽ thấy ngay trên màn hình: **Tổng sĩ số lớp**, **bao nhiêu bạn đã cài & vào lớp**, và **những bạn nào chưa cài / vắng mặt** ở tab *⏳ Chưa cài / Vắng mặt*.

### Bước 3: Bắt đầu tiết học & Chiếu mã QR điểm danh động
1. Nhập **Tên môn học**, **Phòng học**, **Tên Giảng viên** và chọn **Chế độ giám sát**:
   - **Nghe giảng (Tiêu chuẩn):** Cấm Mạng xã hội, Game, Phim, TMĐT, YouTube, Nhắn tin, gõ phím liên tục ≥ 5 phút ngoài app học tập, treo máy AFK ≥ 15 phút.
   - **Thực hành / Lab (Linh hoạt):** Cho phép mở YouTube xem hướng dẫn và Zalo/Chat nhóm trao đổi bài.
   - **Kiểm tra / Thi (Nghiêm ngặt):** Cấm toàn bộ giải trí **và cấm cả công cụ AI** (ChatGPT, Claude, Gemini, Grok...).
2. Bấm nút xanh **"▶ Bắt Đầu Tiết Học & Mở Điểm Danh"**.
3. Bấm **"📷 Chiếu Mã QR Điểm Danh"** (hoặc *"🖥 Phóng To Lên Máy Chiếu"*) để hiển thị **Mã QR động + Mã 6 chữ số lớn** lên màn chiếu.
   - Mã tự động xoay mới sau mỗi **8 giây** để chống sinh viên chụp ảnh gửi qua Zalo cho bạn ở ngoài phòng học.
   - Có thể tick thêm **"🔊 Phát sóng siêu âm xác thực phòng học (18.5 kHz)"** để phát tín hiệu siêu âm đi kèm trong phòng học.

### Bước 4: Theo dõi lớp học trong giờ giảng
- **Cảnh báo im lặng Mức 2 (Mặc định — không làm ồn lớp):**
  - Sinh viên đang tập trung có thẻ **màu xanh lá**.
  - Sinh viên mở TikTok, Facebook, Game, Shopee... sẽ **tự động nhảy lên đầu danh sách và NHẤP NHÁY ĐỎ** kèm lý do cụ thể (VD: `Nguyễn Văn An — Mở mạng xã hội (Tiktok) • 45 giây`). Thầy/cô chỉ cần nhìn màn hình và nhẹ nhàng gọi tên bạn đó trả lời câu hỏi.
- **Các nút thao tác trực tiếp trên từng thẻ sinh viên:**
  - **🔔 Nhắc riêng:** Hiện hộp thoại nhắc nhở nhẹ nhàng chỉ trên máy của bạn đó.
  - **🔊 Hú loa cảnh báo (Mức 3):** Phát tiếng còi cảnh báo lớn từ loa máy sinh viên để cả lớp nghe thấy khi sinh viên cố tình tái phạm nhiều lần.
  - **✓ Có phép:** Bấm vào nút này khi sinh viên xin phép ra ngoài/về sớm chính đáng để không bị trừ điểm chuyên cần.
- **Các công cụ điều khiển cả lớp trên thanh công cụ:**
  - **☕ Giờ Giải Lao:** Tạm dừng giám sát toàn lớp để sinh viên nghỉ ngơi, nhắn tin thoải mái mà không bị báo lỗi hay trừ điểm. Hết giờ giải lao bấm **"▶ Tiếp Tục Tiết Học"**.
  - **👀 Chú Ý Lên Bảng (60s):** Hiện bảng nhắc nổi trên màn hình toàn bộ sinh viên trong 60 giây khi thầy/cô chuẩn bị giảng phần kiến thức cực kỳ quan trọng.
  - **📊 Gửi Câu Hỏi Nhanh (30s):** Bắn 1 câu hỏi trắc nghiệm ngắn lên màn hình mọi sinh viên trong 30 giây — vừa giúp lớp tương tác tỉnh ngủ, vừa xác minh sinh viên thực sự đang ngồi trước máy nghe giảng.
  - **Bảng Quy tắc bên cột phải:** Thầy/cô có thể tick bật/tắt ngay lập tức (VD: đang dạy muốn cho lớp mở YouTube xem 1 video minh họa thì bỏ tick *"Cấm YouTube"* trong 5 phút rồi tick lại).

### Bước 5: Kết thúc tiết học & Xuất bảng điểm chuyên cần 10%
1. Hết giờ, bấm nút đỏ **"⏹ Kết Thúc Tiết Học"**.
   - **Quan trọng:** Ngay khi bấm nút này, ứng dụng trên máy toàn bộ sinh viên sẽ **tự động tắt giám sát hoàn toàn** và hiện thông báo màu xám *"Đã tắt hoàn toàn giám sát"*.
2. Bấm **"📥 Xuất Excel (10%)"** để tải ngay file `.csv` về máy. Mở trực tiếp bằng Microsoft Excel (đã mã hóa UTF-8 BOM, hiển thị chuẩn dấu tiếng Việt 100%).

---

## 3. Hướng dẫn dành cho SINH VIÊN (điểm danh trong 10 giây)

1. Kết nối laptop Windows vào **cùng mạng Wi-Fi của trường/phòng học**.
2. Bấm đúp mở **`ClassGuard_SinhVien.exe`** (hoặc `Chay_SinhVien.bat`).
3. Chờ 1–2 giây, mục **1. Chọn phòng học** sẽ **tự động hiện tên môn học & phòng học của Giảng viên** (không cần nhập địa chỉ IP). Bấm chọn lớp của mình.
   - *(Nếu Wi-Fi một số trường chặn tự dò phòng, tick vào dòng "Nhập địa chỉ máy Giảng viên thủ công" và gõ dãy số IP hiển thị ở góc trên màn hình Giảng viên).*
4. Nhập **MSSV**, **Họ và tên** (chỉ cần gõ lần đầu, các buổi sau tự động điền sẵn).
5. Nhìn lên màn chiếu, nhập **Mã điểm danh 6 chữ số** đang hiển thị -> bấm **"✓ ĐIỂM DANH & VÀO LỚP HỌC"**.
6. **Thu nhỏ (Minimize) cửa sổ ứng dụng** xuống thanh tác vụ và học bình thường (không đóng dấu `X` khi tiết học chưa kết thúc).
   - Bạn luôn nhìn thấy **Tỷ lệ hiện diện (%)**, **Điểm tập trung (/100)** và **Điểm chuyên cần dự kiến (/10)** của chính mình theo thời gian thực.
   - Khi thấy thanh trên cùng chuyển sang màu xám **⚪ TIẾT HỌC ĐÃ KẾT THÚC — ĐÃ TẮT HOÀN TOÀN GIÁM SÁT**, bạn có thể đóng ứng dụng bình thường.

---

## 4. Cách tính Điểm chuyên cần (10% học phần) & Xuất Excel

Hệ thống lấy **sự hiện diện 100% trọn vẹn trong lớp, không lẻn ra ngoài về sớm** làm yếu tố quyết định điểm chuyên cần buổi học (thang 10, tự động quy đổi sang trọng số **10% học phần** tương ứng thang `0.00 -> 1.00`):

| Thành phần | Trọng số | Cách tính |
| :--- | :---: | :--- |
| **Hiện diện đủ 100% tiết học** *(đã trừ giờ giải lao)* | **8.0 / 10 điểm** | Hiện diện ≥ 95% và không bỏ về sớm đạt trọn **8.0 điểm**. Từ 50%–94% tính theo tỷ lệ phần trăm thời gian có mặt thực tế. Dưới 50% -> **0 điểm**. |
| **Điểm tập trung học tập (Focus Score)** | **2.0 / 10 điểm** | Khởi đầu `100/100`. Giảm dần theo tỷ lệ thời gian mở ứng dụng bị cấm, số lần vi phạm và bỏ lỡ Câu hỏi nhanh (Quick Poll). |
| **Xử lý lẻn về sớm / tự ý tắt app giữa tiết** | **Trừ nặng** | Nếu đóng ứng dụng hoặc mất tín hiệu trước khi giảng viên kết thúc tiết (không có phép): **trừ 3.0 điểm và điểm tối đa không vượt quá 5.0/10**. |
| **Đi trễ > 10 phút** | Trừ nhẹ | Trừ 0.05 điểm cho mỗi phút trễ sau phút thứ 10 (tối đa -1.5 điểm). |
| **Can thiệp / chỉnh sửa phần mềm gian lận** | **0.0 điểm** | Tự động gắn cờ đỏ và đánh `0.0/10` chuyên cần buổi học. |

File Excel xuất ra gồm đủ các cột: `STT`, `MSSV`, `Họ và tên`, `Trạng thái`, `Giờ vào lớp`, `Tỷ lệ hiện diện (%)`, `Lẻn về sớm`, `Số lần vi phạm`, `Thời gian mất tập trung (giây)`, `Điểm tập trung (/100)`, `Điểm chuyên cần (/10)`, `Điểm quy đổi 10% môn học (/1.0)`, `Nhận xét`.

---

## 5. Các hành vi được giám sát & Cam kết quyền riêng tư

### ✅ Những gì ĐƯỢC giám sát (chỉ trong giờ học):
- Mở Mạng xã hội (Facebook, TikTok, Instagram, Threads, X/Twitter, Reddit...).
- Mở Game / Giả lập game (Steam, Riot/LoL, Valorant, Roblox, BlueStacks...).
- Mở giải trí / phim / bóng đá / livestream (Netflix, Twitch, FPT Play, VieON...).
- Mở sàn thương mại điện tử (Shopee, Lazada, Tiki, TikTok Shop...).
- Mở YouTube, ứng dụng nhắn tin (Zalo, Messenger, Discord), công cụ AI (tùy giảng viên bật/tắt).
- Cửa sổ nổi Picture-in-Picture / chia đôi màn hình mở giải trí.
- Gõ bàn phím liên tục ≥ 5 phút **ngoài** ứng dụng học tập/ghi chú (miễn trừ hoàn toàn cho Word, Excel, PowerPoint, Notion, OneNote, Obsidian, Google Docs, VS Code, PyCharm, IntelliJ...).
- Treo máy không tương tác (AFK ≥ 15 phút) và hành vi tắt ứng dụng / rời lớp sớm.
- *(Đã bỏ tính năng bắt lỗi chuyển tab liên tục để không gây phiền khi sinh viên tra cứu tài liệu).*

### 🔒 Cam kết minh bạch & bảo vệ dữ liệu sinh viên:
- **KHÔNG** ghi lại nội dung chữ/mật khẩu sinh viên gõ (tuyệt đối không phải keylogger).
- **KHÔNG** chụp ảnh màn hình, không bật webcam hay micro lén.
- **KHÔNG** chạy ngầm theo dõi ngoài tiết học: Chỉ kích hoạt khi sinh viên tự bấm điểm danh vào lớp và **tự động ngắt hoàn toàn** ngay khi giảng viên bấm *Kết thúc tiết học*.
- Dữ liệu lưu cục bộ bằng SQLite trên máy giảng viên, không gửi lên bên thứ ba.

---

## 6. Xử lý các tình huống thường gặp trên giảng đường (FAQ)

**1. Sinh viên báo "MSSV đã đăng ký trên máy khác" khi đổi laptop mới?**
> Do tính năng **Device Binding** chống điểm danh hộ. Thầy/cô vào tab **⏳ Chưa cài / Vắng mặt** -> tìm tên sinh viên đó -> bấm nút **"🔓 Mở khóa đổi máy"** là sinh viên điểm danh lại được ngay.

**2. Sinh viên dùng Wi-Fi trường nhưng không tự thấy phòng học trong danh sách?**
> Một số bộ phát Wi-Fi đại học chặn gói tin phát rộng (UDP Broadcast / Client Isolation). Cách xử lý: Sinh viên tick vào **"Nhập địa chỉ máy Giảng viên thủ công"**, nhập dãy IP hiển thị ở thanh tiêu đề màu xanh trên máy giảng viên (VD: `10.10.25.14`, cổng `8765`). Nếu vẫn không kết nối được, kiểm tra xem máy giảng viên đã cho phép `ClassGuard` qua **Windows Firewall** chưa, hoặc thầy/cô có thể bật **Mobile Hotspot** trực tiếp từ laptop Windows cho các máy trong lớp kết nối điểm danh.

**3. Sinh viên bị rớt mạng 20 giây rồi kết nối lại có bị mất hết thời gian học trước đó không?**
> **Không.** Sinh viên chỉ cần nhập lại mã 6 số đang chiếu trên bảng để vào lại lớp — hệ thống tự động cộng nối tiếp thời lượng đã hiện diện trước đó và bỏ trạng thái mất kết nối.

**4. Làm sao biết sinh viên có đang ngồi ở quán cà phê/căng-tin chung Wi-Fi trường không?**
> Ngoài việc mã QR/PIN 6 số đổi mỗi 8 giây trên máy chiếu, hệ thống còn so sánh **Wi-Fi BSSID** (địa chỉ MAC của cục phát Wi-Fi trong phòng). Nếu sinh viên kết nối từ cục phát Wi-Fi ở tòa nhà khác, thẻ sinh viên sẽ hiện cảnh báo màu vàng: *📡 Cảnh báo: Đang bắt Wi-Fi khác phòng với máy Giảng viên*.

---

## 7. Dành cho người muốn tự đóng gói file `.exe` trên Windows

1. Trên máy Windows có cài Python 3.9+, bấm đúp file **`build_windows.bat`**.
2. Kịch bản sẽ tự động:
   - Đóng gói `dist\ClassGuard_GiangVien.exe`
   - Đóng gói `dist\ClassGuard_SinhVien.exe`
   - Tạo tệp mã băm phát hành chính thức `dist\student_release_digest.txt` (đặt cùng thư mục với file Giảng viên để tự động phát hiện nếu sinh viên chỉnh sửa/bẻ khóa tệp `.exe`).
3. **Cách tự động trên GitHub (không cần máy Windows):** Dự án đã cấu hình sẵn **GitHub Actions** tại `.github/workflows/build-windows.yml`. Mỗi khi bạn đẩy code lên GitHub (hoặc tạo Release tag `v1.0.0`), GitHub sẽ tự chạy kiểm thử và tự biên dịch gói `ClassGuard_Windows_Bundle.zip` sẵn sàng để thầy cô tải về miễn phí!
