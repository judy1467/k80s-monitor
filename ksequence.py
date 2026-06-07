"""
Master K80S Cnet 전용 프로토콜 모듈 (Manual Ch.8.1 기준)

P영역 비트 읽기 전용 모듈.
프로토콜: MK80S 내장형 Cnet Computer Link
명령어: RSS (개별 읽기 - Bit/Word)
"""

# --- Protocol Constants ---
ENQ = 0x05   # Request header
ACK = 0x06   # Response header (success)
NAK = 0x15   # Response header (error)
EOT = 0x04   # Request tail
ETX = 0x03   # Response tail

DEFAULT_STATION = '01'   # 기본 PLC 국번 (2자리 ASCII)


# ============================================================
# BCC 계산
# ============================================================

def calc_bcc(frame_bytes: bytes) -> str:
    """
    BCC 계산: ENQ부터 EOT/ETX까지의 모든 ASCII 바이트 합 → 하위 8비트 → 2자리 대문자 HEX

    Manual p.177:
    "ENQ 에서 EOT 까지 ASCII 값을 한 Byte(Byte)씩을 더하여 나온 값의
     하위 한 Byte 만 ASCII 로 변환하여 BCC 에 첨가합니다."
    """
    total = sum(frame_bytes)
    return f'{total & 0xFF:02X}'


# ============================================================
# 프레임 빌딩 — 개별 읽기 (RSS)
# ============================================================

def make_rss_bit_read_request(
    p_addresses: list,
    station: str = DEFAULT_STATION,
    use_lowercase: bool = True
) -> bytes:
    """
    P영역 비트 개별 읽기 요청 프레임 생성.

    Manual p.177: 직접 변수 개별 읽기(RSS)
      ENQ + 국번(2) + 명령어(1) + 'SS' + 블록수(2) + [변수길이(2)+변수명]*N + EOT + BCC

    Args:
        p_addresses: 읽을 P 디바이스 번호 리스트 (예: [0, 1, 2, ...])
        station: PLC 국번 (2자리 ASCII, 기본 '01')
        use_lowercase: True='r'(소문자), False='R'(대문자)

    Returns:
        bytes: 전송 프레임
    """
    cmd = 'r' if use_lowercase else 'R'
    block_count = len(p_addresses)

    if block_count < 1 or block_count > 16:
        raise ValueError(f'블록 수는 1~16 사이: {block_count}')

    # ENQ + 국번 + 명령어 + SS + 블록수
    frame_parts = [
        bytes([ENQ]),
        station.encode('ascii'),
        cmd.encode('ascii'),
        b'SS',
        f'{block_count:02X}'.encode('ascii')  # 블록수 = HEX 2자리
    ]

    for addr in p_addresses:
        # 디바이스명: %PXnnn (P=디바이스, X=비트타입, nnn=3자리 10진수 주소)
        var_name = f'%PX{addr:03d}'
        var_name_bytes = var_name.encode('ascii')
        var_len = len(var_name_bytes)  # 항상 6

        # 변수길이(HEX 2자리) + 변수명
        frame_parts.append(f'{var_len:02X}'.encode('ascii'))
        frame_parts.append(var_name_bytes)

    # EOT
    frame_parts.append(bytes([EOT]))

    # 프레임 조립
    frame = b''.join(frame_parts)

    # BCC 계산
    bcc = calc_bcc(frame)

    return frame + bcc.encode('ascii')


# ============================================================
# 응답 파싱 — 개별 읽기 (RSS) ACK/NAK
# ============================================================

def parse_rss_response(response: bytes, expected_station: str = None) -> dict:
    """
    RSS 응답 파싱.

    ACK 응답 (Manual p.178):
      ACK + 국번(2) + 명령어(1) + SS + 블록수(2) + [데이터갯수(2)+데이터]*N + ETX(1) + BCC(2)

    NAK 응답 (Manual p.179):
      NAK + 국번(2) + 명령어(1) + SS + 에러코드(4) + ETX(1) + BCC(2)

    Bit 데이터 응답 (Manual p.178 주의사항):
      Bit 값이 0이면 H00('00'), 1이면 H01('01') 로 표시
      → 데이터갯수는 항상 '02' (1 Byte = 2 HEX 문자)

    Returns:
        {
            'ok': bool,
            'bits': [(index, bool), ...],   # RSS 순서대로
            'raw_hex': str,
            'error_code': str | None,
        }
    """
    if not response:
        return {'ok': False, 'bits': [], 'raw_hex': '', 'error_code': 'NO_RESPONSE'}

    raw_hex = response.hex().upper()
    first_byte = response[0]

    if first_byte == NAK:
        # NAK + 국번(2) + 명령어(1) + SS(2) + 에러코드(4) + ETX(1) + BCC(2)
        # 최소: 1 + 2 + 1 + 2 + 4 + 1 + 2 = 13 bytes
        error_code = response[6:10].decode('ascii', errors='replace')
        return {'ok': False, 'bits': [], 'raw_hex': raw_hex, 'error_code': error_code}

    elif first_byte == ACK:
        try:
            # ACK + 국번(2) + 명령어(1) + SS(2) + 블록수(2) = 8 bytes header
            header_len = 1 + 2 + 1 + 2 + 2  # = 8
            # ETX(1) + BCC(2) = 3 bytes tail
            tail_len = 1 + 2  # = 3

            body = response[header_len:-tail_len] if tail_len > 0 else response[header_len:]

            bits = []
            pos = 0
            blk_idx = 0
            while pos < len(body):
                # 데이터갯수(2 ASCII) + 데이터(N*2 ASCII)
                if pos + 2 > len(body):
                    break
                data_count_str = body[pos:pos+2].decode('ascii', errors='replace')
                data_count = int(data_count_str, 16)  # Byte 수
                pos += 2

                if pos + data_count * 2 > len(body):
                    break

                data_hex = body[pos:pos + data_count * 2].decode('ascii', errors='replace')
                pos += data_count * 2

                # Bit 타입: 1 Byte = 2 HEX 문자
                if data_count == 1 and len(data_hex) >= 2:
                    val = int(data_hex, 16)
                    bits.append((blk_idx, val == 1))
                elif data_count > 1:
                    # Word 타입 (RSS에서도 가능)
                    val = int(data_hex, 16) if data_hex else 0
                    bits.append((blk_idx, val != 0))
                else:
                    bits.append((blk_idx, False))

                blk_idx += 1

            return {'ok': True, 'bits': bits, 'raw_hex': raw_hex, 'error_code': None}

        except Exception as e:
            return {'ok': False, 'bits': [], 'raw_hex': raw_hex, 'error_code': f'PARSE_ERROR: {e}'}

    else:
        return {'ok': False, 'bits': [], 'raw_hex': raw_hex, 'error_code': f'UNKNOWN_HEADER: 0x{first_byte:02X}'}


# ============================================================
# 고수준 헬퍼
# ============================================================

def create_p_read_request(
    start_bit: int = 0,
    num_bits: int = 16,
    station: str = DEFAULT_STATION
) -> bytes:
    """
    P영역 비트 읽기 요청 생성 (편의 함수).

    최대 16비트까지 한 요청으로 읽을 수 있음 (K80S RSS 블록 최대 16개).
    num_bits > 16이면 자동으로 잘라냄.

    Args:
        start_bit: 시작 P 번호 (0 = P0)
        num_bits: 읽을 비트 수 (최대 16)
        station: PLC 국번

    Returns:
        bytes: 전송 프레임
    """
    num_bits = min(num_bits, 16)
    addresses = list(range(start_bit, start_bit + num_bits))
    return make_rss_bit_read_request(addresses, station, use_lowercase=True)


def format_bit_status(bits: list, start: int = 0) -> str:
    """
    [(index, bool), ...] → 읽기 쉬운 문자열
    """
    lines = []
    for idx, state in bits:
        addr = start + idx
        symbol = '● ON' if state else '○ OFF'
        lines.append(f'P{addr:<4}  {symbol}')
    return '\n'.join(lines)


def format_compact(bits: list, start: int = 0) -> str:
    """콤팩트 1줄 표시"""
    chars = []
    for _, state in bits:
        chars.append('1' if state else '0')
    end = start + len(bits) - 1
    return f'P{start}~P{end}: {" ".join(chars)}  (ON={sum(1 for _, s in bits if s)}/{len(bits)})'
