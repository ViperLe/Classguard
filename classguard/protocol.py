"""
ClassGuard — Định nghĩa giao thức, cấu hình chế độ tiết học, quy tắc phát hiện
mất tập trung, mã điểm danh động (QR + PIN 6 số) và công thức tính điểm chuyên cần (10%).

Lưu ý thiết kế:
- ĐÃ LOẠI BỎ tính năng phát hiện chuyển tab liên tục theo yêu cầu giảng viên.
- Tập trung phát hiện: Mạng xã hội, Game, Giải trí, TMĐT, AI (khi thi),
  gõ phím liên tục >= 5 phút ngoài app ghi chú/lập trình, treo máy (AFK),
  cửa sổ nổi giải trí (PiP), và hành vi rời lớp sớm / tắt ứng dụng.
"""

from __future__ import annotations

import hashlib
import hmac
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

# Cổng mặc định cho Classroom Hub & UDP Auto-Discovery trên Wi-Fi/LAN phòng học
DEFAULT_HTTP_PORT = 8765
DISCOVERY_UDP_PORT = 48765
DISCOVERY_MAGIC = "CLASSGUARD_HUB_V1"

# Thời gian xoay mã QR & PIN điểm danh động (8 giây — chống chụp ảnh gửi qua Zalo)
QR_ROTATION_SECONDS = 8

# Chu kỳ gửi tín hiệu sống (Heartbeat) của sinh viên và ngưỡng mất kết nối
HEARTBEAT_INTERVAL_SECONDS = 5
HEARTBEAT_TIMEOUT_SECONDS = 18

# Ngưỡng gõ phím liên tục (mặc định 5 phút = 300 giây, chỉ áp dụng ngoài app ghi chú/code)
DEFAULT_CONTINUOUS_TYPING_SECONDS = 300
# Ngưỡng không tương tác / treo máy AFK (mặc định 15 phút = 900 giây)
DEFAULT_AFK_SECONDS = 900


# ==============================================================================
# DANH SÁCH ỨNG DỤNG / TỪ KHÓA VI PHẠM VÀ ỨNG DỤNG ĐƯỢC PHÉP (WHITELIST)
# ==============================================================================

SOCIAL_MEDIA_KEYWORDS: Tuple[str, ...] = (
    "facebook",
    "tiktok",
    "instagram",
    "threads",
    "twitter",
    "x.com",
    "reddit",
    "pinterest",
    "snapchat",
    "tumblr",
    "weibo",
    "douyin",
)

MESSAGING_KEYWORDS: Tuple[str, ...] = (
    "messenger",
    "zalo",
    "telegram",
    "discord",
    "whatsapp",
    "viber",
    "skype",
    "line",
)

GAME_KEYWORDS: Tuple[str, ...] = (
    "steam",
    "riot client",
    "league of legends",
    "liên minh huyền thoại",
    "valorant",
    "roblox",
    "genshin",
    "minecraft",
    "counter-strike",
    "cs2",
    "dota 2",
    "pubg",
    "epic games",
    "garena",
    "bluestacks",
    "ldplayer",
    "noxplayer",
    "fifa online",
    "fc online",
    "honkai",
)

ENTERTAINMENT_KEYWORDS: Tuple[str, ...] = (
    "netflix",
    "twitch",
    "fpt play",
    "vieon",
    "iqiyi",
    "spotify",
    "zing mp3",
    "nhaccuatui",
    "bilibili",
    "anime",
    "phimmoi",
    "motchill",
    "xoilac",
    "90phut",
)

YOUTUBE_KEYWORDS: Tuple[str, ...] = (
    "youtube",
    "youtu.be",
)

ECOMMERCE_KEYWORDS: Tuple[str, ...] = (
    "shopee",
    "lazada",
    "tiki.vn",
    "sendo",
    "tiktok shop",
    "shein",
    "temu",
)

AI_ASSISTANT_KEYWORDS: Tuple[str, ...] = (
    "chatgpt",
    "openai",
    "claude.ai",
    "anthropic",
    "gemini.google",
    "grok",
    "perplexity",
    "poe.com",
    "copilot.microsoft",
    "deepseek",
)

# Ứng dụng ghi chú / học tập / lập trình được miễn cảnh báo "gõ phím liên tục 5 phút"
APPROVED_TYPING_APPS: Tuple[str, ...] = (
    "winword",
    "excel",
    "powerpnt",
    "onenote",
    "notion",
    "obsidian",
    "notepad",
    "notepad++",
    "wordpad",
    "code",  # VS Code
    "pycharm",
    "idea64",
    "webstorm",
    "clion",
    "devenv",  # Visual Studio
    "eclipse",
    "sublime_text",
    "cursor",
    "rstudio",
    "matlab",
    "wps",
    "soffice",  # LibreOffice
    "texstudio",
    "overleaf",
    "google docs",
    "google tài liệu",
    "google trang tính",
    "classguard",
    "terminal",
    "powershell",
    "cmd",
    "wt",
)

# Tên tiến trình trình duyệt phổ biến trên Windows & macOS
BROWSER_PROCESSES: Tuple[str, ...] = (
    "chrome",
    "msedge",
    "firefox",
    "brave",
    "opera",
    "coccoc",
    "browser",
    "vivaldi",
    "safari",
    "arc",
)


@dataclass
class ClassProfile:
    """Cấu hình quy tắc giám sát theo từng loại tiết học."""

    profile_id: str
    name: str
    description: str
    block_social: bool = True
    block_games: bool = True
    block_entertainment: bool = True
    block_ecommerce: bool = True
    block_youtube: bool = True
    block_messaging: bool = True
    block_ai: bool = False
    check_continuous_typing: bool = True
    continuous_typing_seconds: int = DEFAULT_CONTINUOUS_TYPING_SECONDS
    check_afk: bool = True
    afk_seconds: int = DEFAULT_AFK_SECONDS
    auto_loud_alert_after: int = 0  # 0 = chỉ báo im lặng Mức 2 (Giảng viên bấm loa thủ công nếu muốn)


CLASS_PROFILES: Dict[str, ClassProfile] = {
    "lecture": ClassProfile(
        profile_id="lecture",
        name="Nghe giảng (Tiêu chuẩn)",
        description="Cấm mạng xã hội, game, phim, mua sắm, chat, YouTube. Cho phép ghi chú & xem slide.",
        block_social=True,
        block_games=True,
        block_entertainment=True,
        block_ecommerce=True,
        block_youtube=True,
        block_messaging=True,
        block_ai=False,
        check_continuous_typing=True,
        continuous_typing_seconds=300,
        check_afk=True,
        afk_seconds=900,
        auto_loud_alert_after=0,
    ),
    "lab": ClassProfile(
        profile_id="lab",
        name="Thực hành / Lab (Linh hoạt)",
        description="Cấm mạng xã hội, game, phim, mua sắm. Cho phép Zalo/Chat nhóm & YouTube hướng dẫn.",
        block_social=True,
        block_games=True,
        block_entertainment=True,
        block_ecommerce=True,
        block_youtube=False,
        block_messaging=False,
        block_ai=False,
        check_continuous_typing=True,
        continuous_typing_seconds=300,
        check_afk=True,
        afk_seconds=1200,
        auto_loud_alert_after=0,
    ),
    "exam": ClassProfile(
        profile_id="exam",
        name="Kiểm tra / Thi (Nghiêm ngặt)",
        description="Cấm toàn bộ mạng xã hội, chat, game, giải trí, YouTube VÀ các công cụ AI (ChatGPT, Claude...).",
        block_social=True,
        block_games=True,
        block_entertainment=True,
        block_ecommerce=True,
        block_youtube=True,
        block_messaging=True,
        block_ai=True,
        check_continuous_typing=False,  # Khi thi sinh viên cần gõ bài làm liên tục
        continuous_typing_seconds=300,
        check_afk=True,
        afk_seconds=600,
        auto_loud_alert_after=2,
    ),
}


def profile_to_dict(profile: ClassProfile) -> Dict[str, object]:
    return {
        "profile_id": profile.profile_id,
        "name": profile.name,
        "description": profile.description,
        "block_social": profile.block_social,
        "block_games": profile.block_games,
        "block_entertainment": profile.block_entertainment,
        "block_ecommerce": profile.block_ecommerce,
        "block_youtube": profile.block_youtube,
        "block_messaging": profile.block_messaging,
        "block_ai": profile.block_ai,
        "check_continuous_typing": profile.check_continuous_typing,
        "continuous_typing_seconds": profile.continuous_typing_seconds,
        "check_afk": profile.check_afk,
        "afk_seconds": profile.afk_seconds,
        "auto_loud_alert_after": profile.auto_loud_alert_after,
    }


def classify_activity(
    process_name: str,
    window_title: str,
    profile_cfg: Dict[str, object],
    custom_blacklist: Optional[List[str]] = None,
) -> Tuple[bool, str, str]:
    """
    Phân tích ứng dụng/cửa sổ hiện tại có vi phạm quy tắc tiết học hay không.
    Trả về: (is_violation, category_code, human_reason_vi)
    """
    proc = (process_name or "").lower().replace(".exe", "").strip()
    title = (window_title or "").lower().strip()
    combined = f"{proc} {title}"

    if not combined.strip():
        return False, "ok", ""

    # Bỏ qua chính ứng dụng ClassGuard
    if "classguard" in combined:
        return False, "ok", ""

    # 1. Danh sách từ khóa cấm tùy chỉnh do giảng viên thêm
    if custom_blacklist:
        for kw in custom_blacklist:
            kw_clean = kw.strip().lower()
            if kw_clean and kw_clean in combined:
                return True, "custom_blocked", f"Mở nội dung bị cấm ({kw.strip()})"

    # 2. Mạng xã hội
    if profile_cfg.get("block_social", True):
        for kw in SOCIAL_MEDIA_KEYWORDS:
            if kw in combined:
                return True, "social_media", f"Mở mạng xã hội ({kw.title()})"

    # 3. Trò chơi (Game)
    if profile_cfg.get("block_games", True):
        for kw in GAME_KEYWORDS:
            if kw in combined:
                return True, "game", f"Mở trò chơi ({kw.title()})"

    # 4. Giải trí / Phim / Nhạc
    if profile_cfg.get("block_entertainment", True):
        for kw in ENTERTAINMENT_KEYWORDS:
            if kw in combined:
                return True, "entertainment", f"Xem giải trí ({kw.title()})"

    # 5. Sàn thương mại điện tử
    if profile_cfg.get("block_ecommerce", True):
        for kw in ECOMMERCE_KEYWORDS:
            if kw in combined:
                return True, "ecommerce", f"Lướt mua sắm ({kw.title()})"

    # 6. YouTube (khi giảng viên bật cấm)
    if profile_cfg.get("block_youtube", True):
        for kw in YOUTUBE_KEYWORDS:
            if kw in combined:
                return True, "youtube", "Mở YouTube trong giờ học"

    # 7. Ứng dụng nhắn tin (Messenger, Zalo, Discord...)
    if profile_cfg.get("block_messaging", True):
        for kw in MESSAGING_KEYWORDS:
            if kw in combined:
                return True, "messaging", f"Mở ứng dụng nhắn tin ({kw.title()})"

    # 8. Công cụ AI (chỉ cấm khi giảng viên bật, VD chế độ Kiểm tra)
    if profile_cfg.get("block_ai", False):
        for kw in AI_ASSISTANT_KEYWORDS:
            if kw in combined:
                return True, "ai_tool", f"Mở công cụ AI khi kiểm tra ({kw})"

    return False, "ok", ""


def is_approved_typing_context(process_name: str, window_title: str) -> bool:
    """
    Kiểm tra xem cửa sổ đang gõ có thuộc nhóm ghi chú/học tập/lập trình hợp lệ không.
    Tránh báo nhầm khi sinh viên đang ghi chú bài giảng hoặc lập trình thực hành.
    """
    proc = (process_name or "").lower().replace(".exe", "").strip()
    title = (window_title or "").lower().strip()
    combined = f"{proc} {title}"
    return any(app in combined for app in APPROVED_TYPING_APPS)


# ==============================================================================
# MÃ ĐIỂM DANH ĐỘNG (DYNAMIC QR + PIN 6 SỐ XOAY MỖI 8 GIÂY)
# ==============================================================================

def generate_dynamic_checkin_code(
    session_secret: str,
    now_ts: Optional[float] = None,
    step_seconds: int = QR_ROTATION_SECONDS,
) -> Tuple[str, str, int, int]:
    """
    Sinh mã điểm danh động thay đổi mỗi 8 giây dựa trên HMAC-SHA256 (kiểu TOTP).
    Trả về: (pin_6_digits, short_sig, time_slot, seconds_remaining)
    """
    ts = time.time() if now_ts is None else now_ts
    slot = int(ts // step_seconds)
    remaining = step_seconds - int(ts % step_seconds)
    digest = hmac.new(
        session_secret.encode("utf-8"),
        f"CHECKIN_SLOT:{slot}".encode("utf-8"),
        hashlib.sha256,
    ).digest()
    # Lấy 4 byte đầu tạo mã PIN 6 chữ số dễ đọc cho máy không có camera
    code_int = int.from_bytes(digest[:4], "big") % 1_000_000
    pin = f"{code_int:06d}"
    short_sig = digest[4:10].hex()
    return pin, short_sig, slot, remaining


def verify_dynamic_checkin_code(
    session_secret: str,
    submitted_pin: str,
    now_ts: Optional[float] = None,
    step_seconds: int = QR_ROTATION_SECONDS,
    grace_slots: int = 1,
) -> bool:
    """
    Xác thực mã điểm danh 6 số (cho phép trễ tối đa 1 chu kỳ = 8 giây để sinh viên
    nhập kịp lúc mã vừa đổi, nhưng vẫn chống gửi ảnh sang nơi khác).
    """
    cleaned = "".join(ch for ch in (submitted_pin or "") if ch.isdigit())
    if len(cleaned) != 6:
        return False

    ts = time.time() if now_ts is None else now_ts
    current_slot = int(ts // step_seconds)
    for offset in range(0, grace_slots + 1):
        slot = current_slot - offset
        if slot < 0:
            continue
        digest = hmac.new(
            session_secret.encode("utf-8"),
            f"CHECKIN_SLOT:{slot}".encode("utf-8"),
            hashlib.sha256,
        ).digest()
        expected_pin = f"{int.from_bytes(digest[:4], 'big') % 1_000_000:06d}"
        if hmac.compare_digest(expected_pin, cleaned):
            return True
    return False


def build_qr_payload(hub_host: str, hub_port: int, pin: str, short_sig: str) -> str:
    """Chuỗi dữ liệu gọn nhúng vào mã QR động chiếu lên màn hình."""
    return f"CG1|{hub_host}:{hub_port}|{pin}|{short_sig}"


def parse_qr_payload(raw_text: str) -> Optional[Dict[str, str]]:
    """Phân tích chuỗi QR động (hoặc chỉ mã PIN 6 số)."""
    text = (raw_text or "").strip()
    if not text:
        return None
    if text.startswith("CG1|"):
        parts = text.split("|")
        if len(parts) >= 3:
            host_port = parts[1]
            pin = parts[2]
            host, _, port = host_port.partition(":")
            return {
                "host": host.strip(),
                "port": port.strip() or str(DEFAULT_HTTP_PORT),
                "pin": pin.strip(),
            }
    digits = "".join(ch for ch in text if ch.isdigit())
    if len(digits) == 6:
        return {"host": "", "port": "", "pin": digits}
    return None


# ==============================================================================
# CÔNG THỨC TÍNH ĐIỂM CHUYÊN CẦN (10% HỌC PHẦN)
# Theo đề xuất: Ở lớp 100%, không lẻn về sớm là yếu tố quyết định điểm chuyên cần!
# ==============================================================================

@dataclass
class AttendanceGradeResult:
    presence_ratio: float          # 0.0 -> 1.0 (% thời lượng hiện diện trong lớp)
    focus_score: float             # 0.0 -> 100.0 (điểm tập trung trong buổi)
    left_early: bool               # True nếu lẻn ra ngoài / ngắt kết nối sớm trước khi hết tiết
    late_minutes: float            # Số phút vào trễ
    grade_scale_10: float          # Điểm chuyên cần buổi học (thang 10)
    weighted_10_percent: float     # Quy đổi trực tiếp vào 10% điểm học phần (0.00 -> 1.00)
    evaluation_label: str          # Đánh giá dễ hiểu cho giảng viên & sinh viên


def calculate_attendance_grade(
    present_seconds: float,
    total_teaching_seconds: float,
    violation_seconds: float,
    violation_count: int,
    left_early: bool = False,
    late_minutes: float = 0.0,
    tamper_flagged: bool = False,
    poll_total: int = 0,
    poll_answered: int = 0,
) -> AttendanceGradeResult:
    """
    Tính điểm chuyên cần buổi học (thang 10, đóng góp 10% điểm môn học):
    - Yếu tố quyết định (80% trọng số chuyên cần = 8.0/10 điểm):
      Hiện diện đủ 100% thời lượng tiết học và KHÔNG lẻn về sớm.
      * Nếu hiện diện >= 95% và không về sớm -> đạt trọn 8.0/8.0 phần hiện diện.
      * Nếu lẻn về sớm (mất tín hiệu trước khi giảng viên kết thúc tiết học) -> bị trừ phạt nặng (-3.0 điểm)
        và giới hạn trần không quá 5.0/10.
      * Nếu hiện diện < 50% -> không đạt chuyên cần buổi học (0.0 điểm).
    - Yếu tố chất lượng học tập (20% trọng số chuyên cần = 2.0/10 điểm):
      Dựa trên Điểm tập trung (Focus Score 0..100) + phản hồi câu hỏi nhanh (Quick Poll).
    - Nếu phát hiện gian lận / can thiệp bẻ khóa phần mềm -> 0.0 điểm chuyên cần.
    """
    total = max(total_teaching_seconds, 1.0)
    presence_ratio = max(0.0, min(1.0, present_seconds / total))

    # Tính Điểm tập trung (0..100)
    # Trừ theo tỷ lệ thời gian vi phạm + số lần vi phạm
    active_time = max(present_seconds, 60.0)
    violation_ratio = min(1.0, violation_seconds / active_time)
    focus_penalty = (violation_ratio * 70.0) + min(30.0, violation_count * 4.0)
    if poll_total > 0:
        missed_polls = max(0, poll_total - poll_answered)
        focus_penalty += min(25.0, (missed_polls / poll_total) * 25.0)
    focus_score = round(max(0.0, min(100.0, 100.0 - focus_penalty)), 1)

    if tamper_flagged:
        return AttendanceGradeResult(
            presence_ratio=round(presence_ratio, 4),
            focus_score=0.0,
            left_early=left_early,
            late_minutes=round(late_minutes, 1),
            grade_scale_10=0.0,
            weighted_10_percent=0.0,
            evaluation_label="Nghi ngờ can thiệp phần mềm (0đ)",
        )

    if presence_ratio < 0.50:
        return AttendanceGradeResult(
            presence_ratio=round(presence_ratio, 4),
            focus_score=focus_score,
            left_early=left_early,
            late_minutes=round(late_minutes, 1),
            grade_scale_10=0.0,
            weighted_10_percent=0.0,
            evaluation_label="Không đạt (<50% thời lượng tiết)",
        )

    # 8.0 điểm cho việc ở lớp trọn vẹn 100% (du di nhẹ >=95% do sai số mạng vài giây)
    if presence_ratio >= 0.95 and not left_early:
        presence_points = 8.0
    else:
        presence_points = 8.0 * presence_ratio

    # 2.0 điểm cho mức độ tập trung học tập
    focus_points = 2.0 * (focus_score / 100.0)

    raw_grade = presence_points + focus_points

    # Trừ nhẹ nếu đi trễ quá 10 phút
    if late_minutes > 10.0:
        raw_grade -= min(1.5, (late_minutes - 10.0) * 0.05)

    # Xử lý mạnh hành vi lẻn ra ngoài / về sớm (yếu tố cốt lõi giảng viên yêu cầu)
    if left_early:
        raw_grade = min(5.0, raw_grade - 3.0)

    grade_10 = round(max(0.0, min(10.0, raw_grade)), 2)
    weighted_10 = round(grade_10 * 0.1, 3)

    if left_early:
        label = "Lẻn về sớm / Mất kết nối giữa tiết"
    elif presence_ratio >= 0.95 and focus_score >= 85.0:
        label = "Xuất sắc (Đủ 100% & Tập trung cao)"
    elif presence_ratio >= 0.95:
        label = "Đủ tiết (Cần cải thiện tập trung)"
    elif presence_ratio >= 0.80:
        label = "Đạt chuyên cần"
    else:
        label = "Hiện diện thấp (50%–79%)"

    return AttendanceGradeResult(
        presence_ratio=round(presence_ratio, 4),
        focus_score=focus_score,
        left_early=left_early,
        late_minutes=round(late_minutes, 1),
        grade_scale_10=grade_10,
        weighted_10_percent=weighted_10,
        evaluation_label=label,
    )
