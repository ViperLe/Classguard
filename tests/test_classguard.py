"""Bộ kiểm thử tự động toàn diện cho ClassGuard (Core + Security + End-to-End)."""

from __future__ import annotations

import ast
import json
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

# Thêm thư mục gốc dự án vào sys.path
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from classguard.audio_beacon import (
    build_alert_siren_wav,
    build_soft_chime_wav,
    decode_ultrasonic_wav_pin,
    encode_pin_to_ultrasonic_wav,
)
from classguard.integrity import (
    ACADEMIC_INTEGRITY_POLICY_NOTICE,
    compute_client_integrity_digest,
    sign_payload,
    verify_payload,
)
from classguard.lecturer_server import ClassroomHub
from classguard.protocol import (
    CLASS_PROFILES,
    build_qr_payload,
    calculate_attendance_grade,
    classify_activity,
    generate_dynamic_checkin_code,
    parse_qr_payload,
    profile_to_dict,
    verify_dynamic_checkin_code,
)
from classguard.qrcode_pure import generate_qr_matrix, generate_qr_svg, rs_encode_block
from classguard.student_client import StudentClient
from classguard.win_monitor import ActivityMonitor


class TestClassGuardUnit(unittest.TestCase):
    def test_tkinter_fonts_are_strictly_integers(self) -> None:
        """Đảm bảo mọi cỡ chữ font Tkinter đều là số nguyên (tránh TclError trên Windows)."""
        for fname in ("lecturer_app.py", "student_app.py"):
            src = (ROOT / "classguard" / fname).read_text(encoding="utf-8")
            tree = ast.parse(src, filename=fname)
            for node in ast.walk(tree):
                if isinstance(node, ast.Tuple) and len(node.elts) >= 2:
                    first = node.elts[0]
                    second = node.elts[1]
                    if isinstance(first, ast.Constant) and first.value == "Segoe UI":
                        self.assertIsInstance(
                            second,
                            ast.Constant,
                            f"{fname}:{node.lineno} cỡ chữ font phải là hằng số nguyên",
                        )
                        self.assertIsInstance(
                            second.value,
                            int,
                            f"{fname}:{node.lineno} cỡ chữ font không được là float: {second.value!r}",
                        )

    def test_academic_integrity_notice_embedded(self) -> None:
        self.assertIn("Claude", ACADEMIC_INTEGRITY_POLICY_NOTICE)
        self.assertIn("ChatGPT", ACADEMIC_INTEGRITY_POLICY_NOTICE)
        self.assertIn("Antigravity", ACADEMIC_INTEGRITY_POLICY_NOTICE)
        self.assertIn("Grok", ACADEMIC_INTEGRITY_POLICY_NOTICE)
        digest, files = compute_client_integrity_digest()
        self.assertEqual(len(digest), 32)
        self.assertIn("win_monitor.py", files)
        self.assertIn("student_client.py", files)

    def test_qrcode_pure_generation(self) -> None:
        payload = build_qr_payload("192.168.1.25", 8765, "482913", "abcdef123456")
        matrix = generate_qr_matrix(payload)
        n = len(matrix)
        self.assertGreaterEqual(n, 29)  # V3+ cho ~42 bytes
        # Kiểm tra 3 Finder Patterns góc trên-trái, trên-phải, dưới-trái (7x7 viền đen)
        for top, left in ((0, 0), (0, n - 7), (n - 7, 0)):
            for i in range(7):
                self.assertTrue(matrix[top][left + i])
                self.assertTrue(matrix[top + 6][left + i])
                self.assertTrue(matrix[top + i][left])
                self.assertTrue(matrix[top + i][left + 6])
        svg = generate_qr_svg(payload)
        self.assertTrue(svg.startswith("<svg "))
        self.assertIn("<rect ", svg)
        # Kiểm tra Reed-Solomon trả đúng số byte EC
        ec = rs_encode_block([16, 32, 12, 86, 97, 128, 236, 17], 10)
        self.assertEqual(len(ec), 10)

    def test_ultrasonic_beacon_and_siren_wav(self) -> None:
        for pin in ("482913", "005199", "999999", "000000"):
            wav = encode_pin_to_ultrasonic_wav(pin)
            self.assertEqual(wav[:4], b"RIFF")
            self.assertEqual(wav[8:12], b"WAVE")
            decoded = decode_ultrasonic_wav_pin(wav)
            self.assertEqual(decoded, pin)

        siren = build_alert_siren_wav(0.5)
        chime = build_soft_chime_wav()
        self.assertEqual(siren[:4], b"RIFF")
        self.assertEqual(chime[:4], b"RIFF")

    def test_dynamic_pin_rotation_and_qr_parsing(self) -> None:
        secret = "test_secret_key_12345"
        t0 = 1_700_000_000.0
        pin, sig, slot, rem = generate_dynamic_checkin_code(secret, now_ts=t0)
        self.assertEqual(len(pin), 6)
        self.assertTrue(verify_dynamic_checkin_code(secret, pin, now_ts=t0))
        # Vẫn hợp lệ trong 1 chu kỳ ân hạn (8s sau)
        self.assertTrue(verify_dynamic_checkin_code(secret, pin, now_ts=t0 + 8.0))
        # Hết hạn sau 2 chu kỳ (16s sau) -> chống gửi ảnh qua Zalo
        self.assertFalse(verify_dynamic_checkin_code(secret, pin, now_ts=t0 + 16.5))
        self.assertFalse(verify_dynamic_checkin_code(secret, "000000", now_ts=t0))

        qr = build_qr_payload("10.0.0.5", 8765, pin, sig)
        parsed = parse_qr_payload(qr)
        self.assertEqual(parsed, {"host": "10.0.0.5", "port": "8765", "pin": pin})

    def test_activity_rules_and_no_tab_switching(self) -> None:
        lecture_cfg = profile_to_dict(CLASS_PROFILES["lecture"])
        exam_cfg = profile_to_dict(CLASS_PROFILES["exam"])

        # Mạng xã hội -> vi phạm
        viol, cat, reason = classify_activity("chrome.exe", "TikTok - Make Your Day - Google Chrome", lecture_cfg)
        self.assertTrue(viol)
        self.assertEqual(cat, "social_media")
        self.assertIn("Tiktok", reason)

        # Công cụ AI: được phép khi nghe giảng, CẤM khi kiểm tra
        viol_lec, _, _ = classify_activity("chrome.exe", "ChatGPT - Google Chrome", lecture_cfg)
        viol_exam, cat_exam, _ = classify_activity("chrome.exe", "ChatGPT - Google Chrome", exam_cfg)
        self.assertFalse(viol_lec)
        self.assertTrue(viol_exam)
        self.assertEqual(cat_exam, "ai_tool")

        # Gõ phím liên tục 5 phút:
        # 1) Trong Word/VS Code -> KHÔNG báo nhầm
        mon = ActivityMonitor()
        mon.set_simulation("WINWORD.EXE", "Ghi chu bai giang.docx - Word", idle_seconds=0, continuous_typing_seconds=360)
        snap_word = mon.sample(lecture_cfg)
        self.assertFalse(snap_word.is_violation)

        # 2) Ngoài ứng dụng học tập -> BÁO VI PHẠM
        mon.set_simulation("chrome.exe", "Trang web ngau nhien - Google Chrome", idle_seconds=0, continuous_typing_seconds=320)
        snap_other = mon.sample(lecture_cfg)
        self.assertTrue(snap_other.is_violation)
        self.assertEqual(snap_other.violation_category, "continuous_typing")

        # AFK 15 phút -> BÁO VI PHẠM
        mon.set_simulation("POWERPNT.EXE", "Slide bai 1.pptx", idle_seconds=950, continuous_typing_seconds=0)
        snap_afk = mon.sample(lecture_cfg)
        self.assertTrue(snap_afk.is_violation)
        self.assertEqual(snap_afk.violation_category, "afk")

    def test_attendance_grade_10_percent_formula(self) -> None:
        # 1. Ở lớp đủ 100%, tập trung hoàn toàn -> 10.0/10 (1.0/1.0 điểm 10%)
        g_perfect = calculate_attendance_grade(
            present_seconds=2700,
            total_teaching_seconds=2700,
            violation_seconds=0,
            violation_count=0,
            left_early=False,
        )
        self.assertEqual(g_perfect.grade_scale_10, 10.0)
        self.assertEqual(g_perfect.weighted_10_percent, 1.0)

        # 2. Lẻn về sớm -> bị phạt nặng <= 5.0/10
        g_early = calculate_attendance_grade(
            present_seconds=2200,
            total_teaching_seconds=2700,
            violation_seconds=0,
            violation_count=0,
            left_early=True,
        )
        self.assertLessEqual(g_early.grade_scale_10, 5.0)
        self.assertTrue(g_early.left_early)

        # 3. Nghi ngờ bẻ khóa/can thiệp -> 0 điểm
        g_tamper = calculate_attendance_grade(
            present_seconds=2700,
            total_teaching_seconds=2700,
            violation_seconds=0,
            violation_count=0,
            tamper_flagged=True,
        )
        self.assertEqual(g_tamper.grade_scale_10, 0.0)


class TestClassGuardEndToEnd(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp.name) / "test_hub.db"
        self.hub = ClassroomHub(
            db_path=self.db_path,
            port=0,  # Tự chọn cổng trống
            enforce_integrity_digest=True,
            enable_broadcaster=False,
        )
        _, self.port = self.hub.start_server()
        self.host = "127.0.0.1"

    def tearDown(self) -> None:
        self.hub.stop_server()
        self._tmp.cleanup()

    def _get(self, path: str) -> bytes:
        with urllib.request.urlopen(f"http://{self.host}:{self.port}{path}", timeout=5) as r:
            return r.read()

    def test_full_classroom_lifecycle_and_anti_bypass(self) -> None:
        # 1. Nạp danh sách lớp 3 sinh viên
        res_imp = self.hub.import_roster_text(
            "21110001, Nguyễn Văn An\n21110002, Trần Thị Bình\n21110003, Lê Hoàng Cường"
        )
        self.assertEqual(res_imp["imported"], 3)

        # 2. Mở tiết học và kiểm tra trang Dashboard HTML tải bình thường
        self.hub.start_session("Lập trình Python", "Phòng A203", "TS. Nguyễn Minh Tuấn", "lecture")
        html = self._get("/").decode("utf-8")
        self.assertIn("ClassGuard", html)
        self.assertIn("flashRed", html)

        # Lấy mã PIN 6 số đang xoay trên máy giảng viên
        dash0 = self.hub.get_dashboard_state()
        self.assertEqual(dash0["counts"]["absent"], 3)
        pin = dash0["checkin"]["pin"]

        # 3. Sinh viên 1 điểm danh hợp lệ
        mon1 = ActivityMonitor()
        mon1.set_simulation("POWERPNT.EXE", "Bai giang tuan 1.pptx")
        c1 = StudentClient(monitor=mon1)
        c1.device_id = "DEV_STUDENT_001"
        ok, msg = c1.checkin(self.host, self.port, "21110001", "Nguyễn Văn An", pin)
        self.assertTrue(ok, msg)

        # 4. Chống điểm danh hộ (dùng cùng máy DEV_STUDENT_001 để điểm danh cho 21110002 -> PHẢI TỪ CHỐI)
        c_proxy = StudentClient(monitor=mon1)
        c_proxy.device_id = "DEV_STUDENT_001"
        ok_proxy, err_proxy = c_proxy.checkin(self.host, self.port, "21110002", "Trần Thị Bình", pin)
        self.assertFalse(ok_proxy)
        self.assertIn("điểm danh hộ", err_proxy.lower())

        # 5. Sinh viên 1 gửi heartbeat tập trung -> trạng thái focused
        ok_hb1, hb1 = c1.send_one_heartbeat()
        self.assertTrue(ok_hb1)
        self.assertEqual(hb1["session_status"], "active")

        # 6. Sinh viên 1 lén mở TikTok -> Dashboard lập tức báo đỏ Mức 2!
        mon1.set_simulation("chrome.exe", "TikTok - Make Your Day - Google Chrome")
        ok_hb2, _ = c1.send_one_heartbeat()
        self.assertTrue(ok_hb2)
        dash1 = self.hub.get_dashboard_state()
        self.assertEqual(dash1["counts"]["violating"], 1)
        self.assertEqual(dash1["students"][0]["student_id"], "21110001")
        self.assertEqual(dash1["students"][0]["state_code"], "violating")
        self.assertIn("Tiktok", dash1["students"][0]["current_violation"])

        # 7. Giảng viên bấm "Hú loa cảnh báo" (Mức 3) -> lệnh được đẩy về máy sinh viên
        self.hub.student_action("21110001", "loud_alert")
        ok_hb3, hb3 = c1.send_one_heartbeat()
        self.assertTrue(ok_hb3)
        self.assertEqual(len(hb3["pending_commands"]), 1)
        self.assertEqual(hb3["pending_commands"][0]["type"], "loud_alert")

        # 8. Giảng viên gửi Câu hỏi nhanh 30s -> Sinh viên trả lời thành công
        self.hub.launch_poll("Bạn có theo kịp bài không?", ["Có", "Cần chậm lại"], 30)
        mon1.set_simulation("POWERPNT.EXE", "Bai giang tuan 1.pptx")
        ok_hb4, hb4 = c1.send_one_heartbeat()
        self.assertTrue(ok_hb4)
        self.assertIsNotNone(hb4["active_poll"])
        ok_poll, _ = c1.submit_poll_answer(hb4["active_poll"]["poll_id"], 0)
        self.assertTrue(ok_poll)
        self.assertEqual(self.hub.get_dashboard_state()["poll"]["total_responses"], 1)

        # 9. Bật Giờ giải lao -> tạm dừng giám sát
        self.hub.toggle_break()
        mon1.set_simulation("chrome.exe", "Facebook - Google Chrome")
        ok_brk, hb_brk = c1.send_one_heartbeat()
        self.assertTrue(ok_brk)
        self.assertEqual(hb_brk["session_status"], "break")
        self.assertEqual(self.hub.get_dashboard_state()["counts"]["violating"], 0)
        self.hub.toggle_break()  # Tiếp tục tiết học

        # 10. Kiểm tra Sinh viên 2 trên máy riêng: vào lớp rồi lẻn thoát sớm -> bị đánh dấu left_early
        mon2 = ActivityMonitor()
        mon2.set_simulation("WINWORD.EXE", "Notes.docx")
        c2 = StudentClient(monitor=mon2)
        c2.device_id = "DEV_STUDENT_002"
        pin_now = self.hub.get_dashboard_state()["checkin"]["pin"]
        ok2, _ = c2.checkin(self.host, self.port, "21110002", "Trần Thị Bình", pin_now)
        self.assertTrue(ok2)
        c2.send_one_heartbeat()
        c2.leave_session()
        st2 = next(s for s in self.hub.get_dashboard_state()["students"] if s["student_id"] == "21110002")
        self.assertTrue(st2["left_early"])

        # 11. Chống giả mạo Heartbeat / Replay Attack: gửi chữ ký sai -> bị chặn 401 & gắn cờ Tamper!
        req = urllib.request.Request(
            f"http://{self.host}:{self.port}/api/student/heartbeat",
            data=json.dumps(
                {
                    "student_id": "21110001",
                    "device_id": "DEV_STUDENT_001",
                    "seq": 999,
                    "challenge": "FAKE_CHALLENGE",
                    "integrity_digest": "TAMPERED_HASH",
                    "is_violation": False,
                    "violation_reason": "",
                    "signature": "0000fake",
                }
            ).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(req, timeout=5)
        self.assertEqual(ctx.exception.code, 401)
        st1_after = next(s for s in self.hub.get_dashboard_state()["students"] if s["student_id"] == "21110001")
        self.assertTrue(st1_after["tamper_flagged"])
        self.assertEqual(st1_after["grade_scale_10"], 0.0)

        # 12. Kết thúc tiết học -> Heartbeat báo sinh viên tắt giám sát & Xuất file Excel CSV UTF-8 BOM
        self.hub.end_session()
        ok_end, hb_end = c1.send_one_heartbeat()
        self.assertTrue(ok_end)
        self.assertEqual(hb_end["session_status"], "ended")

        csv_bytes = self._get("/api/lecturer/export_csv")
        self.assertTrue(csv_bytes.startswith(b"\xef\xbb\xbf"))  # UTF-8 BOM chuẩn Excel
        csv_text = csv_bytes.decode("utf-8-sig")
        self.assertIn("Nguyễn Văn An", csv_text)
        self.assertIn("Trần Thị Bình", csv_text)
        self.assertIn("Lê Hoàng Cường", csv_text)
        self.assertIn("Điểm quy đổi 10% môn học", csv_text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
