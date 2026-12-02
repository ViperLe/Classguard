"""
ClassGuard — Cơ sở dữ liệu SQLite cục bộ (Local-First) cho Giảng viên.
- Lưu trữ hoàn toàn trên máy giảng viên (miễn phí 100%, không cần thuê server ngoài).
- Lưu danh sách lớp (Roster), Device Binding (1 MSSV -> 1 thiết bị), lịch sử tiết học,
  nhật ký vi phạm, và xuất bảng điểm chuyên cần (10%) định dạng CSV chuẩn UTF-8 BOM
  để mở trực tiếp bằng Microsoft Excel tiếng Việt không bị lỗi font.
"""

from __future__ import annotations

import csv
import io
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .protocol import calculate_attendance_grade


class ClassroomDatabase:
    def __init__(self, db_path: Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        with self._lock:
            cur = self._conn.cursor()
            cur.executescript(
                """
                CREATE TABLE IF NOT EXISTS roster (
                    student_id TEXT PRIMARY KEY,
                    full_name TEXT NOT NULL,
                    class_group TEXT DEFAULT '',
                    bound_device_id TEXT DEFAULT '',
                    bound_device_name TEXT DEFAULT '',
                    added_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS sessions (
                    session_id TEXT PRIMARY KEY,
                    course_name TEXT NOT NULL,
                    room_name TEXT NOT NULL,
                    lecturer_name TEXT NOT NULL,
                    profile_id TEXT NOT NULL,
                    started_at REAL NOT NULL,
                    ended_at REAL DEFAULT NULL,
                    total_break_seconds REAL DEFAULT 0,
                    status TEXT NOT NULL DEFAULT 'active'
                );

                CREATE TABLE IF NOT EXISTS session_attendance (
                    session_id TEXT NOT NULL,
                    student_id TEXT NOT NULL,
                    full_name TEXT NOT NULL,
                    device_id TEXT NOT NULL,
                    device_name TEXT DEFAULT '',
                    client_ip TEXT DEFAULT '',
                    wifi_bssid TEXT DEFAULT '',
                    joined_at REAL NOT NULL,
                    last_seen_at REAL NOT NULL,
                    left_at REAL DEFAULT NULL,
                    present_seconds REAL DEFAULT 0,
                    violation_seconds REAL DEFAULT 0,
                    violation_count INTEGER DEFAULT 0,
                    left_early INTEGER DEFAULT 0,
                    tamper_flagged INTEGER DEFAULT 0,
                    tamper_reason TEXT DEFAULT '',
                    poll_answered INTEGER DEFAULT 0,
                    grade_scale_10 REAL DEFAULT 0,
                    weighted_10_percent REAL DEFAULT 0,
                    PRIMARY KEY (session_id, student_id)
                );

                CREATE TABLE IF NOT EXISTS violations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    student_id TEXT NOT NULL,
                    full_name TEXT NOT NULL,
                    category TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    app_name TEXT DEFAULT '',
                    duration_seconds REAL DEFAULT 0,
                    severity INTEGER DEFAULT 2,
                    created_at REAL NOT NULL
                );
                """
            )
            self._conn.commit()

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    # ------------------------------------------------------------------
    # DANH SÁCH LỚP (ROSTER) & DEVICE BINDING
    # ------------------------------------------------------------------

    def upsert_roster_students(self, students: List[Tuple[str, str, str]]) -> int:
        """Thêm hoặc cập nhật danh sách sinh viên [(student_id, full_name, class_group), ...]."""
        now = time.time()
        count = 0
        with self._lock:
            cur = self._conn.cursor()
            for sid, name, grp in students:
                sid_c = sid.strip()
                name_c = name.strip()
                if not sid_c or not name_c:
                    continue
                cur.execute(
                    """
                    INSERT INTO roster (student_id, full_name, class_group, added_at)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT(student_id) DO UPDATE SET
                        full_name = excluded.full_name,
                        class_group = CASE
                            WHEN excluded.class_group != '' THEN excluded.class_group
                            ELSE roster.class_group
                        END
                    """,
                    (sid_c, name_c, grp.strip(), now),
                )
                count += 1
            self._conn.commit()
        return count

    def get_roster(self) -> List[Dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM roster ORDER BY student_id ASC"
            ).fetchall()
            return [dict(r) for r in rows]

    def delete_roster_student(self, student_id: str) -> None:
        with self._lock:
            self._conn.execute("DELETE FROM roster WHERE student_id = ?", (student_id.strip(),))
            self._conn.commit()

    def reset_device_binding(self, student_id: str) -> None:
        """Giảng viên mở khóa đổi thiết bị khi sinh viên đổi máy tính hợp lệ."""
        with self._lock:
            self._conn.execute(
                "UPDATE roster SET bound_device_id = '', bound_device_name = '' WHERE student_id = ?",
                (student_id.strip(),),
            )
            self._conn.commit()

    def check_and_bind_device(
        self, student_id: str, full_name: str, device_id: str, device_name: str
    ) -> Tuple[bool, str]:
        """
        Kiểm tra Device Binding:
        - Nếu MSSV chưa gắn thiết bị -> tự động gắn thiết bị này.
        - Nếu MSSV đã gắn thiết bị khác -> từ chối và báo giảng viên (chống điểm danh hộ).
        - Nếu thiết bị này đang gắn với MSSV khác -> từ chối (chống dùng 1 máy điểm danh cho 2 bạn).
        """
        sid = student_id.strip()
        dev = device_id.strip()
        now = time.time()

        with self._lock:
            cur = self._conn.cursor()

            # Kiểm tra thiết bị này đã gắn cho sinh viên khác chưa
            other = cur.execute(
                "SELECT student_id, full_name FROM roster WHERE bound_device_id = ? AND student_id != ?",
                (dev, sid),
            ).fetchone()
            if other:
                return (
                    False,
                    f"Thiết bị này đã được gắn với sinh viên {other['full_name']} ({other['student_id']}). Không thể điểm danh hộ!",
                )

            row = cur.execute(
                "SELECT bound_device_id, bound_device_name FROM roster WHERE student_id = ?",
                (sid,),
            ).fetchone()

            if row is None:
                # Tự động thêm vào roster nếu giảng viên chưa nạp danh sách trước
                cur.execute(
                    """
                    INSERT INTO roster (student_id, full_name, class_group, bound_device_id, bound_device_name, added_at)
                    VALUES (?, ?, '', ?, ?, ?)
                    """,
                    (sid, full_name.strip(), dev, device_name, now),
                )
                self._conn.commit()
                return True, "Đã điểm danh & liên kết thiết bị"

            bound = row["bound_device_id"] or ""
            if not bound:
                cur.execute(
                    "UPDATE roster SET bound_device_id = ?, bound_device_name = ? WHERE student_id = ?",
                    (dev, device_name, sid),
                )
                self._conn.commit()
                return True, "Đã liên kết thiết bị lần đầu"

            if bound != dev:
                return (
                    False,
                    f"MSSV {sid} đã đăng ký trên máy khác ({row['bound_device_name']}). "
                    f"Nếu đổi máy, hãy nhờ giảng viên bấm 'Mở khóa thiết bị'.",
                )

            return True, "Hợp lệ"

    # ------------------------------------------------------------------
    # PHIÊN HỌC (SESSIONS), ĐIỂM DANH & NHẬT KÝ VI PHẠM
    # ------------------------------------------------------------------

    def create_session(
        self,
        session_id: str,
        course_name: str,
        room_name: str,
        lecturer_name: str,
        profile_id: str,
        started_at: float,
    ) -> None:
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO sessions (session_id, course_name, room_name, lecturer_name, profile_id, started_at, status)
                VALUES (?, ?, ?, ?, ?, ?, 'active')
                """,
                (session_id, course_name, room_name, lecturer_name, profile_id, started_at),
            )
            self._conn.commit()

    def finish_session(self, session_id: str, ended_at: float, total_break_seconds: float) -> None:
        with self._lock:
            self._conn.execute(
                """
                UPDATE sessions
                SET ended_at = ?, total_break_seconds = ?, status = 'ended'
                WHERE session_id = ?
                """,
                (ended_at, total_break_seconds, session_id),
            )
            self._conn.commit()

    def save_attendance_record(
        self,
        session_id: str,
        student_id: str,
        full_name: str,
        device_id: str,
        device_name: str,
        client_ip: str,
        wifi_bssid: str,
        joined_at: float,
        last_seen_at: float,
        left_at: Optional[float],
        present_seconds: float,
        violation_seconds: float,
        violation_count: int,
        left_early: bool,
        tamper_flagged: bool,
        tamper_reason: str,
        poll_answered: int,
        grade_scale_10: float,
        weighted_10_percent: float,
    ) -> None:
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO session_attendance (
                    session_id, student_id, full_name, device_id, device_name,
                    client_ip, wifi_bssid, joined_at, last_seen_at, left_at,
                    present_seconds, violation_seconds, violation_count,
                    left_early, tamper_flagged, tamper_reason, poll_answered,
                    grade_scale_10, weighted_10_percent
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(session_id, student_id) DO UPDATE SET
                    full_name = excluded.full_name,
                    last_seen_at = excluded.last_seen_at,
                    left_at = excluded.left_at,
                    present_seconds = excluded.present_seconds,
                    violation_seconds = excluded.violation_seconds,
                    violation_count = excluded.violation_count,
                    left_early = excluded.left_early,
                    tamper_flagged = excluded.tamper_flagged,
                    tamper_reason = excluded.tamper_reason,
                    poll_answered = excluded.poll_answered,
                    grade_scale_10 = excluded.grade_scale_10,
                    weighted_10_percent = excluded.weighted_10_percent
                """,
                (
                    session_id,
                    student_id,
                    full_name,
                    device_id,
                    device_name,
                    client_ip,
                    wifi_bssid,
                    joined_at,
                    last_seen_at,
                    left_at,
                    present_seconds,
                    violation_seconds,
                    violation_count,
                    1 if left_early else 0,
                    1 if tamper_flagged else 0,
                    tamper_reason,
                    poll_answered,
                    grade_scale_10,
                    weighted_10_percent,
                ),
            )
            self._conn.commit()

    def log_violation(
        self,
        session_id: str,
        student_id: str,
        full_name: str,
        category: str,
        reason: str,
        app_name: str = "",
        duration_seconds: float = 0.0,
        severity: int = 2,
    ) -> None:
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO violations (
                    session_id, student_id, full_name, category, reason,
                    app_name, duration_seconds, severity, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    session_id,
                    student_id,
                    full_name,
                    category,
                    reason,
                    app_name,
                    duration_seconds,
                    severity,
                    time.time(),
                ),
            )
            self._conn.commit()

    def get_session_violations(self, session_id: str, limit: int = 100) -> List[Dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT * FROM violations
                WHERE session_id = ?
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (session_id, limit),
            ).fetchall()
            return [dict(r) for r in rows]

    def export_session_csv(
        self,
        session_meta: Dict[str, Any],
        student_snapshots: List[Dict[str, Any]],
    ) -> bytes:
        """
        Xuất bảng điểm danh & điểm chuyên cần (10% học phần) sang CSV UTF-8 BOM
        để giảng viên mở trực tiếp trong Microsoft Excel không lỗi dấu tiếng Việt.
        """
        buf = io.StringIO()
        writer = csv.writer(buf)

        writer.writerow(["BẢNG ĐIỂM DANH & CHUYÊN CẦN LỚP HỌC (CLASSGUARD)"])
        writer.writerow(["Môn học:", session_meta.get("course_name", ""), "Phòng:", session_meta.get("room_name", "")])
        writer.writerow(["Giảng viên:", session_meta.get("lecturer_name", ""), "Chế độ:", session_meta.get("profile_name", "")])
        writer.writerow([])
        writer.writerow(
            [
                "STT",
                "MSSV",
                "Họ và tên",
                "Trạng thái",
                "Giờ vào lớp",
                "Tỷ lệ hiện diện (%)",
                "Lẻn về sớm",
                "Số lần vi phạm",
                "Thời gian mất tập trung (giây)",
                "Điểm tập trung (/100)",
                "Điểm chuyên cần (/10)",
                "Điểm quy đổi 10% môn học (/1.0)",
                "Nhận xét",
            ]
        )

        for idx, s in enumerate(student_snapshots, start=1):
            joined_str = (
                time.strftime("%H:%M:%S", time.localtime(s["joined_at"]))
                if s.get("joined_at")
                else "Chưa điểm danh"
            )
            writer.writerow(
                [
                    idx,
                    s.get("student_id", ""),
                    s.get("full_name", ""),
                    s.get("status_label", ""),
                    joined_str,
                    f"{round(s.get('presence_ratio', 0.0) * 100, 1)}%",
                    "CÓ" if s.get("left_early") else "Không",
                    s.get("violation_count", 0),
                    int(s.get("violation_seconds", 0)),
                    s.get("focus_score", 0.0),
                    s.get("grade_scale_10", 0.0),
                    s.get("weighted_10_percent", 0.0),
                    s.get("evaluation_label", ""),
                ]
            )

        # UTF-8 with BOM để Excel Windows mở tiếng Việt hoàn hảo
        return ("\ufeff" + buf.getvalue()).encode("utf-8")
