"""
ClassGuard — Hệ thống âm thanh thuần Python (0 thư viện ngoài):
1. Cảnh báo âm thanh lớn (Mức 3 / Giảng viên kích hoạt thủ công):
   - Tạo tệp WAV cảnh báo rõ ràng (còi 2 tần số) và phát qua loa máy tính.
   - Trên Windows hỗ trợ tăng âm lượng loa / bỏ tắt tiếng để tránh lách luật.
2. Tín hiệu siêu âm xác thực phòng học (Ultrasonic Room Beacon — 18.5 kHz / 19.2 kHz):
   - Mã hóa mã PIN điểm danh 6 số thành sóng siêu âm tần số cao (~18.5–19.2 kHz,
     ngoài ngưỡng nghe khó chịu của người lớn) phát từ loa máy giảng viên.
   - Tích hợp bộ giải mã tần số Goertzel thuần Python để xác thực tín hiệu.
"""

from __future__ import annotations

import math
import os
import platform
import struct
import subprocess
import tempfile
import threading
import wave
from pathlib import Path
from typing import List, Optional, Tuple

SAMPLE_RATE = 44100

# Tần số siêu âm FSK (nằm sát ngưỡng trên tai người ~18-19.5kHz)
ULTRA_FREQ_PREAMBLE = 17800.0
ULTRA_FREQ_ZERO = 18500.0
ULTRA_FREQ_ONE = 19200.0


def build_alert_siren_wav(duration_seconds: float = 2.4) -> bytes:
    """Tạo dữ liệu WAV tiếng cảnh báo lớn 2 tông (rõ ràng cho cả lớp nghe được)."""
    num_samples = int(SAMPLE_RATE * duration_seconds)
    samples = bytearray()
    for i in range(num_samples):
        t = i / SAMPLE_RATE
        # Xen kẽ 2 tần số 920Hz và 1380Hz mỗi 0.25 giây
        freq = 920.0 if int(t / 0.25) % 2 == 0 else 1380.0
        # Tạo đường bao mịn tránh tiếng lụp bụp ở biên
        env = 1.0
        if t < 0.03:
            env = t / 0.03
        elif t > duration_seconds - 0.05:
            env = max(0.0, (duration_seconds - t) / 0.05)
        val = int(29500 * env * math.sin(2.0 * math.pi * freq * t))
        samples.extend(struct.pack("<h", val))

    return _wrap_pcm16_as_wav(bytes(samples), SAMPLE_RATE)


def build_soft_chime_wav() -> bytes:
    """Âm báo nhẹ nhàng (dùng cho Mức 1 nhắc nhở riêng hoặc thông báo trên máy giảng viên)."""
    duration = 0.35
    num_samples = int(SAMPLE_RATE * duration)
    samples = bytearray()
    for i in range(num_samples):
        t = i / SAMPLE_RATE
        freq = 660.0 if t < 0.15 else 880.0
        env = max(0.0, 1.0 - (t / duration) * 0.7)
        val = int(14000 * env * math.sin(2.0 * math.pi * freq * t))
        samples.extend(struct.pack("<h", val))
    return _wrap_pcm16_as_wav(bytes(samples), SAMPLE_RATE)


def encode_pin_to_ultrasonic_wav(
    pin_6_digits: str,
    symbol_ms: int = 45,
    amplitude: int = 12000,
) -> bytes:
    """
    Mã hóa mã điểm danh 6 chữ số (20 bit nhị phân + 4 bit checksum) thành sóng siêu âm FSK.
    - Preamble: 17.8 kHz (2 chu kỳ)
    - Bit 0: 18.5 kHz
    - Bit 1: 19.2 kHz
    """
    digits = "".join(ch for ch in pin_6_digits if ch.isdigit())[:6].zfill(6)
    val = int(digits)
    # 20 bit dữ liệu (0..999,999 < 2^20 = 1,048,576) + 4 bit checksum đơn giản
    checksum = (sum(int(c) for c in digits) % 16) & 0xF
    bits = [(val >> (19 - i)) & 1 for i in range(20)] + [
        (checksum >> (3 - i)) & 1 for i in range(4)
    ]

    sym_samples = int(SAMPLE_RATE * (symbol_ms / 1000.0))
    pcm = bytearray()

    def append_tone(freq: float, n_samples: int) -> None:
        fade = min(120, n_samples // 6)
        for i in range(n_samples):
            env = 1.0
            if i < fade:
                env = i / fade
            elif i > n_samples - fade:
                env = (n_samples - i) / fade
            sample = int(amplitude * env * math.sin(2.0 * math.pi * freq * (i / SAMPLE_RATE)))
            pcm.extend(struct.pack("<h", sample))

    # Preamble 2 khung
    append_tone(ULTRA_FREQ_PREAMBLE, sym_samples * 2)
    for b in bits:
        append_tone(ULTRA_FREQ_ONE if b == 1 else ULTRA_FREQ_ZERO, sym_samples)

    return _wrap_pcm16_as_wav(bytes(pcm), SAMPLE_RATE)


def _goertzel_power(samples: List[int], target_freq: float, sample_rate: int = SAMPLE_RATE) -> float:
    """Thuật toán Goertzel đo năng lượng tại đúng 1 tần số (nhanh, thuần Python)."""
    n = len(samples)
    if n == 0:
        return 0.0
    k = int(0.5 + (n * target_freq) / sample_rate)
    omega = (2.0 * math.pi * k) / n
    coeff = 2.0 * math.cos(omega)
    s_prev = 0.0
    s_prev2 = 0.0
    for x in samples:
        s = x + coeff * s_prev - s_prev2
        s_prev2 = s_prev
        s_prev = s
    return s_prev2 * s_prev2 + s_prev * s_prev - coeff * s_prev * s_prev2


def decode_ultrasonic_wav_pin(wav_bytes: bytes, symbol_ms: int = 45) -> Optional[str]:
    """Giải mã lại mã PIN 6 số từ bộ đệm WAV siêu âm bằng thuật toán Goertzel."""
    if len(wav_bytes) <= 44:
        return None
    pcm = wav_bytes[44:]
    n_total = len(pcm) // 2
    samples = list(struct.unpack(f"<{n_total}h", pcm[: n_total * 2]))
    sym_samples = int(SAMPLE_RATE * (symbol_ms / 1000.0))

    # Kiểm tra năng lượng preamble ở 2 khung đầu
    pre = samples[: sym_samples * 2]
    if len(pre) < sym_samples * 2:
        return None
    p_pre = _goertzel_power(pre, ULTRA_FREQ_PREAMBLE)
    p_noise = _goertzel_power(pre, 1000.0)
    if p_pre <= p_noise * 5.0:
        return None

    offset = sym_samples * 2
    bits: List[int] = []
    for _ in range(24):
        frame = samples[offset : offset + sym_samples]
        if len(frame) < sym_samples:
            return None
        p0 = _goertzel_power(frame, ULTRA_FREQ_ZERO)
        p1 = _goertzel_power(frame, ULTRA_FREQ_ONE)
        bits.append(1 if p1 > p0 else 0)
        offset += sym_samples

    val = 0
    for b in bits[:20]:
        val = (val << 1) | b
    rx_chk = 0
    for b in bits[20:]:
        rx_chk = (rx_chk << 1) | b

    if val > 999_999:
        return None
    pin = f"{val:06d}"
    expected_chk = sum(int(c) for c in pin) % 16
    if rx_chk != expected_chk:
        return None
    return pin


def _wrap_pcm16_as_wav(pcm_bytes: bytes, sample_rate: int) -> bytes:
    import io

    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm_bytes)
    return buf.getvalue()


def _try_boost_windows_volume() -> None:
    """Trên Windows, gửi phím VK_VOLUME_UP để đảm bảo cảnh báo Mức 3 đủ nghe khi được kích hoạt."""
    if platform.system() != "Windows":
        return
    try:
        import ctypes

        user32 = ctypes.windll.user32
        VK_VOLUME_UP = 0xAF
        KEYEVENTF_KEYUP = 0x0002
        for _ in range(12):
            user32.keybd_event(VK_VOLUME_UP, 0, 0, 0)
            user32.keybd_event(VK_VOLUME_UP, 0, KEYEVENTF_KEYUP, 0)
    except Exception:
        pass


def play_wav_async(wav_bytes: bytes, boost_volume: bool = False) -> None:
    """Phát tệp WAV bất đồng bộ (hỗ trợ Windows native winsound, macOS afplay, Linux aplay)."""

    def _worker() -> None:
        if boost_volume:
            _try_boost_windows_volume()
        sys_name = platform.system()
        if sys_name == "Windows":
            try:
                import winsound  # type: ignore

                winsound.PlaySound(wav_bytes, winsound.SND_MEMORY)
                return
            except Exception:
                pass

        # Fallback qua file tạm cho macOS / Linux
        tmp_path: Optional[Path] = None
        try:
            fd, name = tempfile.mkstemp(prefix="classguard_audio_", suffix=".wav")
            os.close(fd)
            tmp_path = Path(name)
            tmp_path.write_bytes(wav_bytes)
            if sys_name == "Darwin":
                subprocess.run(["afplay", str(tmp_path)], check=False, timeout=10)
            elif sys_name == "Linux":
                subprocess.run(["aplay", "-q", str(tmp_path)], check=False, timeout=10)
        except Exception:
            pass
        finally:
            if tmp_path and tmp_path.exists():
                try:
                    tmp_path.unlink()
                except Exception:
                    pass

    threading.Thread(target=_worker, daemon=True).start()


def play_loud_alert() -> None:
    """Phát còi cảnh báo lớn Mức 3 (cả lớp nghe thấy)."""
    play_wav_async(build_alert_siren_wav(2.4), boost_volume=True)


def play_soft_chime() -> None:
    """Phát âm nhắc nhẹ nhàng."""
    play_wav_async(build_soft_chime_wav(), boost_volume=False)
