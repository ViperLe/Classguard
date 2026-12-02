"""
ClassGuard — Giao diện Bảng điều khiển Giảng viên (Dashboard Tiếng Việt).
- Tự chứa hoàn toàn (Zero CDN / hoạt động 100% offline trên Wi-Fi/LAN trường học).
- Thiết kế tối giản, chữ to dễ đọc, người không biết CNTT vẫn dùng được ngay sau 10 giây.
- Nổi bật cơ chế Cảnh báo Mức 2: Thẻ sinh viên vi phạm tự động lên đầu và NHẤP NHÁY ĐỎ
  kèm lý do chi tiết (VD: "Nguyễn Văn A — Mở mạng xã hội (Tiktok) • 45 giây").
- Có nút chiếu mã QR động toàn màn hình cho máy chiếu giảng đường.
"""

from __future__ import annotations


def render_lecturer_dashboard_html() -> str:
    return """<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>ClassGuard — Bảng Điều Khiển Giảng Viên</title>
<style>
  :root {
    --bg: #f1f5f9;
    --card: #ffffff;
    --text: #0f172a;
    --muted: #64748b;
    --border: #e2e8f0;
    --primary: #2563eb;
    --primary-hover: #1d4ed8;
    --green: #16a34a;
    --green-bg: #dcfce7;
    --red: #dc2626;
    --red-bg: #fee2e2;
    --amber: #d97706;
    --amber-bg: #fef3c7;
    --purple: #7c3aed;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    font-family: "Segoe UI", -apple-system, BlinkMacSystemFont, Roboto, Arial, sans-serif;
    background: var(--bg);
    color: var(--text);
    line-height: 1.5;
  }
  .topbar {
    background: linear-gradient(135deg, #1e3a8a, #2563eb);
    color: #fff;
    padding: 14px 24px;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    box-shadow: 0 2px 10px rgba(15,23,42,0.12);
  }
  .brand { display: flex; align-items: center; gap: 12px; }
  .brand-logo {
    width: 42px; height: 42px; border-radius: 12px;
    background: rgba(255,255,255,0.18);
    display: flex; align-items: center; justify-content: center;
    font-size: 22px; font-weight: 800;
  }
  .brand h1 { font-size: 20px; font-weight: 800; letter-spacing: 0.2px; }
  .brand p { font-size: 12px; opacity: 0.88; }
  .status-pill {
    padding: 6px 14px; border-radius: 999px; font-weight: 700; font-size: 13px;
    background: rgba(255,255,255,0.18); display: inline-flex; align-items: center; gap: 8px;
  }
  .dot { width: 10px; height: 10px; border-radius: 50%; display: inline-block; }
  .dot-active { background: #4ade80; box-shadow: 0 0 8px #4ade80; }
  .dot-break { background: #fbbf24; }
  .dot-idle { background: #cbd5e1; }

  .container { max-width: 1380px; margin: 20px auto; padding: 0 18px 40px; }

  /* Card chung */
  .card {
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: 14px;
    padding: 18px;
    box-shadow: 0 1px 3px rgba(15,23,42,0.04);
    margin-bottom: 18px;
  }
  .card-title {
    font-size: 16px; font-weight: 700; margin-bottom: 12px;
    display: flex; align-items: center; justify-content: space-between; gap: 8px;
  }

  /* Nút bấm to rõ, dễ dùng cho giảng viên không chuyên CNTT */
  .btn {
    border: none; border-radius: 10px; padding: 10px 16px;
    font-size: 14px; font-weight: 700; cursor: pointer;
    display: inline-flex; align-items: center; gap: 7px;
    transition: transform 0.08s ease, opacity 0.15s ease, background 0.15s;
  }
  .btn:hover { opacity: 0.92; }
  .btn:active { transform: scale(0.98); }
  .btn-primary { background: var(--primary); color: #fff; }
  .btn-green { background: var(--green); color: #fff; }
  .btn-red { background: var(--red); color: #fff; }
  .btn-amber { background: var(--amber); color: #fff; }
  .btn-purple { background: var(--purple); color: #fff; }
  .btn-outline { background: #fff; color: var(--text); border: 1.5px solid #cbd5e1; }
  .btn-sm { padding: 6px 11px; font-size: 12.5px; border-radius: 8px; }
  .btn-lg { padding: 13px 22px; font-size: 15.5px; }

  /* Khung bắt đầu tiết học */
  .start-grid {
    display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
    gap: 12px; margin-bottom: 14px;
  }
  label.field { display: flex; flex-direction: column; gap: 5px; font-size: 13px; font-weight: 600; color: #334155; }
  input[type="text"], select, textarea {
    padding: 10px 12px; border: 1.5px solid #cbd5e1; border-radius: 9px;
    font-size: 14px; font-family: inherit; background: #fff;
  }
  input:focus, select:focus, textarea:focus { outline: none; border-color: var(--primary); }

  /* Thanh thống kê tổng quan */
  .stats-row {
    display: grid; grid-template-columns: repeat(auto-fit, minmax(175px, 1fr));
    gap: 12px; margin-bottom: 18px;
  }
  .stat-box {
    background: #fff; border: 1px solid var(--border); border-radius: 13px;
    padding: 14px 16px; display: flex; flex-direction: column; gap: 4px;
  }
  .stat-label { font-size: 12.5px; color: var(--muted); font-weight: 600; }
  .stat-value { font-size: 28px; font-weight: 800; }
  .stat-green .stat-value { color: var(--green); }
  .stat-red { border-color: #fca5a5; background: #fff5f5; }
  .stat-red .stat-value { color: var(--red); }
  .stat-amber .stat-value { color: var(--amber); }

  /* Toolbar điều khiển nhanh trong giờ */
  .toolbar { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; }

  /* Bố cục 2 cột chính */
  .main-grid { display: grid; grid-template-columns: 1fr 340px; gap: 18px; align-items: start; }
  @media (max-width: 980px) { .main-grid { grid-template-columns: 1fr; } }

  /* Danh sách thẻ sinh viên */
  .student-grid {
    display: grid; grid-template-columns: repeat(auto-fill, minmax(295px, 1fr));
    gap: 12px;
  }
  .student-card {
    border: 2px solid var(--border); border-radius: 13px; padding: 14px;
    background: #fff; display: flex; flex-direction: column; gap: 8px;
    transition: all 0.2s ease;
  }
  .student-card.focused { border-color: #86efac; background: #f0fdf4; }
  .student-card.disconnected { border-color: #fcd34d; background: #fffbeb; }

  /* MỨC 2: NHẤP NHÁY ĐỎ KHI SINH VIÊN VI PHẠM / MẤT TẬP TRUNG */
  @keyframes flashRed {
    0%, 100% { border-color: #dc2626; background: #fee2e2; box-shadow: 0 0 0 0 rgba(220,38,38,0.45); }
    50% { border-color: #991b1b; background: #fecaca; box-shadow: 0 0 0 8px rgba(220,38,38,0); }
  }
  .student-card.violating, .student-card.tamper {
    animation: flashRed 1.15s infinite;
  }

  .st-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 8px; }
  .st-name { font-size: 15.5px; font-weight: 800; color: #0f172a; }
  .st-id { font-size: 12.5px; color: #475569; font-weight: 600; }
  .badge {
    display: inline-block; padding: 3px 9px; border-radius: 999px;
    font-size: 11.5px; font-weight: 700; white-space: nowrap;
  }
  .badge-green { background: #bbf7d0; color: #166534; }
  .badge-red { background: #dc2626; color: #fff; }
  .badge-amber { background: #fde68a; color: #92400e; }
  .badge-gray { background: #e2e8f0; color: #475569; }

  .violation-banner {
    background: #991b1b; color: #fff; padding: 8px 10px; border-radius: 8px;
    font-size: 13px; font-weight: 700;
  }
  .warn-note {
    background: #fef3c7; color: #92400e; border: 1px solid #fcd34d;
    padding: 5px 8px; border-radius: 7px; font-size: 12px; font-weight: 600;
  }
  .st-metrics {
    display: grid; grid-template-columns: repeat(3, 1fr); gap: 6px;
    background: rgba(255,255,255,0.75); border-radius: 8px; padding: 7px;
    border: 1px solid rgba(148,163,184,0.3); text-align: center;
  }
  .st-metrics small { display: block; font-size: 11px; color: var(--muted); }
  .st-metrics strong { font-size: 14px; }
  .st-actions { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 2px; }

  /* Hộp QR nhỏ ở cột phải */
  .qr-box { text-align: center; }
  .qr-svg-wrap svg { max-width: 190px; height: auto; border: 1px solid #e2e8f0; border-radius: 10px; }
  .pin-code {
    font-size: 32px; font-weight: 900; letter-spacing: 6px; color: #1e3a8a;
    background: #eff6ff; border-radius: 10px; padding: 6px 12px; margin: 8px 0 4px;
    display: inline-block;
  }
  .countdown-bar {
    height: 7px; background: #e2e8f0; border-radius: 999px; overflow: hidden; margin-top: 6px;
  }
  .countdown-fill { height: 100%; background: var(--primary); transition: width 0.5s linear; }

  /* Quy tắc checkbox */
  .rule-list { display: flex; flex-direction: column; gap: 8px; font-size: 13.5px; }
  .rule-item { display: flex; align-items: center; gap: 8px; cursor: pointer; }
  .rule-item input { width: 17px; height: 17px; cursor: pointer; }

  /* Nhật ký vi phạm */
  .log-list { max-height: 260px; overflow-y: auto; display: flex; flex-direction: column; gap: 7px; }
  .log-item {
    font-size: 12.5px; padding: 8px 10px; border-radius: 8px;
    background: #f8fafc; border-left: 4px solid #dc2626;
  }
  .log-time { color: var(--muted); font-size: 11px; }

  /* Danh sách chưa điểm danh */
  .absent-table { width: 100%; border-collapse: collapse; font-size: 13.5px; }
  .absent-table th, .absent-table td {
    text-align: left; padding: 8px 10px; border-bottom: 1px solid var(--border);
  }
  .absent-table th { color: var(--muted); font-size: 12px; text-transform: uppercase; }

  /* Modal toàn màn hình (Chiếu QR, Nhập danh sách, Poll) */
  .modal-backdrop {
    position: fixed; inset: 0; background: rgba(15,23,42,0.72);
    display: none; align-items: center; justify-content: center; z-index: 999; padding: 18px;
  }
  .modal-backdrop.open { display: flex; }
  .modal-box {
    background: #fff; border-radius: 18px; padding: 26px; width: 100%; max-width: 560px;
    box-shadow: 0 25px 50px rgba(0,0,0,0.3); max-height: 92vh; overflow-y: auto;
  }
  .modal-qr { max-width: 660px; text-align: center; }
  .modal-qr .qr-big svg { width: 320px; height: 320px; }
  .modal-qr .pin-big {
    font-size: 62px; font-weight: 900; letter-spacing: 12px; color: #1d4ed8;
    margin: 10px 0;
  }

  .tabs { display: flex; gap: 8px; margin-bottom: 14px; border-bottom: 1px solid var(--border); padding-bottom: 8px; }
  .tab-btn {
    background: transparent; border: none; padding: 8px 14px; border-radius: 8px;
    font-weight: 700; font-size: 14px; cursor: pointer; color: var(--muted);
  }
  .tab-btn.active { background: #eff6ff; color: var(--primary); }
  .hidden { display: none !important; }
</style>
</head>
<body>

<div class="topbar">
  <div class="brand">
    <div class="brand-logo">🎓</div>
    <div>
      <h1>ClassGuard — Trợ Lý Giảng Đường</h1>
      <p id="hubMeta">Đang tải thông tin phòng học...</p>
    </div>
  </div>
  <div style="display:flex;align-items:center;gap:12px;flex-wrap:wrap;">
    <span class="status-pill" id="sessionStatusPill">
      <span class="dot dot-idle" id="statusDot"></span>
      <span id="statusText">Chưa bắt đầu tiết học</span>
    </span>
    <span class="status-pill" id="timerPill">⏱ 00:00</span>
  </div>
</div>

<div class="container">

  <!-- KHU VỰC BẮT ĐẦU TIẾT HỌC (hiện khi chưa bắt đầu hoặc đã kết thúc) -->
  <div class="card" id="startSessionCard">
    <div class="card-title">🚀 Bắt đầu tiết học mới (Chỉ cần 1 bước)</div>
    <div class="start-grid">
      <label class="field">Tên môn học
        <input type="text" id="inCourse" value="Kinh tế vi mô — Nhóm 01" placeholder="VD: Nhập môn Lập trình">
      </label>
      <label class="field">Phòng học
        <input type="text" id="inRoom" value="Phòng A203" placeholder="VD: B1-304">
      </label>
      <label class="field">Tên Giảng viên
        <input type="text" id="inLecturer" value="TS. Nguyễn Minh Tuấn" placeholder="Nhập tên thầy/cô">
      </label>
      <label class="field">Chế độ giám sát
        <select id="inProfile">
          <option value="lecture">Nghe giảng (Tiêu chuẩn — Cấm MXH, Game, Phim, Chat)</option>
          <option value="lab">Thực hành / Lab (Cho phép YouTube hướng dẫn & Zalo)</option>
          <option value="exam">Kiểm tra / Thi (Nghiêm ngặt — Cấm cả công cụ AI)</option>
        </select>
      </label>
    </div>
    <div class="toolbar">
      <button class="btn btn-green btn-lg" onclick="startSession()">▶ Bắt Đầu Tiết Học & Mở Điểm Danh</button>
      <button class="btn btn-outline" onclick="openRosterModal()">📋 Nhập Danh Sách Lớp (Sĩ số)</button>
      <button class="btn btn-outline" id="btnExportEnded" onclick="exportCSV()">📥 Xuất Điểm Chuyên Cần 10% (Excel)</button>
    </div>
  </div>

  <!-- THANH ĐIỀU KHIỂN TRONG TIẾT HỌC -->
  <div class="card hidden" id="activeControlCard">
    <div class="toolbar" style="justify-content:space-between;">
      <div class="toolbar">
        <button class="btn btn-primary" onclick="openQrModal()">📷 Chiếu Mã QR Điểm Danh</button>
        <button class="btn btn-amber" id="btnBreak" onclick="toggleBreak()">☕ Giờ Giải Lao</button>
        <button class="btn btn-purple" id="btnEyes" onclick="toggleEyesOnMe()">👀 Chú Ý Lên Bảng (60s)</button>
        <button class="btn btn-outline" onclick="openPollModal()">📊 Gửi Câu Hỏi Nhanh (30s)</button>
        <button class="btn btn-outline" onclick="openRosterModal()">📋 Danh Sách Lớp</button>
        <button class="btn btn-green" onclick="exportCSV()">📥 Xuất Excel (10%)</button>
      </div>
      <button class="btn btn-red" onclick="endSession()">⏹ Kết Thúc Tiết Học</button>
    </div>
  </div>

  <!-- THỐNG KÊ NHANH -->
  <div class="stats-row">
    <div class="stat-box">
      <span class="stat-label">Tổng sĩ số lớp</span>
      <span class="stat-value" id="cTotal">0</span>
    </div>
    <div class="stat-box stat-green">
      <span class="stat-label">Đã cài & Đang tập trung</span>
      <span class="stat-value" id="cFocused">0</span>
    </div>
    <div class="stat-box stat-red">
      <span class="stat-label">🚨 Đang vi phạm (Báo đỏ)</span>
      <span class="stat-value" id="cViolating">0</span>
    </div>
    <div class="stat-box stat-amber">
      <span class="stat-label">⚠ Mất kết nối / Lẻn về sớm</span>
      <span class="stat-value" id="cDisconnected">0</span>
    </div>
    <div class="stat-box">
      <span class="stat-label">Chưa cài / Vắng mặt</span>
      <span class="stat-value" id="cAbsent">0</span>
    </div>
  </div>

  <div class="main-grid">
    <!-- CỘT TRÁI: DANH SÁCH SINH VIÊN & BIỂU ĐỒ -->
    <div>
      <!-- HỘP CÂU HỎI NHANH NẾU ĐANG MỞ -->
      <div class="card hidden" id="activePollCard" style="border-color:#c4b5fd;background:#faf5ff;">
        <div class="card-title">
          <span id="pollTitle">📊 Câu hỏi nhanh đang mở</span>
          <button class="btn btn-sm btn-outline" onclick="closePoll()">Đóng câu hỏi</button>
        </div>
        <div id="pollBody"></div>
      </div>

      <div class="card">
        <div class="tabs">
          <button class="tab-btn active" id="tabBtnLive" onclick="switchTab('live')">👩‍🎓 Sinh viên trong lớp (<span id="tabCntLive">0</span>)</button>
          <button class="tab-btn" id="tabBtnAbsent" onclick="switchTab('absent')">⏳ Chưa cài / Vắng mặt (<span id="tabCntAbsent">0</span>)</button>
          <button class="tab-btn" id="tabBtnChart" onclick="switchTab('chart')">📈 Biểu đồ tập trung</button>
        </div>

        <div id="tabLive">
          <div class="student-grid" id="studentGrid">
            <p style="color:var(--muted);padding:16px;">Chưa có sinh viên nào điểm danh. Hãy chiếu mã QR lên màn hình để sinh viên vào lớp.</p>
          </div>
        </div>

        <div id="tabAbsent" class="hidden">
          <table class="absent-table">
            <thead>
              <tr><th>MSSV</th><th>Họ và tên</th><th>Thiết bị đã liên kết</th><th>Thao tác</th></tr>
            </thead>
            <tbody id="absentTbody"></tbody>
          </table>
        </div>

        <div id="tabChart" class="hidden">
          <p style="font-size:13px;color:var(--muted);margin-bottom:10px;">
            Tỷ lệ sinh viên đang tập trung theo thời gian thực trong tiết học (cập nhật mỗi 15 giây):
          </p>
          <div id="focusChartWrap" style="width:100%;overflow-x:auto;"></div>
        </div>
      </div>
    </div>

    <!-- CỘT PHẢI: MÃ QR ĐỘNG, CÀI ĐẶT QUY TẮC & NHẬT KÝ -->
    <div>
      <div class="card qr-box" id="sideQrCard">
        <div class="card-title" style="justify-content:center;">🔑 Mã Điểm Danh Động (Đổi mỗi 8s)</div>
        <div class="qr-svg-wrap" id="sideQrSvg"></div>
        <div class="pin-code" id="sidePin">------</div>
        <div style="font-size:12.5px;color:var(--muted);">
          Hết hạn sau <strong id="sideRemain">8</strong> giây • Chống gửi ảnh qua Zalo
        </div>
        <div class="countdown-bar"><div class="countdown-fill" id="sideBar" style="width:100%;"></div></div>
        <div style="margin-top:12px;display:flex;flex-direction:column;gap:8px;">
          <button class="btn btn-primary" style="justify-content:center;" onclick="openQrModal()">🖥 Phóng To Lên Máy Chiếu</button>
          <label class="rule-item" style="justify-content:center;font-size:12.5px;color:#334155;">
            <input type="checkbox" id="chkUltrasonic" onchange="toggleUltrasonic(this.checked)">
            🔊 Phát sóng siêu âm xác thực phòng học (18.5 kHz)
          </label>
        </div>
      </div>

      <div class="card">
        <div class="card-title">🛡 Quy tắc giám sát tiết học</div>
        <div class="rule-list">
          <label class="rule-item"><input type="checkbox" id="rSocial" onchange="saveRules()"> Cấm Mạng xã hội (FB, TikTok, IG, X...)</label>
          <label class="rule-item"><input type="checkbox" id="rGames" onchange="saveRules()"> Cấm Trò chơi (Steam, LoL, Roblox...)</label>
          <label class="rule-item"><input type="checkbox" id="rEnt" onchange="saveRules()"> Cấm Phim / Giải trí / Livestream</label>
          <label class="rule-item"><input type="checkbox" id="rShop" onchange="saveRules()"> Cấm Sàn TMĐT (Shopee, Lazada...)</label>
          <label class="rule-item"><input type="checkbox" id="rYoutube" onchange="saveRules()"> Cấm YouTube trong giờ học</label>
          <label class="rule-item"><input type="checkbox" id="rMsg" onchange="saveRules()"> Cấm Nhắn tin (Zalo, Messenger, Discord)</label>
          <label class="rule-item"><input type="checkbox" id="rAI" onchange="saveRules()"> Cấm Công cụ AI (ChatGPT, Claude, Gemini)</label>
          <label class="rule-item"><input type="checkbox" id="rTyping" onchange="saveRules()"> Cảnh báo gõ phím liên tục ≥ 5 phút (ngoài app học)</label>
          <label class="rule-item"><input type="checkbox" id="rAfk" onchange="saveRules()"> Cảnh báo treo máy (AFK ≥ 15 phút)</label>
          <hr style="border:none;border-top:1px solid #e2e8f0;margin:4px 0;">
          <label class="rule-item" style="color:#b91c1c;font-weight:700;">
            <input type="checkbox" id="rAutoLoud" onchange="saveRules()">
            🔊 Tự động hú còi Mức 3 nếu tái phạm ≥ 3 lần
          </label>
        </div>
      </div>

      <div class="card">
        <div class="card-title">📋 Nhật ký vi phạm mới nhất</div>
        <div class="log-list" id="violationFeed">
          <div style="color:var(--muted);font-size:13px;">Chưa có vi phạm nào trong tiết học này.</div>
        </div>
      </div>
    </div>
  </div>
</div>

<!-- MODAL CHIẾU QR TOÀN MÀN HÌNH -->
<div class="modal-backdrop" id="qrModal" onclick="if(event.target===this) closeQrModal()">
  <div class="modal-box modal-qr">
    <h2 style="font-size:24px;color:#0f172a;margin-bottom:4px;">📷 ĐIỂM DANH LỚP HỌC — CLASSGUARD</h2>
    <p id="modalCourseInfo" style="color:#475569;font-size:15px;margin-bottom:14px;"></p>
    <div class="qr-big" id="modalQrSvg"></div>
    <div style="font-size:15px;color:#475569;margin-top:8px;">Mở ứng dụng <strong>ClassGuard Sinh Viên</strong> trên Wi-Fi trường và nhập mã:</div>
    <div class="pin-big" id="modalPin">------</div>
    <div style="font-size:15px;color:#dc2626;font-weight:700;">
      Mã tự đổi sau <span id="modalRemain">8</span> giây • Ở lớp đủ 100% tiết để đạt trọn 10% điểm chuyên cần
    </div>
    <div class="countdown-bar" style="height:10px;margin:12px auto;max-width:420px;">
      <div class="countdown-fill" id="modalBar" style="width:100%;"></div>
    </div>
    <button class="btn btn-outline" style="margin-top:12px;" onclick="closeQrModal()">Đóng màn hình chiếu</button>
  </div>
</div>

<!-- MODAL NHẬP DANH SÁCH LỚP -->
<div class="modal-backdrop" id="rosterModal" onclick="if(event.target===this) closeRosterModal()">
  <div class="modal-box">
    <h3 style="margin-bottom:8px;">📋 Nhập danh sách sinh viên của lớp</h3>
    <p style="font-size:13px;color:var(--muted);margin-bottom:10px;">
      Dán danh sách từ Excel hoặc gõ mỗi sinh viên 1 dòng theo dạng <code>MSSV, Họ và tên</code>.
      Giúp giảng viên biết ngay ai đã cài app, ai chưa cài / vắng mặt.
    </p>
    <textarea id="rosterInput" rows="8" style="width:100%;margin-bottom:12px;" placeholder="21110001, Nguyễn Văn An&#10;21110002, Trần Thị Bình&#10;21110003, Lê Hoàng Cường"></textarea>
    <div class="toolbar" style="justify-content:space-between;">
      <button class="btn btn-outline btn-sm" onclick="fillSampleRoster()">✨ Điền 5 sinh viên mẫu</button>
      <div style="display:flex;gap:8px;">
        <button class="btn btn-outline" onclick="closeRosterModal()">Hủy</button>
        <button class="btn btn-primary" onclick="submitRoster()">💾 Lưu danh sách</button>
      </div>
    </div>
  </div>
</div>

<!-- MODAL GỬI CÂU HỎI NHANH 30 GIÂY -->
<div class="modal-backdrop" id="pollModal" onclick="if(event.target===this) closePollModal()">
  <div class="modal-box">
    <h3 style="margin-bottom:8px;">📊 Gửi Câu Hỏi Tương Tác Nhanh (30 giây)</h3>
    <p style="font-size:13px;color:var(--muted);margin-bottom:12px;">
      Câu hỏi sẽ bật ngay trên màn hình tất cả sinh viên để kiểm tra mức độ theo dõi bài giảng.
    </p>
    <label class="field" style="margin-bottom:10px;">Nội dung câu hỏi
      <input type="text" id="pollQ" value="Bạn đã hiểu rõ nội dung thầy/cô vừa trình bày chưa?">
    </label>
    <label class="field" style="margin-bottom:12px;">Các lựa chọn (mỗi dòng 1 đáp án)
      <textarea id="pollOpts" rows="3">A. Đã hiểu rõ&#10;B. Hiểu một phần, cần thêm ví dụ&#10;C. Chưa hiểu, nhờ thầy/cô giảng lại</textarea>
    </label>
    <div class="toolbar" style="justify-content:flex-end;">
      <button class="btn btn-outline" onclick="closePollModal()">Hủy</button>
      <button class="btn btn-purple" onclick="submitPoll()">🚀 Phát câu hỏi ngay (30s)</button>
    </div>
  </div>
</div>

<script>
let currentTab = 'live';
let lastState = null;
let rulesSyncedOnce = false;

function fmtSeconds(sec) {
  const m = Math.floor(sec / 60);
  const s = sec % 60;
  return String(m).padStart(2, '0') + ':' + String(s).padStart(2, '0');
}

function esc(str) {
  return String(str || '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
}

async function api(path, body) {
  const opts = body !== undefined
    ? { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body) }
    : { method: 'GET' };
  const res = await fetch(path, opts);
  return await res.json();
}

function switchTab(t) {
  currentTab = t;
  ['live', 'absent', 'chart'].forEach(k => {
    document.getElementById('tab' + k.charAt(0).toUpperCase() + k.slice(1)).classList.toggle('hidden', k !== t);
    document.getElementById('tabBtn' + k.charAt(0).toUpperCase() + k.slice(1)).classList.toggle('active', k === t);
  });
}

async function startSession() {
  const res = await api('/api/lecturer/start', {
    course_name: document.getElementById('inCourse').value,
    room_name: document.getElementById('inRoom').value,
    lecturer_name: document.getElementById('inLecturer').value,
    profile_id: document.getElementById('inProfile').value
  });
  if (res.ok) {
    rulesSyncedOnce = false;
    await refresh();
  }
}

async function endSession() {
  if (!confirm('Kết thúc tiết học? Ứng dụng sinh viên sẽ tự động tắt giám sát hoàn toàn và chốt điểm chuyên cần 10%.')) return;
  await api('/api/lecturer/end', {});
  await refresh();
}

async function toggleBreak() {
  await api('/api/lecturer/break', {});
  await refresh();
}

async function toggleEyesOnMe() {
  const rem = lastState && lastState.session ? lastState.session.eyes_on_me_remaining : 0;
  await api('/api/lecturer/eyes_on_me', { seconds: rem > 0 ? 0 : 60 });
  await refresh();
}

async function toggleUltrasonic(enabled) {
  await api('/api/lecturer/ultrasonic', { enabled });
}

async function saveRules() {
  await api('/api/lecturer/profile', {
    block_social: document.getElementById('rSocial').checked,
    block_games: document.getElementById('rGames').checked,
    block_entertainment: document.getElementById('rEnt').checked,
    block_ecommerce: document.getElementById('rShop').checked,
    block_youtube: document.getElementById('rYoutube').checked,
    block_messaging: document.getElementById('rMsg').checked,
    block_ai: document.getElementById('rAI').checked,
    check_continuous_typing: document.getElementById('rTyping').checked,
    check_afk: document.getElementById('rAfk').checked,
    auto_loud_alert_after: document.getElementById('rAutoLoud').checked ? 3 : 0
  });
}

async function studentAction(studentId, action) {
  const res = await api('/api/lecturer/action', { student_id: studentId, action });
  if (res.message) {
    const toast = document.createElement('div');
    toast.textContent = res.message;
    toast.style.cssText = 'position:fixed;bottom:20px;right:20px;background:#0f172a;color:#fff;padding:10px 16px;border-radius:10px;font-size:13.5px;font-weight:600;z-index:2000;';
    document.body.appendChild(toast);
    setTimeout(() => toast.remove(), 2600);
  }
  await refresh();
}

function exportCSV() { window.location.href = '/api/lecturer/export_csv'; }
function openQrModal() { document.getElementById('qrModal').classList.add('open'); }
function closeQrModal() { document.getElementById('qrModal').classList.remove('open'); }
function openRosterModal() { document.getElementById('rosterModal').classList.add('open'); }
function closeRosterModal() { document.getElementById('rosterModal').classList.remove('open'); }
function openPollModal() { document.getElementById('pollModal').classList.add('open'); }
function closePollModal() { document.getElementById('pollModal').classList.remove('open'); }

function fillSampleRoster() {
  document.getElementById('rosterInput').value =
    "21110001, Nguyễn Văn An\\n21110002, Trần Thị Bình\\n21110003, Lê Hoàng Cường\\n21110004, Phạm Minh Đức\\n21110005, Vũ Ngọc Hà";
}

async function submitRoster() {
  const text = document.getElementById('rosterInput').value;
  await api('/api/lecturer/roster/import', { text });
  closeRosterModal();
  await refresh();
}

async function submitPoll() {
  const q = document.getElementById('pollQ').value;
  const opts = document.getElementById('pollOpts').value.split('\\n').map(s => s.trim()).filter(Boolean);
  await api('/api/lecturer/poll', { question: q, options: opts, duration_seconds: 30 });
  closePollModal();
  await refresh();
}

async function closePoll() {
  await api('/api/lecturer/poll', { close: true });
  await refresh();
}

function renderFocusChart(history) {
  const wrap = document.getElementById('focusChartWrap');
  if (!history || history.length < 2) {
    wrap.innerHTML = '<p style="color:#64748b;font-size:13.5px;padding:12px;">Biểu đồ sẽ hiển thị sau ít nhất 30 giây học tập...</p>';
    return;
  }
  const W = 680, H = 200, pad = 34;
  const stepX = (W - pad * 2) / Math.max(1, history.length - 1);
  const pts = history.map((pt, i) => {
    const x = pad + i * stepX;
    const y = (H - pad) - (pt.focus_pct / 100) * (H - pad * 2);
    return `${x.toFixed(1)},${y.toFixed(1)}`;
  }).join(' ');
  const last = history[history.length - 1];
  wrap.innerHTML = `
    <svg viewBox="0 0 ${W} ${H}" style="width:100%;max-width:720px;height:auto;background:#f8fafc;border-radius:10px;border:1px solid #e2e8f0;">
      <line x1="${pad}" y1="${pad}" x2="${W-pad}" y2="${pad}" stroke="#e2e8f0" stroke-dasharray="4"/>
      <line x1="${pad}" y1="${H/2}" x2="${W-pad}" y2="${H/2}" stroke="#e2e8f0" stroke-dasharray="4"/>
      <line x1="${pad}" y1="${H-pad}" x2="${W-pad}" y2="${H-pad}" stroke="#cbd5e1"/>
      <text x="6" y="${pad+4}" font-size="11" fill="#64748b">100%</text>
      <text x="10" y="${H/2+4}" font-size="11" fill="#64748b">50%</text>
      <text x="16" y="${H-pad+4}" font-size="11" fill="#64748b">0%</text>
      <polyline fill="none" stroke="#2563eb" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" points="${pts}"/>
      <text x="${W-pad-145}" y="22" font-size="12.5" font-weight="700" fill="#1e3a8a">Hiện tại: ${last.focus_pct}% tập trung</text>
    </svg>`;
}

async function refresh() {
  try {
    const d = await api('/api/lecturer/state');
    lastState = d;
    const s = d.session;
    const active = s.status === 'active' || s.status === 'break';

    document.getElementById('hubMeta').textContent =
      `Máy chủ lớp học: ${d.hub_ip}:${d.hub_port}` +
      (d.wifi_ssid ? ` • Wi-Fi: ${d.wifi_ssid}` : '') +
      (active ? ` • ${s.course_name} (${s.room_name})` : '');

    document.getElementById('startSessionCard').classList.toggle('hidden', active);
    document.getElementById('activeControlCard').classList.toggle('hidden', !active);
    document.getElementById('btnExportEnded').classList.toggle('hidden', s.status !== 'ended');

    const dot = document.getElementById('statusDot');
    const stText = document.getElementById('statusText');
    if (s.status === 'active') {
      dot.className = 'dot dot-active';
      stText.textContent = 'Đang trong tiết học (Đang giám sát)';
    } else if (s.status === 'break') {
      dot.className = 'dot dot-break';
      stText.textContent = '☕ Đang giờ giải lao (Tạm dừng giám sát)';
    } else if (s.status === 'ended') {
      dot.className = 'dot dot-idle';
      stText.textContent = 'Đã kết thúc tiết học (Đã tắt giám sát)';
    } else {
      dot.className = 'dot dot-idle';
      stText.textContent = 'Sẵn sàng mở lớp';
    }
    document.getElementById('timerPill').textContent = '⏱ ' + fmtSeconds(s.teaching_seconds);
    document.getElementById('btnBreak').textContent = s.status === 'break' ? '▶ Tiếp Tục Tiết Học' : '☕ Giờ Giải Lao';
    document.getElementById('btnEyes').textContent = s.eyes_on_me_remaining > 0
      ? `👀 Đang khóa chú ý (${s.eyes_on_me_remaining}s) — Bấm tắt`
      : '👀 Chú Ý Lên Bảng (60s)';

    // Counts
    document.getElementById('cTotal').textContent = d.counts.roster_total;
    document.getElementById('cFocused').textContent = d.counts.focused;
    document.getElementById('cViolating').textContent = d.counts.violating;
    document.getElementById('cDisconnected').textContent = d.counts.disconnected;
    document.getElementById('cAbsent').textContent = d.counts.absent;
    document.getElementById('tabCntLive').textContent = d.counts.checked_in;
    document.getElementById('tabCntAbsent').textContent = d.counts.absent;

    // QR Động
    const pinFmt = d.checkin.pin.slice(0,3) + ' ' + d.checkin.pin.slice(3);
    const pctBar = Math.round((d.checkin.remaining / d.checkin.rotation_seconds) * 100);
    document.getElementById('sideQrSvg').innerHTML = d.checkin.qr_svg;
    document.getElementById('sidePin').textContent = pinFmt;
    document.getElementById('sideRemain').textContent = d.checkin.remaining;
    document.getElementById('sideBar').style.width = pctBar + '%';
    document.getElementById('modalQrSvg').innerHTML = d.checkin.qr_svg;
    document.getElementById('modalPin').textContent = pinFmt;
    document.getElementById('modalRemain').textContent = d.checkin.remaining;
    document.getElementById('modalBar').style.width = pctBar + '%';
    document.getElementById('modalCourseInfo').textContent = `${s.course_name} • ${s.room_name} • GV: ${s.lecturer_name}`;
    document.getElementById('chkUltrasonic').checked = !!s.ultrasonic_enabled;

    // Đồng bộ checkbox quy tắc
    if (!rulesSyncedOnce) {
      const p = d.profile_cfg;
      document.getElementById('rSocial').checked = !!p.block_social;
      document.getElementById('rGames').checked = !!p.block_games;
      document.getElementById('rEnt').checked = !!p.block_entertainment;
      document.getElementById('rShop').checked = !!p.block_ecommerce;
      document.getElementById('rYoutube').checked = !!p.block_youtube;
      document.getElementById('rMsg').checked = !!p.block_messaging;
      document.getElementById('rAI').checked = !!p.block_ai;
      document.getElementById('rTyping').checked = !!p.check_continuous_typing;
      document.getElementById('rAfk').checked = !!p.check_afk;
      document.getElementById('rAutoLoud').checked = (p.auto_loud_alert_after || 0) > 0;
      rulesSyncedOnce = true;
    }

    // Active Poll
    const pollCard = document.getElementById('activePollCard');
    if (d.poll) {
      pollCard.classList.remove('hidden');
      document.getElementById('pollTitle').textContent =
        `📊 ${d.poll.question} (${d.poll.active ? 'Còn ' + d.poll.remaining + 's' : 'Đã hết giờ'} • ${d.poll.total_responses} trả lời)`;
      document.getElementById('pollBody').innerHTML = d.poll.options.map((opt, idx) => {
        const cnt = d.poll.tallies[idx] || 0;
        const pct = d.poll.total_responses > 0 ? Math.round((cnt / d.poll.total_responses) * 100) : 0;
        return `<div style="margin-bottom:6px;font-size:13.5px;">
          <div style="display:flex;justify-content:space-between;"><span>${esc(opt)}</span><strong>${cnt} (${pct}%)</strong></div>
          <div style="height:8px;background:#e9d5ff;border-radius:99px;overflow:hidden;"><div style="height:100%;width:${pct}%;background:#7c3aed;"></div></div>
        </div>`;
      }).join('');
    } else {
      pollCard.classList.add('hidden');
    }

    // Thẻ sinh viên
    const grid = document.getElementById('studentGrid');
    if (!d.students.length) {
      grid.innerHTML = '<p style="color:#64748b;padding:14px;">Chưa có sinh viên nào điểm danh vào tiết học.</p>';
    } else {
      grid.innerHTML = d.students.map(st => {
        const badgeCls = st.state_code === 'focused' ? 'badge-green'
          : (st.state_code === 'disconnected' ? 'badge-amber' : 'badge-red');
        let extra = '';
        if (st.tamper_flagged) {
          extra += `<div class="violation-banner">🛑 ${esc(st.tamper_reason)}</div>`;
        } else if (st.current_violation) {
          const durTxt = st.current_violation_duration > 0 ? ` • ${st.current_violation_duration} giây` : '';
          extra += `<div class="violation-banner">🚨 ${esc(st.current_violation)}${durTxt}</div>`;
        } else if (st.left_early) {
          extra += `<div class="warn-note">⚠ Đã mất kết nối / Nghi ngờ lẻn ra ngoài trước khi hết tiết!</div>`;
        }
        if (st.bssid_mismatch) {
          extra += `<div class="warn-note">📡 Cảnh báo: Đang bắt Wi-Fi khác phòng với máy Giảng viên</div>`;
        }
        if (st.vm_warning) {
          extra += `<div class="warn-note">💻 ${esc(st.vm_warning)}</div>`;
        }
        const presPct = Math.round((st.presence_ratio || 0) * 100);
        return `
          <div class="student-card ${st.state_code}">
            <div class="st-head">
              <div>
                <div class="st-name">${esc(st.full_name)}</div>
                <div class="st-id">MSSV: ${esc(st.student_id)} • ${esc(st.device_name)}</div>
              </div>
              <span class="badge ${badgeCls}">${esc(st.status_label)}</span>
            </div>
            ${extra}
            <div class="st-metrics">
              <div><small>Hiện diện</small><strong>${presPct}%</strong></div>
              <div><small>Tập trung</small><strong>${st.focus_score}/100</strong></div>
              <div><small>Điểm CC (10%)</small><strong style="color:#1d4ed8;">${st.grade_scale_10}/10</strong></div>
            </div>
            <div class="st-actions">
              <button class="btn btn-outline btn-sm" onclick="studentAction('${esc(st.student_id)}','nudge')">🔔 Nhắc riêng</button>
              <button class="btn btn-red btn-sm" onclick="studentAction('${esc(st.student_id)}','loud_alert')">🔊 Hú loa cảnh báo</button>
              ${st.left_early ? `<button class="btn btn-amber btn-sm" onclick="studentAction('${esc(st.student_id)}','excuse_exit')">✓ Có phép</button>` : ''}
            </div>
          </div>`;
      }).join('');
    }

    // Danh sách vắng / chưa cài
    const tbody = document.getElementById('absentTbody');
    if (!d.not_joined.length) {
      tbody.innerHTML = '<tr><td colspan="4" style="color:#64748b;">Tất cả sinh viên trong danh sách lớp đã điểm danh (hoặc chưa nạp danh sách lớp).</td></tr>';
    } else {
      tbody.innerHTML = d.not_joined.map(r => `
        <tr>
          <td><strong>${esc(r.student_id)}</strong></td>
          <td>${esc(r.full_name)}</td>
          <td>${esc(r.bound_device_name || 'Chưa liên kết')}</td>
          <td>
            ${r.bound_device_name ? `<button class="btn btn-outline btn-sm" onclick="studentAction('${esc(r.student_id)}','unlock_device')">🔓 Mở khóa đổi máy</button>` : '<span class="badge badge-gray">Chưa cài / Vắng</span>'}
          </td>
        </tr>`).join('');
    }

    // Nhật ký vi phạm
    const feed = document.getElementById('violationFeed');
    if (!d.violations.length) {
      feed.innerHTML = '<div style="color:#64748b;font-size:13px;">Chưa có vi phạm nào trong tiết học này.</div>';
    } else {
      feed.innerHTML = d.violations.map(v => {
        const tm = new Date(v.created_at * 1000).toLocaleTimeString('vi-VN');
        return `<div class="log-item">
          <div><strong>${esc(v.full_name)}</strong> (${esc(v.student_id)})</div>
          <div>${esc(v.reason)}</div>
          <div class="log-time">${tm}</div>
        </div>`;
      }).join('');
    }

    renderFocusChart(d.focus_history);
  } catch (e) {
    console.error(e);
  }
}

refresh();
setInterval(refresh, 1500);
</script>
</body>
</html>
"""
