"""
ClassGuard — Bộ tạo mã QR chuẩn ISO/IEC 18004 thuần Python (0 thư viện ngoài).
Hỗ trợ tự động chọn phiên bản V1–V6 (mức sửa lỗi M — 15%), xuất trực tiếp SVG
sắc nét để chiếu toàn màn hình lên máy chiếu giảng đường (đổi mã mỗi 8 giây).
"""

from __future__ import annotations

from typing import List, Tuple

# Bảng thông số chuẩn ISO/IEC 18004 cho ECC Level M (Version 1 -> 6):
# (version, size, total_data_codewords, num_blocks, data_per_block, ec_per_block, align_centers)
_VERSION_SPECS_M: List[Tuple[int, int, int, int, int, int, List[int]]] = [
    (1, 21, 16, 1, 16, 10, []),
    (2, 25, 28, 1, 28, 16, [6, 18]),
    (3, 29, 44, 1, 44, 26, [6, 22]),
    (4, 33, 64, 2, 32, 18, [6, 26]),
    (5, 37, 86, 2, 43, 24, [6, 30]),
    (6, 41, 108, 4, 27, 16, [6, 34]),
]

# Trường Galois GF(256) với đa thức nguyên thủy x^8 + x^4 + x^3 + x^2 + 1 (0x11d)
_GF_EXP = [0] * 512
_GF_LOG = [0] * 256


def _init_gf() -> None:
    x = 1
    for i in range(255):
        _GF_EXP[i] = x
        _GF_LOG[x] = i
        x <<= 1
        if x & 0x100:
            x ^= 0x11D
    for i in range(255, 512):
        _GF_EXP[i] = _GF_EXP[i - 255]


_init_gf()


def _gf_mul(a: int, b: int) -> int:
    if a == 0 or b == 0:
        return 0
    return _GF_EXP[_GF_LOG[a] + _GF_LOG[b]]


def _rs_generator_poly(degree: int) -> List[int]:
    poly = [1]
    for i in range(degree):
        # Nhân đa thức hiện tại với (x - alpha^i)
        next_poly = [0] * (len(poly) + 1)
        factor = _GF_EXP[i]
        for j, coef in enumerate(poly):
            next_poly[j] ^= coef
            next_poly[j + 1] ^= _gf_mul(coef, factor)
        poly = next_poly
    return poly


def rs_encode_block(data: List[int], ec_count: int) -> List[int]:
    """Mã hóa Reed-Solomon cho 1 block dữ liệu trên GF(256)."""
    gen = _rs_generator_poly(ec_count)
    reg = list(data) + [0] * ec_count
    for i in range(len(data)):
        coef = reg[i]
        if coef != 0:
            for j in range(1, len(gen)):
                reg[i + j] ^= _gf_mul(gen[j], coef)
    return reg[len(data):]


def _encode_byte_stream(payload: bytes, total_data_bytes: int) -> List[int]:
    bits: List[int] = []

    def push_bits(val: int, length: int) -> None:
        for shift in range(length - 1, -1, -1):
            bits.append((val >> shift) & 1)

    # Mode indicator = 0100 (Byte mode)
    push_bits(0b0100, 4)
    # Character count indicator (8 bits cho V1..V9)
    push_bits(len(payload), 8)
    for b in payload:
        push_bits(b, 8)

    max_bits = total_data_bytes * 8
    # Terminator (tối đa 4 bit 0)
    term_len = min(4, max_bits - len(bits))
    push_bits(0, term_len)
    # Căn lề bội số 8
    while len(bits) % 8 != 0:
        bits.append(0)

    out_bytes = []
    for i in range(0, len(bits), 8):
        byte_val = 0
        for j in range(8):
            byte_val = (byte_val << 1) | bits[i + j]
        out_bytes.append(byte_val)

    # Pad bytes chuẩn 0xEC, 0x11 luân phiên
    pad_toggle = True
    while len(out_bytes) < total_data_bytes:
        out_bytes.append(0xEC if pad_toggle else 0x11)
        pad_toggle = not pad_toggle

    return out_bytes


def _format_bits_m(mask_id: int) -> int:
    """Tính chuỗi 15-bit Format Information chuẩn ISO cho ECC Level M (00) và mask 0..7."""
    # ECC M = 0b00, mask = 3 bits -> 5 bit dữ liệu
    data = (0b00 << 3) | (mask_id & 0b111)
    rem = data << 10
    gen = 0b10100110111
    for i in range(4, -1, -1):
        if rem & (1 << (i + 10)):
            rem ^= gen << i
    combined = ((data << 10) | rem) ^ 0b101010000010010
    return combined


def _apply_mask_cond(mask_id: int, r: int, c: int) -> bool:
    if mask_id == 0:
        return (r + c) % 2 == 0
    if mask_id == 1:
        return r % 2 == 0
    if mask_id == 2:
        return c % 3 == 0
    if mask_id == 3:
        return (r + c) % 3 == 0
    if mask_id == 4:
        return ((r // 2) + (c // 3)) % 2 == 0
    if mask_id == 5:
        return ((r * c) % 2) + ((r * c) % 3) == 0
    if mask_id == 6:
        return (((r * c) % 2) + ((r * c) % 3)) % 2 == 0
    return (((r + c) % 2) + ((r * c) % 3)) % 2 == 0


def _penalty_score(matrix: List[List[bool]]) -> int:
    """Tính điểm phạt theo 4 luật của chuẩn ISO/IEC 18004 để chọn mask dễ quét nhất."""
    n = len(matrix)
    score = 0

    # Luật 1: Hàng & cột cùng màu liên tiếp >= 5
    for r in range(n):
        run_len = 1
        for c in range(1, n):
            if matrix[r][c] == matrix[r][c - 1]:
                run_len += 1
            else:
                if run_len >= 5:
                    score += 3 + (run_len - 5)
                run_len = 1
        if run_len >= 5:
            score += 3 + (run_len - 5)

    for c in range(n):
        run_len = 1
        for r in range(1, n):
            if matrix[r][c] == matrix[r - 1][c]:
                run_len += 1
            else:
                if run_len >= 5:
                    score += 3 + (run_len - 5)
                run_len = 1
        if run_len >= 5:
            score += 3 + (run_len - 5)

    # Luật 2: Khối 2x2 cùng màu
    for r in range(n - 1):
        for c in range(n - 1):
            v = matrix[r][c]
            if v == matrix[r][c + 1] == matrix[r + 1][c] == matrix[r + 1][c + 1]:
                score += 3

    # Luật 3: Mẫu giống finder (1011101 + 4 trắng)
    pat1 = [True, False, True, True, True, False, True, False, False, False, False]
    pat2 = [False, False, False, False, True, False, True, True, True, False, True]
    for r in range(n):
        row = matrix[r]
        for c in range(n - 10):
            seg = row[c : c + 11]
            if seg == pat1 or seg == pat2:
                score += 40
    for c in range(n):
        for r in range(n - 10):
            seg = [matrix[r + k][c] for k in range(11)]
            if seg == pat1 or seg == pat2:
                score += 40

    # Luật 4: Tỷ lệ ô đen/trắng
    dark = sum(1 for row in matrix for v in row if v)
    ratio = (dark * 100) // (n * n)
    diff = abs(ratio - 50) // 5
    score += diff * 10
    return score


def generate_qr_matrix(text: str) -> List[List[bool]]:
    """Sinh ma trận QR chuẩn ISO/IEC 18004 (ECC M) từ chuỗi văn bản UTF-8."""
    payload = text.encode("utf-8")
    spec = None
    for s in _VERSION_SPECS_M:
        # Cần 2 byte cho header (4 bit mode + 8 bit len + terminator tối đa)
        if len(payload) <= s[2] - 2:
            spec = s
            break
    if spec is None:
        raise ValueError(f"Chuỗi QR quá dài ({len(payload)} bytes > 106 bytes)")

    version, size, total_data, num_blocks, data_per_block, ec_per_block, align_centers = spec

    # 1. Mã hóa byte dữ liệu và chia block Reed-Solomon
    data_bytes = _encode_byte_stream(payload, total_data)
    data_blocks: List[List[int]] = []
    ec_blocks: List[List[int]] = []
    for b in range(num_blocks):
        chunk = data_bytes[b * data_per_block : (b + 1) * data_per_block]
        data_blocks.append(chunk)
        ec_blocks.append(rs_encode_block(chunk, ec_per_block))

    # Trộn xen kẽ (interleave) codewords theo chuẩn ISO
    interleaved: List[int] = []
    for i in range(data_per_block):
        for blk in data_blocks:
            interleaved.append(blk[i])
    for i in range(ec_per_block):
        for blk in ec_blocks:
            interleaved.append(blk[i])

    # Chuyển thành luồng bit + 7 remainder bits cho V2..V6
    bit_stream: List[bool] = []
    for byte_val in interleaved:
        for shift in range(7, -1, -1):
            bit_stream.append(bool((byte_val >> shift) & 1))
    if version >= 2:
        bit_stream.extend([False] * 7)

    # 2. Khởi tạo ma trận và đánh dấu các vùng chức năng (function modules)
    base: List[List[bool]] = [[False] * size for _ in range(size)]
    is_func: List[List[bool]] = [[False] * size for _ in range(size)]

    def set_func(r: int, c: int, val: bool) -> None:
        if 0 <= r < size and 0 <= c < size:
            base[r][c] = val
            is_func[r][c] = True

    # 3 Finder Patterns + Separators
    def draw_finder(top: int, left: int) -> None:
        for dr in range(-1, 8):
            for dc in range(-1, 8):
                r, c = top + dr, left + dc
                if not (0 <= r < size and 0 <= c < size):
                    continue
                if dr in (-1, 7) or dc in (-1, 7):
                    set_func(r, c, False)
                elif dr in (0, 6) or dc in (0, 6) or (2 <= dr <= 4 and 2 <= dc <= 4):
                    set_func(r, c, True)
                else:
                    set_func(r, c, False)

    draw_finder(0, 0)
    draw_finder(0, size - 7)
    draw_finder(size - 7, 0)

    # Alignment Patterns (V2..V6)
    for ar in align_centers:
        for ac in align_centers:
            # Không vẽ đè lên 3 finder ở góc
            if (ar == 6 and ac == 6) or (ar == 6 and ac == size - 7) or (ar == size - 7 and ac == 6):
                continue
            for dr in range(-2, 3):
                for dc in range(-2, 3):
                    val = max(abs(dr), abs(dc)) != 1
                    set_func(ar + dr, ac + dc, val)

    # Timing Patterns
    for i in range(8, size - 8):
        if not is_func[6][i]:
            set_func(6, i, i % 2 == 0)
        if not is_func[i][6]:
            set_func(i, 6, i % 2 == 0)

    # Dark Module cố định tại (4*version + 9, 8)
    set_func(4 * version + 9, 8, True)

    # Giữ chỗ vùng Format Information
    for i in range(9):
        if not is_func[8][i]:
            set_func(8, i, False)
        if not is_func[i][8]:
            set_func(i, 8, False)
    for i in range(size - 8, size):
        set_func(8, i, False)
    for i in range(size - 7, size):
        set_func(i, 8, False)

    # 3. Đặt các bit dữ liệu theo đường zigzag chuẩn từ góc dưới-phải sang trái
    bit_idx = 0
    upward = True
    col = size - 1
    while col > 0:
        if col == 6:
            col -= 1
        row_range = range(size - 1, -1, -1) if upward else range(size)
        for row in row_range:
            for dc in (0, -1):
                c = col + dc
                if not is_func[row][c]:
                    val = bit_stream[bit_idx] if bit_idx < len(bit_stream) else False
                    base[row][c] = val
                    bit_idx += 1
        upward = not upward
        col -= 2

    # 4. Thử cả 8 mask và chọn mask có điểm phạt thấp nhất
    best_matrix: List[List[bool]] = base
    best_score = 10**9

    for mask_id in range(8):
        cand = [row[:] for row in base]
        for r in range(size):
            for c in range(size):
                if not is_func[r][c] and _apply_mask_cond(mask_id, r, c):
                    cand[r][c] = not cand[r][c]

        # Ghi Format Information 15-bit vào cả 2 vị trí chuẩn
        fmt = _format_bits_m(mask_id)
        # Vị trí 1 (quanh finder góc trên-trái)
        coords_1 = [
            (8, 0), (8, 1), (8, 2), (8, 3), (8, 4), (8, 5), (8, 7), (8, 8),
            (7, 8), (5, 8), (4, 8), (3, 8), (2, 8), (1, 8), (0, 8),
        ]
        # Vị trí 2 (dọc dưới-trái và ngang trên-phải)
        coords_2 = [
            (size - 1, 8), (size - 2, 8), (size - 3, 8), (size - 4, 8),
            (size - 5, 8), (size - 6, 8), (size - 7, 8),
            (8, size - 8), (8, size - 7), (8, size - 6), (8, size - 5),
            (8, size - 4), (8, size - 3), (8, size - 2), (8, size - 1),
        ]
        for i in range(15):
            bit = bool((fmt >> (14 - i)) & 1)
            r1, c1 = coords_1[i]
            r2, c2 = coords_2[i]
            cand[r1][c1] = bit
            cand[r2][c2] = bit

        sc = _penalty_score(cand)
        if sc < best_score:
            best_score = sc
            best_matrix = cand

    return best_matrix


def generate_qr_svg(text: str, module_px: int = 8, quiet_zone: int = 4) -> str:
    """Xuất mã QR dạng thẻ SVG sắc nét tuyệt đối cho mọi kích thước máy chiếu."""
    matrix = generate_qr_matrix(text)
    n = len(matrix)
    total = (n + 2 * quiet_zone) * module_px
    rects: List[str] = []
    for r in range(n):
        for c in range(n):
            if matrix[r][c]:
                x = (c + quiet_zone) * module_px
                y = (r + quiet_zone) * module_px
                rects.append(f'<rect x="{x}" y="{y}" width="{module_px}" height="{module_px}"/>')
    path_body = "".join(rects)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {total} {total}" '
        f'width="{total}" height="{total}" shape-rendering="crispEdges">'
        f'<rect width="100%" height="100%" fill="#ffffff"/>'
        f'<g fill="#0f172a">{path_body}</g></svg>'
    )
