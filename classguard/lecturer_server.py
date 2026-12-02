"""
ClassGuard — Classroom Hub Server cục bộ chạy trên máy Giảng viên (Local-First).
- Điều phối điểm danh bằng QR động (8 giây) + PIN 6 số + Mạng LAN/Wi-Fi BSSID + Sóng siêu âm.
- Xác thực mọi gói tin Heartbeat của sinh viên bằng chữ ký HMAC-SHA256 + số thứ tự tăng dần
  + thử thách ngẫu nhiên (rolling challenge) + kiểm tra SHA-256 toàn vẹn mã nguồn để chống bypass.
- Watchdog theo dõi liên tục việc có mặt 100% trong tiết học và tính tự động Điểm chuyên cần (10%).
"""

from __future__ import annotations

import json
import secrets
import threading
import time
import unicodedata
import urllib.parse
from dataclasses import dataclass, field
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .audio_beacon import encode_pin_to_ultrasonic_wav, play_wav_async
from .dashboard_ui import render_lecturer_dashboard_html
from .database import ClassroomDatabase
from .integrity import (
    generate_session_secret,
    load_expected_student_digest,
    verify_payload,
)
from .lan_discovery import (
    ClassroomBroadcaster,
    get_local_lan_ip,
    get_wifi_info,
    same_subnet_24,
)
from .protocol import (
    CLASS_PROFILES,
    DEFAULT_HTTP_PORT,
    HEARTBEAT_INTERVAL_SECONDS,
    HEARTBEAT_TIMEOUT_SECONDS,
    QR_ROTATION_SECONDS,
    build_qr_payload,
    calculate_attendance_grade,
    generate_dynamic_checkin_code,
    profile_to_dict,
    verify_dynamic_checkin_code,
)
from .qrcode_pure import generate_qr_svg


@dataclass
class LiveStudentState:
    student_id: str
    full_name: str
    device_id: str
    device_name: str
    client_ip: str
    wifi_ssid: str
    wifi_bssid: str
    bssid_mismatch: bool
    vm_warning: str
    client_secret: str
    next_challenge: str
    last_seq: int
    integrity_digest: str
    tamper_flagged: bool = False
    tamper_reason: str = ""
    joined_at: float = 0.0
    last_seen_at: float = 0.0
    left_at: Optional[float] = None
    is_online: bool = True
    left_early: bool = False
    excused_exit: bool = False
    present_seconds: float = 0.0
    violation_seconds: float = 0.0
    violation_count: int = 0
    current_violation: str = ""
    current_violation_category: str = "ok"
    current_violation_started_at: float = 0.0
    current_app: str = ""
    poll_answered: int = 0
    pending_commands: List[Dict[str, Any]] = field(default_factory=list)


class ClassroomHub:
    """Bộ não điều phối phiên học của Giảng viên."""

    def __init__(
        self,
        db_path: Optional[Path] = None,
        port: int = DEFAULT_HTTP_PORT,
        enforce_integrity_digest: bool = True,
        enable_broadcaster: bool = True,
    ) -> None:
        base_data = Path.home() / ".classguard_data"
        self.db = ClassroomDatabase(db_path or (base_data / "classguard_lecturer.db"))
        self.port = port
        self.hub_ip = get_local_lan_ip()
        self.lecturer_wifi_ssid, self.lecturer_wifi_bssid = get_wifi_info()
        expected_digest, has_strict_manifest = load_expected_student_digest()
        self.expected_client_digest: Optional[str] = expected_digest
        self.enforce_integrity_digest = enforce_integrity_digest and has_strict_manifest

        self._lock = threading.RLock()
        self.session_id: str = ""
        self.session_secret: str = generate_session_secret()
        self.course_name: str = "Lớp học mới"
        self.room_name: str = "Phòng A101"
        self.lecturer_name: str = "Giảng viên"
        self.status: str = "idle"  # idle | active | break | ended
        self.started_at: float = 0.0
        self.ended_at: float = 0.0
        self.break_started_at: Optional[float] = None
        self.total_break_seconds: float = 0.0

        self.profile_cfg: Dict[str, Any] = profile_to_dict(CLASS_PROFILES["lecture"])
        self.custom_blacklist: List[str] = []
        self.ultrasonic_enabled: bool = False
        self.eyes_on_me_until: float = 0.0

        self.students: Dict[str, LiveStudentState] = {}
        self.focus_history: List[Dict[str, Any]] = []
        self._last_chart_sample_at: float = 0.0
        self._last_ultrasonic_slot: int = -1

        self.polls_total: int = 0
        self.active_poll: Optional[Dict[str, Any]] = None

        self._httpd: Optional[ThreadingHTTPServer] = None
        self._server_thread: Optional[threading.Thread] = None
        self._watchdog_stop = threading.Event()
        self._watchdog_thread: Optional[threading.Thread] = None
        self._enable_broadcaster = enable_broadcaster
        self._broadcaster = ClassroomBroadcaster(self._discovery_payload, interval=2.0)

    def _discovery_payload(self) -> Optional[Dict[str, Any]]:
        with self._lock:
            if self.status not in ("active", "break"):
                return None
            return {
                "session_id": self.session_id,
                "course_name": self.course_name,
                "room_name": self.room_name,
                "lecturer_name": self.lecturer_name,
                "host": self.hub_ip,
                "port": self.port,
                "status": self.status,
            }

    def start_server(self) -> Tuple[str, int]:
        """Khởi động HTTP Server cục bộ và luồng Watchdog giám sát."""
        hub = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: Any) -> None:
                # Ẩn log HTTP mặc định để console gọn sạch
                return

            def _send_json(self, data: Any, status: int = 200) -> None:
                raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(raw)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(raw)

            def _send_bytes(self, data: bytes, content_type: str, filename: str = "") -> None:
                self.send_response(200)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(data)))
                if filename:
                    ascii_name = filename.encode("ascii", "ignore").decode("ascii") or "ClassGuard_Report.csv"
                    utf8_name = urllib.parse.quote(filename)
                    self.send_header(
                        "Content-Disposition",
                        f'attachment; filename="{ascii_name}"; filename*=UTF-8\'\'{utf8_name}',
                    )
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(data)

            def _read_json(self) -> Dict[str, Any]:
                length = int(self.headers.get("Content-Length", "0") or "0")
                if length <= 0:
                    return {}
                raw = self.rfile.read(min(length, 2_000_000))
                try:
                    return json.loads(raw.decode("utf-8"))
                except Exception:
                    return {}

            def do_GET(self) -> None:
                parsed = urllib.parse.urlparse(self.path)
                path = parsed.path

                if path == "/" or path == "/index.html":
                    html = render_lecturer_dashboard_html().encode("utf-8")
                    self._send_bytes(html, "text/html; charset=utf-8")
                    return

                if path == "/api/public/info":
                    self._send_json(hub.get_public_info())
                    return

                if path == "/api/lecturer/state":
                    self._send_json(hub.get_dashboard_state())
                    return

                if path == "/api/lecturer/export_csv":
                    csv_bytes, fname = hub.export_attendance_csv()
                    self._send_bytes(csv_bytes, "text/csv; charset=utf-8", filename=fname)
                    return

                self._send_json({"error": "Không tìm thấy đường dẫn"}, status=404)

            def do_POST(self) -> None:
                parsed = urllib.parse.urlparse(self.path)
                path = parsed.path
                body = self._read_json()
                client_ip = self.client_address[0]

                if path == "/api/lecturer/start":
                    res = hub.start_session(
                        course_name=str(body.get("course_name", "Môn học")),
                        room_name=str(body.get("room_name", "Phòng học")),
                        lecturer_name=str(body.get("lecturer_name", "Giảng viên")),
                        profile_id=str(body.get("profile_id", "lecture")),
                    )
                    self._send_json(res)
                    return

                if path == "/api/lecturer/end":
                    self._send_json(hub.end_session())
                    return

                if path == "/api/lecturer/break":
                    self._send_json(hub.toggle_break())
                    return

                if path == "/api/lecturer/profile":
                    self._send_json(hub.update_profile(body))
                    return

                if path == "/api/lecturer/ultrasonic":
                    enabled = bool(body.get("enabled", False))
                    self._send_json(hub.set_ultrasonic(enabled))
                    return

                if path == "/api/lecturer/eyes_on_me":
                    seconds = int(body.get("seconds", 60) or 0)
                    self._send_json(hub.set_eyes_on_me(seconds))
                    return

                if path == "/api/lecturer/poll":
                    if body.get("close"):
                        self._send_json(hub.close_poll())
                    else:
                        self._send_json(
                            hub.launch_poll(
                                question=str(body.get("question", "")),
                                options=list(body.get("options", [])),
                                duration_seconds=int(body.get("duration_seconds", 30) or 30),
                            )
                        )
                    return

                if path == "/api/lecturer/action":
                    self._send_json(
                        hub.student_action(
                            student_id=str(body.get("student_id", "")),
                            action=str(body.get("action", "")),
                            message=str(body.get("message", "")),
                        )
                    )
                    return

                if path == "/api/lecturer/roster/import":
                    self._send_json(hub.import_roster_text(str(body.get("text", ""))))
                    return

                if path == "/api/lecturer/roster/delete":
                    sid = str(body.get("student_id", ""))
                    hub.db.delete_roster_student(sid)
                    self._send_json({"ok": True})
                    return

                # --- API DÀNH CHO ỨNG DỤNG SINH VIÊN ---
                if path == "/api/student/checkin":
                    ok, payload = hub.handle_student_checkin(body, client_ip)
                    self._send_json(payload, status=200 if ok else 400)
                    return

                if path == "/api/student/heartbeat":
                    ok, payload = hub.handle_student_heartbeat(body, client_ip)
                    self._send_json(payload, status=200 if ok else 401)
                    return

                if path == "/api/student/poll_answer":
                    ok, payload = hub.handle_student_poll_answer(body)
                    self._send_json(payload, status=200 if ok else 400)
                    return

                if path == "/api/student/leave":
                    self._send_json(hub.handle_student_leave(body))
                    return

                self._send_json({"error": "Endpoint không hợp lệ"}, status=404)

        self._httpd = ThreadingHTTPServer(("0.0.0.0", self.port), Handler)
        self.port = self._httpd.server_address[1]
        self._server_thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._server_thread.start()

        self._watchdog_stop.clear()
        self._watchdog_thread = threading.Thread(target=self._watchdog_loop, daemon=True)
        self._watchdog_thread.start()

        if self._enable_broadcaster:
            self._broadcaster.start()

        return self.hub_ip, self.port

    def stop_server(self) -> None:
        self._watchdog_stop.set()
        self._broadcaster.stop()
        if self._httpd:
            self._httpd.shutdown()
            self._httpd.server_close()
            self._httpd = None
        self.db.close()

    # ------------------------------------------------------------------
    # QUẢN LÝ PHIÊN HỌC CỦA GIẢNG VIÊN
    # ------------------------------------------------------------------

    def get_teaching_seconds(self, now: Optional[float] = None) -> float:
        """Tính tổng số giây giảng dạy thực tế (đã trừ thời gian nghỉ giải lao)."""
        if self.started_at <= 0:
            return 0.0
        ref = self.ended_at if (self.status == "ended" and self.ended_at > 0) else (now or time.time())
        raw = max(0.0, ref - self.started_at)
        ongoing_break = (ref - self.break_started_at) if (self.status == "break" and self.break_started_at) else 0.0
        return max(1.0, raw - self.total_break_seconds - max(0.0, ongoing_break))

    def start_session(
        self,
        course_name: str,
        room_name: str,
        lecturer_name: str,
        profile_id: str = "lecture",
    ) -> Dict[str, Any]:
        with self._lock:
            now = time.time()
            self.session_id = f"SES-{int(now)}-{secrets.token_hex(3).upper()}"
            self.session_secret = generate_session_secret()
            self.course_name = course_name.strip() or "Môn học"
            self.room_name = room_name.strip() or "Phòng học"
            self.lecturer_name = lecturer_name.strip() or "Giảng viên"
            prof = CLASS_PROFILES.get(profile_id, CLASS_PROFILES["lecture"])
            self.profile_cfg = profile_to_dict(prof)
            self.status = "active"
            self.started_at = now
            self.ended_at = 0.0
            self.break_started_at = None
            self.total_break_seconds = 0.0
            self.eyes_on_me_until = 0.0
            self.students.clear()
            self.focus_history.clear()
            self._last_chart_sample_at = 0.0
            self.polls_total = 0
            self.active_poll = None

            self.hub_ip = get_local_lan_ip()
            self.lecturer_wifi_ssid, self.lecturer_wifi_bssid = get_wifi_info()

            self.db.create_session(
                self.session_id,
                self.course_name,
                self.room_name,
                self.lecturer_name,
                prof.profile_id,
                now,
            )
            return {"ok": True, "session_id": self.session_id, "status": self.status}

    def end_session(self) -> Dict[str, Any]:
        with self._lock:
            if self.status not in ("active", "break"):
                return {"ok": False, "error": "Chưa có tiết học nào đang diễn ra"}
            now = time.time()
            if self.status == "break" and self.break_started_at:
                self.total_break_seconds += max(0.0, now - self.break_started_at)
                self.break_started_at = None
            self.status = "ended"
            self.ended_at = now
            self.eyes_on_me_until = 0.0
            self.ultrasonic_enabled = False
            self.active_poll = None
            self.db.finish_session(self.session_id, now, self.total_break_seconds)
            self._persist_all_students(now)
            return {"ok": True, "status": self.status}

    def toggle_break(self) -> Dict[str, Any]:
        with self._lock:
            now = time.time()
            if self.status == "active":
                self.status = "break"
                self.break_started_at = now
                for st in self.students.values():
                    st.current_violation = ""
                    st.current_violation_category = "ok"
                    st.current_violation_started_at = 0.0
                return {"ok": True, "status": "break"}
            if self.status == "break":
                if self.break_started_at:
                    self.total_break_seconds += max(0.0, now - self.break_started_at)
                self.break_started_at = None
                self.status = "active"
                for st in self.students.values():
                    if st.is_online:
                        st.last_seen_at = now
                return {"ok": True, "status": "active"}
            return {"ok": False, "error": "Chỉ bật giải lao khi tiết học đang chạy"}

    def update_profile(self, body: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            if "profile_id" in body and body["profile_id"] in CLASS_PROFILES:
                self.profile_cfg = profile_to_dict(CLASS_PROFILES[str(body["profile_id"])])
            for key in (
                "block_social",
                "block_games",
                "block_entertainment",
                "block_ecommerce",
                "block_youtube",
                "block_messaging",
                "block_ai",
                "check_continuous_typing",
                "check_afk",
            ):
                if key in body:
                    self.profile_cfg[key] = bool(body[key])
            for num_key in ("continuous_typing_seconds", "afk_seconds", "auto_loud_alert_after"):
                if num_key in body:
                    try:
                        self.profile_cfg[num_key] = max(0, int(body[num_key]))
                    except Exception:
                        pass
            if "custom_blacklist" in body and isinstance(body["custom_blacklist"], list):
                self.custom_blacklist = [str(x).strip() for x in body["custom_blacklist"] if str(x).strip()]
            return {"ok": True, "profile_cfg": self.profile_cfg, "custom_blacklist": self.custom_blacklist}

    def set_ultrasonic(self, enabled: bool) -> Dict[str, Any]:
        with self._lock:
            self.ultrasonic_enabled = enabled
            self._last_ultrasonic_slot = -1
            return {"ok": True, "ultrasonic_enabled": self.ultrasonic_enabled}

    def set_eyes_on_me(self, seconds: int) -> Dict[str, Any]:
        with self._lock:
            if seconds <= 0:
                self.eyes_on_me_until = 0.0
            else:
                self.eyes_on_me_until = time.time() + min(300, seconds)
            return {"ok": True, "eyes_on_me_remaining": max(0, int(self.eyes_on_me_until - time.time()))}

    def launch_poll(self, question: str, options: List[str], duration_seconds: int = 30) -> Dict[str, Any]:
        with self._lock:
            q = question.strip() or "Điểm danh tương tác nhanh: Bạn đang theo dõi bài giảng?"
            opts = [str(o).strip() for o in options if str(o).strip()]
            if len(opts) < 2:
                opts = ["A. Có, đang theo dõi tốt", "B. Cần giảng viên nói chậm lại", "C. Có câu hỏi thắc mắc"]
            self.polls_total += 1
            self.active_poll = {
                "poll_id": f"POLL-{self.polls_total}-{secrets.token_hex(2)}",
                "question": q,
                "options": opts[:4],
                "created_at": time.time(),
                "expires_at": time.time() + max(15, min(180, duration_seconds)),
                "responses": {},
            }
            return {"ok": True, "poll": self.active_poll}

    def close_poll(self) -> Dict[str, Any]:
        with self._lock:
            self.active_poll = None
            return {"ok": True}

    def student_action(self, student_id: str, action: str, message: str = "") -> Dict[str, Any]:
        with self._lock:
            sid = student_id.strip()
            if action == "unlock_device":
                self.db.reset_device_binding(sid)
                return {"ok": True, "message": f"Đã mở khóa liên kết thiết bị cho {sid}"}

            st = self.students.get(sid)
            if not st:
                return {"ok": False, "error": "Không tìm thấy sinh viên trong phiên hiện tại"}

            if action == "loud_alert":
                st.pending_commands.append(
                    {
                        "type": "loud_alert",
                        "reason": message or st.current_violation or "Giảng viên yêu cầu tập trung ngay!",
                        "issued_at": time.time(),
                    }
                )
                return {"ok": True, "message": f"Đã gửi lệnh phát loa cảnh báo tới {st.full_name}"}

            if action == "nudge":
                st.pending_commands.append(
                    {
                        "type": "nudge",
                        "message": message or "Giảng viên nhắc nhở: Vui lòng quay lại bài học!",
                        "issued_at": time.time(),
                    }
                )
                return {"ok": True, "message": f"Đã gửi nhắc nhở riêng tới {st.full_name}"}

            if action == "excuse_exit":
                st.excused_exit = True
                st.left_early = False
                return {"ok": True, "message": f"Đã xác nhận phép ra ngoài cho {st.full_name}"}

            return {"ok": False, "error": "Hành động không hỗ trợ"}

    def import_roster_text(self, raw_text: str) -> Dict[str, Any]:
        """Nhập danh sách lớp siêu dễ: mỗi dòng 'MSSV, Họ và tên' hoặc 'MSSV\tHọ và tên'."""
        rows: List[Tuple[str, str, str]] = []
        for line in raw_text.splitlines():
            clean = line.strip()
            if not clean:
                continue
            # Bỏ qua dòng tiêu đề nếu có
            lower = clean.lower()
            if lower.startswith("mssv") or lower.startswith("stt"):
                continue
            if "," in clean:
                parts = [p.strip() for p in clean.split(",")]
            elif "\t" in clean:
                parts = [p.strip() for p in clean.split("\t")]
            elif ";" in clean:
                parts = [p.strip() for p in clean.split(";")]
            else:
                parts = clean.split(None, 1)
            if len(parts) >= 2:
                rows.append((parts[0], parts[1], parts[2] if len(parts) > 2 else ""))
        added = self.db.upsert_roster_students(rows)
        return {"ok": True, "imported": added}

    # ------------------------------------------------------------------
    # XỬ LÝ TỪ ỨNG DỤNG SINH VIÊN (ĐIỂM DANH + HEARTBEAT KÝ HMAC)
    # ------------------------------------------------------------------

    def handle_student_checkin(self, body: Dict[str, Any], client_ip: str) -> Tuple[bool, Dict[str, Any]]:
        with self._lock:
            if self.status not in ("active", "break"):
                return False, {"error": "Tiết học chưa bắt đầu hoặc đã kết thúc."}

            sid = str(body.get("student_id", "")).strip()
            full_name = str(body.get("full_name", "")).strip()
            pin = str(body.get("pin", "")).strip()
            device_id = str(body.get("device_id", "")).strip()
            device_name = str(body.get("device_name", "")).strip() or "Windows PC"
            wifi_ssid = str(body.get("wifi_ssid", "")).strip()
            wifi_bssid = str(body.get("wifi_bssid", "")).strip().lower()
            integrity_digest = str(body.get("integrity_digest", "")).strip()
            vm_warning = str(body.get("vm_warning", "")).strip()

            if not sid or not full_name:
                return False, {"error": "Vui lòng nhập đầy đủ Mã số sinh viên (MSSV) và Họ tên."}
            if not device_id:
                return False, {"error": "Thiếu mã định danh thiết bị."}

            # 1. Xác thực mã QR / PIN động xoay mỗi 8 giây
            if not verify_dynamic_checkin_code(self.session_secret, pin):
                return False, {
                    "error": "Mã điểm danh 6 số không đúng hoặc đã hết hạn (mã đổi mỗi 8 giây). Hãy nhìn lại màn chiếu!"
                }

            # 2. Xác thực cùng mạng Wi-Fi/LAN phòng học
            if not same_subnet_24(self.hub_ip, client_ip):
                return False, {
                    "error": f"Thiết bị ({client_ip}) không nằm trong mạng Wi-Fi phòng học ({self.hub_ip}). Hãy kết nối đúng Wi-Fi trường!"
                }

            # 3. Xác thực Device Binding (1 MSSV <-> 1 Thiết bị)
            ok_bind, bind_msg = self.db.check_and_bind_device(sid, full_name, device_id, device_name)
            if not ok_bind:
                return False, {"error": bind_msg}

            now = time.time()
            # Kiểm tra BSSID điểm phát Wi-Fi (cảnh báo nếu sinh viên nối từ tòa nhà khác trong cùng mạng trường)
            bssid_mismatch = bool(
                self.lecturer_wifi_bssid
                and wifi_bssid
                and self.lecturer_wifi_bssid != wifi_bssid
            )

            # Kiểm tra mã băm toàn vẹn chống bản bẻ khóa / chỉnh sửa
            tamper_flagged = False
            tamper_reason = ""
            if not integrity_digest:
                tamper_flagged = True
                tamper_reason = "Thiếu chữ ký toàn vẹn ứng dụng"
            elif self.enforce_integrity_digest and self.expected_client_digest and integrity_digest != self.expected_client_digest:
                tamper_flagged = True
                tamper_reason = "Mã băm phần mềm không khớp bản chính thức (Nghi ngờ chỉnh sửa/bẻ khóa)"
                self.db.log_violation(
                    self.session_id,
                    sid,
                    full_name,
                    "tamper",
                    tamper_reason,
                    severity=3,
                )

            if vm_warning:
                self.db.log_violation(
                    self.session_id,
                    sid,
                    full_name,
                    "vm_detected",
                    vm_warning,
                    severity=2,
                )

            # Nếu sinh viên quay lại sau khi rớt mạng -> giữ nguyên thời lượng hiện diện đã tích lũy
            existing = self.students.get(sid)
            client_secret = generate_session_secret(16)
            first_challenge = secrets.token_hex(8)

            if existing:
                existing.full_name = full_name
                existing.client_ip = client_ip
                existing.wifi_ssid = wifi_ssid
                existing.wifi_bssid = wifi_bssid
                existing.bssid_mismatch = bssid_mismatch
                existing.client_secret = client_secret
                existing.next_challenge = first_challenge
                existing.last_seq = 0
                existing.last_seen_at = now
                existing.is_online = True
                existing.left_at = None
                existing.left_early = False
                if tamper_flagged:
                    existing.tamper_flagged = True
                    existing.tamper_reason = tamper_reason
            else:
                self.students[sid] = LiveStudentState(
                    student_id=sid,
                    full_name=full_name,
                    device_id=device_id,
                    device_name=device_name,
                    client_ip=client_ip,
                    wifi_ssid=wifi_ssid,
                    wifi_bssid=wifi_bssid,
                    bssid_mismatch=bssid_mismatch,
                    vm_warning=vm_warning,
                    client_secret=client_secret,
                    next_challenge=first_challenge,
                    last_seq=0,
                    integrity_digest=integrity_digest,
                    tamper_flagged=tamper_flagged,
                    tamper_reason=tamper_reason,
                    joined_at=now,
                    last_seen_at=now,
                    is_online=True,
                )

            return True, {
                "ok": True,
                "message": "Điểm danh thành công! Chúc bạn học tốt.",
                "session_id": self.session_id,
                "course_name": self.course_name,
                "room_name": self.room_name,
                "lecturer_name": self.lecturer_name,
                "session_status": self.status,
                "client_secret": client_secret,
                "next_challenge": first_challenge,
                "heartbeat_interval": HEARTBEAT_INTERVAL_SECONDS,
                "profile_cfg": self.profile_cfg,
                "custom_blacklist": self.custom_blacklist,
            }

    def handle_student_heartbeat(self, body: Dict[str, Any], client_ip: str) -> Tuple[bool, Dict[str, Any]]:
        with self._lock:
            sid = str(body.get("student_id", "")).strip()
            device_id = str(body.get("device_id", "")).strip()
            seq = int(body.get("seq", 0) or 0)
            challenge = str(body.get("challenge", "")).strip()
            integrity_digest = str(body.get("integrity_digest", "")).strip()
            is_violation = bool(body.get("is_violation", False))
            violation_category = str(body.get("violation_category", "ok"))
            violation_reason = str(body.get("violation_reason", ""))
            current_app = str(body.get("current_app", ""))
            signature = str(body.get("signature", ""))

            st = self.students.get(sid)
            if not st or st.device_id != device_id:
                return False, {"error": "Phiên điểm danh không tồn tại hoặc sai thiết bị."}

            # Nếu tiết học đã kết thúc -> báo sinh viên tắt giám sát ngay lập tức
            if self.status == "ended":
                grade = self._compute_student_grade(st, time.time())
                return True, {
                    "ok": True,
                    "session_status": "ended",
                    "next_challenge": "",
                    "pending_commands": [],
                    "eyes_on_me_remaining": 0,
                    "active_poll": None,
                    "student_stats": {
                        "presence_pct": round(grade.presence_ratio * 100, 1),
                        "focus_score": grade.focus_score,
                        "grade_10": grade.grade_scale_10,
                        "weighted_10": grade.weighted_10_percent,
                        "evaluation_label": grade.evaluation_label,
                    },
                }

            # Xác thực chống giả mạo gói tin Heartbeat (HMAC + Rolling Challenge + Sequence)
            expected_fields = [
                sid,
                device_id,
                str(seq),
                challenge,
                integrity_digest,
                "1" if is_violation else "0",
                violation_reason,
            ]
            sig_ok = verify_payload(st.client_secret, expected_fields, signature)
            challenge_ok = (challenge == st.next_challenge) and (seq > st.last_seq)

            if not sig_ok or not challenge_ok:
                st.tamper_flagged = True
                st.tamper_reason = "Gói tin Heartbeat không hợp lệ (Nghi ngờ giả mạo / Replay Attack)"
                self.db.log_violation(
                    self.session_id,
                    st.student_id,
                    st.full_name,
                    "tamper",
                    st.tamper_reason,
                    severity=3,
                )
                return False, {"error": "Xác thực bảo mật thất bại."}

            digest_changed = bool(st.integrity_digest and integrity_digest != st.integrity_digest)
            digest_mismatch = bool(
                self.enforce_integrity_digest
                and self.expected_client_digest
                and integrity_digest != self.expected_client_digest
            )
            if digest_changed or digest_mismatch or not integrity_digest:
                if not st.tamper_flagged:
                    st.tamper_flagged = True
                    st.tamper_reason = "Phát hiện thay đổi tệp tin phần mềm trong lúc học"
                    self.db.log_violation(
                        self.session_id,
                        st.student_id,
                        st.full_name,
                        "tamper",
                        st.tamper_reason,
                        severity=3,
                    )

            now = time.time()
            delta = max(0.0, min(HEARTBEAT_INTERVAL_SECONDS * 2.5, now - st.last_seen_at))
            st.last_seq = seq
            st.last_seen_at = now
            st.client_ip = client_ip
            st.is_online = True
            st.left_at = None
            st.left_early = False
            st.current_app = current_app[:100]

            # Cấp challenge mới cho chu kỳ tiếp theo
            st.next_challenge = secrets.token_hex(8)

            if self.status == "active":
                st.present_seconds += delta
                if is_violation:
                    st.violation_seconds += delta
                    if not st.current_violation:
                        # Bắt đầu một đợt vi phạm mới
                        st.violation_count += 1
                        st.current_violation_started_at = now
                        self.db.log_violation(
                            self.session_id,
                            st.student_id,
                            st.full_name,
                            violation_category,
                            violation_reason,
                            app_name=current_app,
                            duration_seconds=delta,
                            severity=2,
                        )
                        # Kiểm tra ngưỡng tự động phát loa Mức 3 (nếu giảng viên bật)
                        auto_loud = int(self.profile_cfg.get("auto_loud_alert_after", 0) or 0)
                        if auto_loud > 0 and st.violation_count >= auto_loud:
                            st.pending_commands.append(
                                {
                                    "type": "loud_alert",
                                    "reason": f"Tái phạm lần {st.violation_count}: {violation_reason}",
                                    "issued_at": now,
                                }
                            )
                    st.current_violation = violation_reason
                    st.current_violation_category = violation_category
                else:
                    st.current_violation = ""
                    st.current_violation_category = "ok"
                    st.current_violation_started_at = 0.0
            else:
                # Trong giờ giải lao: không tính vi phạm
                st.current_violation = ""
                st.current_violation_category = "ok"
                st.current_violation_started_at = 0.0

            cmds = list(st.pending_commands)
            st.pending_commands.clear()

            # Kiểm tra Quick Poll đang mở mà sinh viên chưa trả lời
            poll_for_student = None
            if self.active_poll and now < self.active_poll["expires_at"]:
                if sid not in self.active_poll["responses"]:
                    poll_for_student = {
                        "poll_id": self.active_poll["poll_id"],
                        "question": self.active_poll["question"],
                        "options": self.active_poll["options"],
                        "remaining": max(1, int(self.active_poll["expires_at"] - now)),
                    }

            grade = self._compute_student_grade(st, now)
            return True, {
                "ok": True,
                "session_status": self.status,
                "next_challenge": st.next_challenge,
                "profile_cfg": self.profile_cfg,
                "custom_blacklist": self.custom_blacklist,
                "pending_commands": cmds,
                "eyes_on_me_remaining": max(0, int(self.eyes_on_me_until - now)),
                "active_poll": poll_for_student,
                "student_stats": {
                    "presence_pct": round(grade.presence_ratio * 100, 1),
                    "focus_score": grade.focus_score,
                    "grade_10": grade.grade_scale_10,
                    "weighted_10": grade.weighted_10_percent,
                    "evaluation_label": grade.evaluation_label,
                },
            }

    def handle_student_poll_answer(self, body: Dict[str, Any]) -> Tuple[bool, Dict[str, Any]]:
        with self._lock:
            sid = str(body.get("student_id", "")).strip()
            poll_id = str(body.get("poll_id", "")).strip()
            option_idx = int(body.get("option_index", -1))
            sig = str(body.get("signature", ""))

            st = self.students.get(sid)
            if not st or not self.active_poll or self.active_poll["poll_id"] != poll_id:
                return False, {"error": "Câu hỏi nhanh đã đóng hoặc không hợp lệ."}
            if not verify_payload(st.client_secret, [sid, poll_id, str(option_idx)], sig):
                return False, {"error": "Chữ ký không hợp lệ."}
            if not (0 <= option_idx < len(self.active_poll["options"])):
                return False, {"error": "Lựa chọn không hợp lệ."}

            if sid not in self.active_poll["responses"]:
                st.poll_answered += 1
            self.active_poll["responses"][sid] = option_idx
            return True, {"ok": True}

    def handle_student_leave(self, body: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            sid = str(body.get("student_id", "")).strip()
            st = self.students.get(sid)
            if st and self.status == "active":
                now = time.time()
                st.is_online = False
                st.left_at = now
                if not st.excused_exit:
                    st.left_early = True
                    self.db.log_violation(
                        self.session_id,
                        st.student_id,
                        st.full_name,
                        "left_early",
                        "Đóng ứng dụng / Rời lớp trước khi kết thúc tiết học",
                        severity=3,
                    )
            return {"ok": True}

    # ------------------------------------------------------------------
    # WATCHDOG, THỐNG KÊ & XUẤT ĐIỂM CHUYÊN CẦN (10%)
    # ------------------------------------------------------------------

    def _watchdog_loop(self) -> None:
        while not self._watchdog_stop.is_set():
            try:
                now = time.time()
                with self._lock:
                    if self.status == "active":
                        for st in self.students.values():
                            if st.is_online and (now - st.last_seen_at) > HEARTBEAT_TIMEOUT_SECONDS:
                                st.is_online = False
                                st.left_at = now
                                st.current_violation = ""
                                if not st.excused_exit:
                                    st.left_early = True
                                    self.db.log_violation(
                                        self.session_id,
                                        st.student_id,
                                        st.full_name,
                                        "disconnected",
                                        "Mất kết nối > 18s (Nghi ngờ tắt app hoặc lẻn ra ngoài)",
                                        severity=3,
                                    )

                        # Lấy mẫu biểu đồ tập trung mỗi 15 giây
                        if now - self._last_chart_sample_at >= 15.0:
                            self._last_chart_sample_at = now
                            online = [s for s in self.students.values() if s.is_online]
                            focused = [s for s in online if not s.current_violation and not s.tamper_flagged]
                            pct = round((len(focused) / len(online)) * 100) if online else 100
                            self.focus_history.append(
                                {
                                    "time_label": time.strftime("%H:%M:%S", time.localtime(now)),
                                    "focus_pct": pct,
                                    "online_count": len(online),
                                }
                            )
                            if len(self.focus_history) > 60:
                                self.focus_history = self.focus_history[-60:]
                            self._persist_all_students(now)

                    # Phát sóng siêu âm phòng học (nếu giảng viên bật) mỗi chu kỳ xoay mã
                    if self.status in ("active", "break") and self.ultrasonic_enabled:
                        pin, _, slot, _ = generate_dynamic_checkin_code(self.session_secret, now)
                        if slot != self._last_ultrasonic_slot:
                            self._last_ultrasonic_slot = slot
                            wav = encode_pin_to_ultrasonic_wav(pin)
                            play_wav_async(wav, boost_volume=False)
            except Exception:
                pass
            self._watchdog_stop.wait(3.0)

    def _compute_student_grade(self, st: LiveStudentState, now: float):
        teaching_s = self.get_teaching_seconds(now)
        late_min = max(0.0, (st.joined_at - self.started_at) / 60.0) if self.started_at > 0 else 0.0
        return calculate_attendance_grade(
            present_seconds=st.present_seconds,
            total_teaching_seconds=teaching_s,
            violation_seconds=st.violation_seconds,
            violation_count=st.violation_count,
            left_early=st.left_early and not st.excused_exit,
            late_minutes=late_min,
            tamper_flagged=st.tamper_flagged,
            poll_total=self.polls_total,
            poll_answered=st.poll_answered,
        )

    def _persist_all_students(self, now: float) -> None:
        if not self.session_id:
            return
        for st in self.students.values():
            g = self._compute_student_grade(st, now)
            self.db.save_attendance_record(
                session_id=self.session_id,
                student_id=st.student_id,
                full_name=st.full_name,
                device_id=st.device_id,
                device_name=st.device_name,
                client_ip=st.client_ip,
                wifi_bssid=st.wifi_bssid,
                joined_at=st.joined_at,
                last_seen_at=st.last_seen_at,
                left_at=st.left_at,
                present_seconds=st.present_seconds,
                violation_seconds=st.violation_seconds,
                violation_count=st.violation_count,
                left_early=st.left_early and not st.excused_exit,
                tamper_flagged=st.tamper_flagged,
                tamper_reason=st.tamper_reason,
                poll_answered=st.poll_answered,
                grade_scale_10=g.grade_scale_10,
                weighted_10_percent=g.weighted_10_percent,
            )

    def get_public_info(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "app": "ClassGuard",
                "status": self.status,
                "course_name": self.course_name,
                "room_name": self.room_name,
                "lecturer_name": self.lecturer_name,
                "host": self.hub_ip,
                "port": self.port,
            }

    def _build_all_student_snapshots(self, now: float) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        roster = self.db.get_roster()
        roster_map = {r["student_id"]: r for r in roster}

        checked_in: List[Dict[str, Any]] = []
        for sid, st in self.students.items():
            g = self._compute_student_grade(st, now)
            viol_dur = (
                int(now - st.current_violation_started_at)
                if (st.current_violation and st.current_violation_started_at > 0)
                else 0
            )
            if st.tamper_flagged:
                state_code = "tamper"
                status_label = "Nghi ngờ can thiệp"
            elif st.current_violation:
                state_code = "violating"
                status_label = "Đang mất tập trung"
            elif not st.is_online:
                state_code = "disconnected"
                status_label = "Mất kết nối / Về sớm" if st.left_early else "Đã rời phiên"
            else:
                state_code = "focused"
                status_label = "Đang tập trung"

            checked_in.append(
                {
                    "student_id": sid,
                    "full_name": st.full_name,
                    "device_name": st.device_name,
                    "client_ip": st.client_ip,
                    "wifi_ssid": st.wifi_ssid,
                    "bssid_mismatch": st.bssid_mismatch,
                    "vm_warning": st.vm_warning,
                    "state_code": state_code,
                    "status_label": status_label,
                    "is_online": st.is_online,
                    "left_early": st.left_early and not st.excused_exit,
                    "excused_exit": st.excused_exit,
                    "tamper_flagged": st.tamper_flagged,
                    "tamper_reason": st.tamper_reason,
                    "current_violation": st.current_violation,
                    "current_violation_duration": viol_dur,
                    "current_app": st.current_app,
                    "joined_at": st.joined_at,
                    "present_seconds": int(st.present_seconds),
                    "violation_seconds": int(st.violation_seconds),
                    "violation_count": st.violation_count,
                    "presence_ratio": g.presence_ratio,
                    "focus_score": g.focus_score,
                    "grade_scale_10": g.grade_scale_10,
                    "weighted_10_percent": g.weighted_10_percent,
                    "evaluation_label": g.evaluation_label,
                }
            )

        # Sắp xếp ưu tiên: Vi phạm & Can thiệp lên đầu (nhấp nháy đỏ), tiếp đến Mất kết nối, cuối cùng Tập trung
        priority = {"tamper": 0, "violating": 1, "disconnected": 2, "focused": 3}
        checked_in.sort(key=lambda x: (priority.get(x["state_code"], 9), x["student_id"]))

        not_joined: List[Dict[str, Any]] = []
        for r in roster:
            if r["student_id"] not in self.students:
                not_joined.append(
                    {
                        "student_id": r["student_id"],
                        "full_name": r["full_name"],
                        "class_group": r.get("class_group", ""),
                        "bound_device_name": r.get("bound_device_name", ""),
                        "state_code": "absent",
                        "status_label": "Chưa cài / Chưa điểm danh",
                        "joined_at": None,
                        "presence_ratio": 0.0,
                        "left_early": False,
                        "violation_count": 0,
                        "violation_seconds": 0,
                        "focus_score": 0.0,
                        "grade_scale_10": 0.0,
                        "weighted_10_percent": 0.0,
                        "evaluation_label": "Vắng mặt (0đ)",
                    }
                )

        return checked_in, not_joined

    def get_dashboard_state(self) -> Dict[str, Any]:
        with self._lock:
            now = time.time()
            pin, short_sig, _, remaining = generate_dynamic_checkin_code(self.session_secret, now)
            qr_payload = build_qr_payload(self.hub_ip, self.port, pin, short_sig)
            qr_svg = generate_qr_svg(qr_payload, module_px=7, quiet_zone=3)

            checked_in, not_joined = self._build_all_student_snapshots(now)
            counts = {
                "roster_total": len(checked_in) + len(not_joined),
                "checked_in": len(checked_in),
                "focused": sum(1 for s in checked_in if s["state_code"] == "focused"),
                "violating": sum(1 for s in checked_in if s["state_code"] in ("violating", "tamper")),
                "disconnected": sum(1 for s in checked_in if s["state_code"] == "disconnected"),
                "absent": len(not_joined),
            }

            poll_summary = None
            if self.active_poll:
                p = self.active_poll
                tallies = [0] * len(p["options"])
                for idx in p["responses"].values():
                    if 0 <= idx < len(tallies):
                        tallies[idx] += 1
                poll_summary = {
                    "poll_id": p["poll_id"],
                    "question": p["question"],
                    "options": p["options"],
                    "tallies": tallies,
                    "total_responses": len(p["responses"]),
                    "remaining": max(0, int(p["expires_at"] - now)),
                    "active": now < p["expires_at"],
                }

            violations = self.db.get_session_violations(self.session_id, limit=40) if self.session_id else []

            return {
                "hub_ip": self.hub_ip,
                "hub_port": self.port,
                "wifi_ssid": self.lecturer_wifi_ssid,
                "wifi_bssid": self.lecturer_wifi_bssid,
                "session": {
                    "session_id": self.session_id,
                    "course_name": self.course_name,
                    "room_name": self.room_name,
                    "lecturer_name": self.lecturer_name,
                    "status": self.status,
                    "teaching_seconds": int(self.get_teaching_seconds(now)) if self.started_at > 0 else 0,
                    "eyes_on_me_remaining": max(0, int(self.eyes_on_me_until - now)),
                    "ultrasonic_enabled": self.ultrasonic_enabled,
                },
                "checkin": {
                    "pin": pin,
                    "remaining": remaining,
                    "rotation_seconds": QR_ROTATION_SECONDS,
                    "qr_payload": qr_payload,
                    "qr_svg": qr_svg,
                },
                "profile_cfg": self.profile_cfg,
                "custom_blacklist": self.custom_blacklist,
                "profiles": {k: profile_to_dict(v) for k, v in CLASS_PROFILES.items()},
                "counts": counts,
                "students": checked_in,
                "not_joined": not_joined,
                "violations": violations,
                "focus_history": self.focus_history,
                "poll": poll_summary,
            }

    def export_attendance_csv(self) -> Tuple[bytes, str]:
        with self._lock:
            now = time.time()
            checked_in, not_joined = self._build_all_student_snapshots(now)
            all_rows = checked_in + not_joined
            meta = {
                "course_name": self.course_name,
                "room_name": self.room_name,
                "lecturer_name": self.lecturer_name,
                "profile_name": self.profile_cfg.get("name", ""),
            }
            csv_bytes = self.db.export_session_csv(meta, all_rows)
            norm = self.course_name.replace("đ", "d").replace("Đ", "D")
            norm = unicodedata.normalize("NFKD", norm).encode("ascii", "ignore").decode("ascii")
            safe_course = "".join(ch if ch.isalnum() else "_" for ch in norm).strip("_")[:30] or "LopHoc"
            date_tag = time.strftime("%Y%m%d_%H%M")
            return csv_bytes, f"ClassGuard_ChuyenCan10pct_{safe_course}_{date_tag}.csv"
