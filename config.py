"""
K80S PLC 모니터 설정
"""
from dataclasses import dataclass, field
from typing import List, Tuple


@dataclass
class USR_W610_Config:
    """USR-W610 컨버터 접속 설정"""
    host: str = '10.10.100.254'     # USR-W610 IP 주소 (매뉴얼 기본값: AP모드시 10.10.100.254, STA모드시 DHCP 할당주소)
    port: int = 5000                 # TCP 포트
    timeout: float = 2.0             # 소켓 타임아웃 (초)


@dataclass
class PLC_Config:
    """Master K80S PLC 설정 (KGLWIN 통신 파라미터와 일치)"""
    station: str = '01'              # PLC 국번 (2자리 ASCII, 0~31)
    baudrate: int = 9600             # USR-W610 시리얼 설정과 일치
    bytesize: int = 8
    parity: str = 'N'                # 'N'=None, 'E'=Even, 'O'=Odd
    stopbits: int = 1


@dataclass
class Monitor_Config:
    """모니터링 설정"""
    p_start: int = 0                 # 모니터링 시작 P번호
    p_count: int = 16                # 읽을 P 개수 (Cnet RSS는 최대 16)
    poll_interval: float = 0.5       # 폴링 간격 (초)
    monitor_groups: List[Tuple[int, int, str]] = field(default_factory=lambda: [
        (0, 8, 'P0~P7   (출력 0~7)'),
        (8, 8, 'P8~P15  (출력 8~15)'),
        (16, 8, 'P16~P23 (출력 16~23)'),
        (24, 8, 'P24~P31 (출력 24~31)'),
    ])


# --- 기본 설정 인스턴스 ---
w610 = USR_W610_Config()
plc = PLC_Config()
monitor = Monitor_Config()
