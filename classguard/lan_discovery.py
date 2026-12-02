"""
ClassGuard — Tự động phát hiện phòng học trên mạng Wi-Fi/LAN trường (Zero-Config).
Giúp giảng viên và sinh viên không cần kiến thức CNTT:
- Giảng viên chỉ cần bấm "Bắt đầu tiết học" -> tự phát tín hiệu phòng học trên Wi-Fi lớp.
- Sinh viên mở app -> tự hiện danh sách phòng học đang mở, bấm chọn là xong (không cần gõ IP).
- Đồng thời đọc thông tin Wi-Fi SSID & Access Point BSSID (trên Windows qua `netsh wlan`)
  để hỗ trợ xác thực sinh viên đang ở cùng mạng trường & cùng khu vực phòng học.
"""

from __future__ import annotations

import ipaddress
import json
import platform
import re
import socket
import subprocess
import threading
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

from .protocol import DISCOVERY_MAGIC, DISCOVERY_UDP_PORT


def get_local_lan_ip() -> str:
    """Tìm địa chỉ IPv4 mạng LAN/Wi-Fi thực tế của máy tính."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.settimeout(0.5)
            # Không gửi gói tin thực ra ngoài; chỉ nhờ OS chọn interface mặc định
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            if ip and not ip.startswith("127."):
                return ip
    except Exception:
        pass
    try:
        ip = socket.gethostbyname(socket.gethostname())
        if ip:
            return ip
    except Exception:
        pass
    return "127.0.0.1"


def same_subnet_24(ip_a: str, ip_b: str) -> bool:
    """Kiểm tra 2 máy có cùng dải mạng LAN/Wi-Fi (/24) hoặc loopback cục bộ không."""
    if not ip_a or not ip_b:
        return False
    if ip_a == ip_b or ip_a.startswith("127.") or ip_b.startswith("127."):
        return True
    try:
        net_a = ipaddress.ip_network(f"{ip_a}/24", strict=False)
        addr_b = ipaddress.ip_address(ip_b)
        return addr_b in net_a
    except Exception:
        return False


def get_wifi_info() -> Tuple[str, str]:
    """
    Lấy (SSID, BSSID) của mạng Wi-Fi đang kết nối.
    - Trên Windows: dùng lệnh chuẩn `netsh wlan show interfaces` (không hiện cửa sổ đen).
    - BSSID là địa chỉ MAC của bộ phát Wi-Fi trong phòng học -> rất hữu ích để phát hiện
      sinh viên ngồi ở tòa nhà khác dù chung Wi-Fi trường!
    """
    sys_name = platform.system()
    if sys_name == "Windows":
        try:
            out = subprocess.check_output(
                ["netsh", "wlan", "show", "interfaces"],
                text=True,
                encoding="utf-8",
                errors="ignore",
                timeout=3,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            ssid = ""
            bssid = ""
            for line in out.splitlines():
                m_ssid = re.match(r"^\s*SSID\s*:\s*(.+)$", line)
                if m_ssid and not ssid:
                    ssid = m_ssid.group(1).strip()
                m_bssid = re.match(r"^\s*BSSID\s*:\s*([0-9a-fA-F:\-]+)", line)
                if m_bssid and not bssid:
                    bssid = m_bssid.group(1).strip().lower()
            return ssid, bssid
        except Exception:
            return "", ""

    if sys_name == "Darwin":
        try:
            out = subprocess.check_output(
                ["networksetup", "-getairportnetwork", "en0"],
                text=True,
                timeout=2,
            )
            if ":" in out:
                return out.split(":", 1)[1].strip(), ""
        except Exception:
            return "", ""

    return "", ""


class ClassroomBroadcaster:
    """Phát tín hiệu UDP Broadcast từ máy Giảng viên để máy Sinh viên tự tìm thấy."""

    def __init__(self, payload_provider: Callable[[], Optional[Dict[str, Any]]], interval: float = 2.0):
        self._payload_provider = payload_provider
        self._interval = interval
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def _run(self) -> None:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            sock.settimeout(1.0)
            while not self._stop.is_set():
                try:
                    info = self._payload_provider()
                    if info:
                        packet = dict(info)
                        packet["magic"] = DISCOVERY_MAGIC
                        data = json.dumps(packet, ensure_ascii=False).encode("utf-8")
                        # Gửi cả broadcast LAN lẫn loopback (để test 1 máy mượt mà)
                        try:
                            sock.sendto(data, ("255.255.255.255", DISCOVERY_UDP_PORT))
                        except OSError:
                            pass
                        try:
                            sock.sendto(data, ("127.0.0.1", DISCOVERY_UDP_PORT))
                        except OSError:
                            pass
                except Exception:
                    pass
                self._stop.wait(self._interval)
        finally:
            sock.close()


class ClassroomDiscoverer:
    """Lắng nghe tín hiệu phòng học trên mạng Wi-Fi/LAN dành cho ứng dụng Sinh viên."""

    def __init__(self, on_update: Optional[Callable[[List[Dict[str, Any]]], None]] = None):
        self._on_update = on_update
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._rooms: Dict[str, Dict[str, Any]] = {}
        self._thread: Optional[threading.Thread] = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def get_rooms(self) -> List[Dict[str, Any]]:
        now = time.time()
        with self._lock:
            stale = [k for k, v in self._rooms.items() if now - v.get("_seen_at", 0) > 8.0]
            for k in stale:
                del self._rooms[k]
            return [dict(v) for v in self._rooms.values()]

    def _run(self) -> None:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            if hasattr(socket, "SO_REUSEPORT"):
                try:
                    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
                except OSError:
                    pass
            sock.bind(("", DISCOVERY_UDP_PORT))
            sock.settimeout(1.0)
            while not self._stop.is_set():
                try:
                    raw, addr = sock.recvfrom(4096)
                    msg = json.loads(raw.decode("utf-8"))
                    if msg.get("magic") != DISCOVERY_MAGIC:
                        continue
                    host = msg.get("host") or addr[0]
                    port = int(msg.get("port", 8765))
                    key = f"{host}:{port}"
                    msg["host"] = host
                    msg["port"] = port
                    msg["_seen_at"] = time.time()
                    with self._lock:
                        self._rooms[key] = msg
                    if self._on_update:
                        self._on_update(self.get_rooms())
                except socket.timeout:
                    continue
                except Exception:
                    continue
        except OSError:
            # Nếu cổng UDP đang bị tiến trình khác chiếm trên cùng máy test
            pass
        finally:
            sock.close()
