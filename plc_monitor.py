#!/usr/bin/env python3
"""
K80S PLC P영역 모니터 — Master K80S + USR-W610 (RS232→WiFi)

K80S 내장형 Cnet 전용 프로토콜 (Computer Link) 사용.
명령어: RSS (개별 읽기) — '%PXnnn' 포맷으로 P영역 비트 ON/OFF 읽기.

사용법:
  # P0~P15 한 번 읽기
  python plc_monitor.py

  # P0~P7 연속 모니터링 (0.5초 간격)
  python plc_monitor.py --monitor --start 0 --count 8

  # P20~P35 한 번 읽기 (주의: count≤16, 16초과시 여러 요청 필요)
  python plc_monitor.py --start 20 --count 16

  # 특정 IP/포트
  python plc_monitor.py --host 192.168.0.100 --port 5000 --monitor
"""

import argparse
import socket
import sys
import time
from datetime import datetime

from config import w610, plc, monitor as mon_cfg
from ksequence import (
    create_p_read_request,
    parse_rss_response,
    format_bit_status,
    format_compact,
    ENQ, ACK, NAK, EOT, ETX,
    calc_bcc,
)


# ============================================================
# TCP 통신
# ============================================================

def connect(host: str, port: int, timeout: float) -> socket.socket:
    """USR-W610 TCP 접속"""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(timeout)
    sock.connect((host, port))
    return sock


def send_and_receive(sock: socket.socket, frame: bytes) -> bytes:
    """
    프레임 전송 + 응답 수신.
    응답 종료 조건: ETX(0x03) 수신 or 타임아웃
    """
    try:
        sock.sendall(frame)
    except (socket.timeout, ConnectionResetError, BrokenPipeError) as e:
        return b''

    response = b''
    try:
        while True:
            chunk = sock.recv(1024)
            if not chunk:
                break
            response += chunk
            # ETX(0x03)으로 끝나는 게 정상 응답
            if response and response[-1] == ETX:
                break
            # 응답은 최대 256바이트 (매뉴얼)
            if len(response) >= 512:
                break
    except socket.timeout:
        pass  # 타임아웃 = 응답 완료로 간주

    return response


# ============================================================
# 모니터링
# ============================================================

def read_p_area(sock: socket.socket, start: int, count: int, station: str) -> dict:
    """P영역 한 번 읽기"""
    frame = create_p_read_request(start, count, station)
    raw = send_and_receive(sock, frame)
    result = parse_rss_response(raw)
    result['start'] = start
    result['count'] = count
    result['request_hex'] = frame.hex().upper()
    return result


def display_once(result: dict):
    """1회 읽기 결과 출력"""
    print(f'\n=== K80S P영역 읽기 결과 ({datetime.now().strftime("%H:%M:%S")}) ===')
    print(f'PLC 국번: {plc.station}')
    print(f'---')

    if not result['ok']:
        print(f'  ❌ 오류: {result["error_code"]}')
        if result.get('raw_hex'):
            print(f'  응답 Raw: {result["raw_hex"]}')
        return

    start = result.get('start', 0)
    bits = result['bits']

    if not bits:
        print('  (읽은 데이터 없음)')
        return

    print(f'  요청 HEX: {result.get("request_hex", "")}')
    print(f'  응답 HEX: {result.get("raw_hex", "")}')
    print()
    print(format_bit_status(bits, start=start))
    print()
    print(f'  → {format_compact(bits, start=start)}')


def display_monitor(result: dict, clear: bool = True):
    """모니터링 화면 갱신"""
    if clear:
        sys.stdout.write('\033[2J\033[H')

    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    print(f'╔══ K80S P영역 실시간 모니터 ══ {timestamp} ═╗')
    print(f'║  Host: {w610.host}:{w610.port}    국번: {plc.station}')
    print(f'╠══════════════════════════════════════════════╣')

    if not result['ok']:
        print(f'║  ❌ {result.get("error_code", "UNKNOWN"):<37}║')
        if result.get('raw_hex'):
            print(f'║  응답: {result["raw_hex"]:<35}║')
        print(f'╚══════════════════════════════════════════════╝')
        return

    start = result.get('start', 0)
    bits = result['bits']

    # 그룹별 출력
    for grp_start, grp_count, grp_label in mon_cfg.monitor_groups:
        # 이 result의 범위 내에 있는 그룹만
        rel_start = grp_start - start
        if 0 <= rel_start < len(bits):
            grp_bits = bits[rel_start:rel_start + grp_count]
            line = ''
            for _, state in grp_bits:
                line += '●' if state else '○'
            count_on = sum(1 for _, s in grp_bits if s)
            print(f'║  {grp_label:<20}  {line}  ({count_on}/{grp_count}) ║')

    on_count = sum(1 for _, s in bits if s)
    status_line = f'  P{start}~P{start+len(bits)-1}: ON={on_count} OFF={len(bits)-on_count} '
    print(f'╠══════════════════════════════════════════════╣')
    print(f'║{status_line:<48}║')
    print(f'║  종료: Ctrl+C                                   ║')
    print(f'╚══════════════════════════════════════════════╝')


# ============================================================
# CLI
# ============================================================

def parse_args():
    parser = argparse.ArgumentParser(
        description='K80S PLC P영역 모니터 (USR-W610 + Cnet 프로토콜)',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__
    )

    parser.add_argument('--host', default=w610.host,
                        help=f'USR-W610 IP 주소 (기본: {w610.host})')
    parser.add_argument('--port', type=int, default=w610.port,
                        help=f'USR-W610 TCP 포트 (기본: {w610.port})')
    parser.add_argument('--timeout', type=float, default=w610.timeout,
                        help=f'소켓 타임아웃 초 (기본: {w610.timeout})')
    parser.add_argument('--station', default=plc.station,
                        help=f'PLC 국번 (기본: {plc.station})')
    parser.add_argument('--start', type=int, default=mon_cfg.p_start,
                        help=f'시작 P번호 (기본: {mon_cfg.p_start})')
    parser.add_argument('--count', type=int, default=mon_cfg.p_count,
                        help=f'읽을 P 개수 (기본: {mon_cfg.p_count}, 최대 16)')
    parser.add_argument('--monitor', action='store_true',
                        help='연속 모니터링 모드')
    parser.add_argument('--interval', type=float, default=mon_cfg.poll_interval,
                        help=f'폴링 간격 초 (기본: {mon_cfg.poll_interval})')

    return parser.parse_args()


def main():
    args = parse_args()

    w610.host = args.host
    w610.port = args.port
    w610.timeout = args.timeout
    plc.station = args.station
    mon_cfg.p_start = args.start
    mon_cfg.p_count = min(args.count, 16)  # 최대 16 (RSS 블록 제한)
    mon_cfg.poll_interval = args.interval

    print(f'🔌 USR-W610 연결: {w610.host}:{w610.port} ...')

    try:
        sock = connect(w610.host, w610.port, w610.timeout)
    except socket.timeout:
        print(f'  ❌ 연결 타임아웃 ({w610.timeout}초)')
        print(f'  확인: USR-W610 전원 / WiFi / IP 주소')
        sys.exit(1)
    except ConnectionRefusedError:
        print(f'  ❌ 연결 거부 — USR-W610 TCP 포트 확인 ({w610.port})')
        sys.exit(1)
    except OSError as e:
        print(f'  ❌ 연결 실패: {e}')
        sys.exit(1)

    print(f'  ✅ 연결 성공!')
    print(f'  PLC 국번: {plc.station}')
    print(f'  P영역:    P{mon_cfg.p_start}~P{mon_cfg.p_start + mon_cfg.p_count - 1}')
    print(f'  프로토콜: Cnet RSS (개별 비트 읽기)')
    print()

    try:
        if args.monitor:
            _run_monitor(sock)
        else:
            _run_once(sock)
    except KeyboardInterrupt:
        print('\n\n👋 종료합니다.')
    finally:
        try:
            sock.close()
        except Exception:
            pass


def _run_once(sock: socket.socket):
    """1회 읽기 + 연결 테스트"""
    # 첫 시도
    result = read_p_area(sock, mon_cfg.p_start, mon_cfg.p_count, plc.station)
    display_once(result)

    # 오류 발생시 디버그 정보
    if not result['ok']:
        print()
        print('  🔍 가능한 원인:')
        print(f'    - USR-W610 시리얼 설정이 PLC와 일치하는가? (9600, 8, N, 1)')
        print(f'    - PLC 국번이 {plc.station} 맞는가? (KGLWIN 파라미터 확인)')
        print(f'    - PLC 내장 Cnet 스위치 ON 상태인가?')
        print(f'    - RS232 케이블 pinout 확인 (TXD↔RXD 교차 필요?)')
        print(f'    - PLC가 RUN/STOP 상태인가?')


def _run_monitor(sock: socket.socket):
    """연속 모니터링"""
    # 첫 읽기로 연결 확인
    first = read_p_area(sock, mon_cfg.p_start, mon_cfg.p_count, plc.station)
    if not first['ok']:
        print(f'  ❌ PLC 응답 오류: {first.get("error_code", "?")}')
        if first.get('raw_hex'):
            print(f'  응답 Raw: {first["raw_hex"]}')
        if first.get('request_hex'):
            print(f'  요청 Raw: {first["request_hex"]}')
        print()
        print('  🔍 가능한 원인:')
        print(f'    - 시리얼 설정 일치? (9600 8N1)')
        print(f'    - RS232 케이블 Pinout?')
        print(f'    - PLC 통신 파라미터? (KGLWIN → 통신 파라미터)')
        print(f'    - 내장 Cnet 스위치 ON?')
        return

    while True:
        result = read_p_area(sock, mon_cfg.p_start, mon_cfg.p_count, plc.station)
        display_monitor(result, clear=True)
        time.sleep(mon_cfg.poll_interval)


if __name__ == '__main__':
    main()
