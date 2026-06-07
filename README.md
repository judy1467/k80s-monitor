# K80S PLC P영역 모니터

Master K80S PLC의 P영역(P0~Pn) ON/OFF 상태를 **USR-W610 (RS232→WiFi)** 컨버터를 통해 무선으로 읽어오는 도구.

**프로토콜:** K80S 내장형 **Cnet 전용 프로토콜 (Computer Link)** — 명령어: `RSS` (%PXnnn)

---

## 1. USR-W610 하드웨어

### 1.1 인터페이스 (매뉴얼 Figure 3)

USR-W610은 다음과 같은 커넥터를 제공:

| 구분 | 포트 | 설명 |
|------|------|------|
| **전원** | DC 잭 | 9~36V DC |
| **RS232** | **6핀 터미널 블록** (나사식) | TXD / RXD / GND |
| **RS485** | (같은 터미널 블록) | 485-A / 485-B / GND |
| **Ethernet** | RJ45 | 10/100Mbps |
| **안테나** | SMA 암컷 | 2.4GHz WiFi 안테나 |

### 1.2 RS232 배선 (터미널 블록 ↔ K80S DB9)

USR-W610의 터미널 블록(6핀) 중 RS232 핀:

| USR-W610 (터미널 블록) | 신호 | K80S (DB9 Female) |
|------------------------|------|-------------------|
| **TXD** | → 송신 | **Pin 4 (RXD2)** ← Cnet 수신 |
| **RXD** | ← 수신 | **Pin 7 (TXD2)** → Cnet 송신 |
| **GND** | 접지 | **Pin 5 (SG)** |

> ⚠️ K80S Pin 2/3은 **Loader(Ladder) 전용**, Pin 4/7이 **Cnet 전용**입니다.
> ⚠️ USR-W610의 터미널 블록은 DB9이 아닌 **나사식 단자대**입니다. 전선을 벗겨서 체결하세요.

배선도:
```
  [K80S DB9 Female]          [USR-W610 터미널블록]
  Pin 4 (RXD2/Cnet수신) ──── TXD
  Pin 7 (TXD2/Cnet송신) ──── RXD
  Pin 5 (SG)             ──── GND
```

### 1.3 LED 표시 (매뉴얼 1.2.1)

| LED | 상태 | 의미 |
|-----|------|------|
| **Power** | 켜짐 | 전원 정상 |
| **Work** | 2초 간격 점멸 | 정상 동작 중 |
| **Link** | 켜짐 | WiFi 연결됨 |
| **TXD** | 통신시 점멸 | 데이터 송신 중 (RS232→WiFi) |
| **RXD** | 통신시 점멸 | 데이터 수신 중 (WiFi→RS232) |

---

## 2. USR-W610 초기 설정 (웹UI)

### 2.1 AP 모드로 접속

1. USR-W610에 **전원 연결** (DC 9~36V)
2. **Power LED** 켜짐 확인, **Work LED** 2초 간격 점멸 확인
3. PC/노트북 WiFi 설정에서 **`USR-W610_xxxx`** SSID에 연결 (비밀번호 없음)
4. 브라우저에서 **`http://10.10.100.254`** 접속
5. 로그인: **`admin`** / **`admin`** (매뉴얼 4.1 기본값)

### 2.2 WiFi 설정 (STA 모드)

웹UI → **WiFi Settings** 탭:

| 항목 | 설정값 |
|------|--------|
| **Mode** | **STA** (Station, 클라이언트 모드) |
| **SSID** | 사용중인 공유기 WiFi 이름 |
| **Password** | WiFi 비밀번호 |
| (저장 후 ) | **Restart** |

> 재부팅 후 **Link LED**가 켜지는지 확인. PC도 같은 공유기에 연결하세요.
> 재부팅 후 IP 주소는 DHCP로 자동 할당됨.
> 새 IP 주소 확인 방법: 공유기 DHCP 목록 확인 or 브라우저에서 `http://10.10.100.254` 접속 (AP+STA 모드)

### 2.3 작업 모드 설정 (중요)

웹UI → **Work Mode** 탭:

| 항목 | 설정값 | 설명 |
|------|--------|------|
| **Work Mode** | **Transparent Transmission** | 투명 전송 모드 |
| **Socket A** | **TCP Server** | PC가 접속해 오는 방식 |
| **Port** | **5000** | PC에서 접속할 포트 번호 |
| **Max Connection** | **1** (또는 기본값) | |

> TCP Server 모드: USR-W610이 서버가 되어 PC의 접속을 기다림.
> PC가 먼저 접속 → 이후 데이터는 양방향 투명 전송.

### 2.4 시리얼 포트 설정

웹UI → **Serial Port** 탭 → PLC와 **완전히 일치**해야 함:

| 항목 | 설정값 | 비고 |
|------|--------|------|
| **Baud Rate** | **9600** | K80S 통신 파라미터와 일치 |
| **Data Bits** | **8** | |
| **Stop Bits** | **1** | |
| **Parity** | **None** | |
| **Flow Control** | **NFC** | No Flow Control |

### 2.5 패킹 설정 (중요)

웹UI → **Serial Port** → **Package Method**:

| 항목 | 설정값 |
|------|--------|
| **Time Trigger(ms)** | **10ms** (최소값) |
| **Length Trigger(Bytes)** | **0** (비활성화) |

> **Time Trigger**: 데이터 수신 후 10ms 동안 추가 데이터가 없으면 TCP로 전송.
> K80S Cnet 프로토콜은 요청→응답 방식이라 지연 없이 즉시 전달되어야 함.

### 2.6 설정 저장

- 모든 설정 완료 후 반드시 **Save & Restart**
- 재부팅 후 **Work LED** 정상 점멸 확인

---

## 3. K80S PLC 통신 파라미터 설정 (KGLWIN)

KGLWIN → 파라미터 → 통신 파라미터:

| 항목 | 설정값 |
|------|--------|
| 자국번 | **01** (0~31) |
| 통신속도 | **9600 bps** |
| 데이터 비트 | **8** |
| 패리티 비트 | **None** |
| 정지 비트 | **1** |
| 통신 채널 | **RS232C 널모뎀 또는 RS422/485** |
| 전용 | **슬레이브** |
| 통신허용 | ✅ |

**내장 Cnet 스위치:** K80S 기본유닛 전면 `BUILT IN CNET` 스위치 **ON** 필수

---

## 4. PC 설정 및 실행

### 4.1 config.py 수정

STA 모드(공유기 연결)로 사용시 USR-W610의 **DHCP 할당 IP**를 확인 후 입력:

```python
w610 = USR_W610_Config(
    host='192.168.0.100',    # ← 공유기에서 확인한 USR-W610의 IP
    port=5000,
    timeout=2.0
)
```

AP 모드(직접 연결)로 사용시 IP는 그대로 `10.10.100.254`.

### 4.2 실행

```bash
cd k80s-monitor

# 1회 읽기 (기본 P0~P15)
python plc_monitor.py

# 또는 IP 직접 지정
python plc_monitor.py --host 10.10.100.254 --port 5000

# P0~P7 연속 모니터링
python plc_monitor.py --monitor --start 0 --count 8

# 다른 국번
python plc_monitor.py --station 02 --monitor
```

---

## 5. 문제해결

### 통신 안 될 때 체크리스트

```
□ USR-W610 Power LED 켜짐?
□ USR-W610 Work LED 2초 간격 점멸?
□ USR-W610 Link LED 켜짐? (WiFi 연결됨?)
□ PC와 USR-W610이 같은 네트워크?
□ USR-W610 TCP Server 모드 + 포트 5000?
□ 시리얼 설정 일치? (9600 8N1)
□ Packing Time 10ms?
□ K80S BUILT IN CNET 스위치 ON?
□ K80S 통신 파라미터 일치? (9600 8N1, 슬레이브, 국번01)
□ RS232 배선: K80S Pin4(RXD2)/Pin7(TXD2)/Pin5(GND)?
□ 방화벽에서 5000번 포트 차단 안 함?
```

### 연결 확인 명령어

```bash
# USR-W610 IP로 핑 테스트
ping 10.10.100.254

# 포트 오픈 확인 (연결 가능한지)
python -c "import socket; s=socket.socket(); s.settimeout(3); s.connect(('10.10.100.254',5000)); print('✅ 연결 성공'); s.close()"
```

### 응답 에러 코드 (매뉴얼 8.1.8)

| 코드 | 원인 | 조치 |
|------|------|------|
| 1132 | 잘못된 디바이스 지정 (P/M/L/K/T/C/F/D/S 외) | `%PXnnn` 확인 |
| 7132 | `%` 누락 | 변수명 앞에 `%` 확인 |
| 6050 | BCC 에러 | BCC 계산 검증 |
| 0021 | 명령어 에러 | `r`/`R`/`w`/`W` 만 사용 |

---

## 6. 파일 구조

```
k80s-monitor/
├── plc_monitor.py      # 메인 CLI 앱
├── ksequence.py         # Cnet RSS 프로토콜 모듈
├── config.py            # 설정 (IP, 포트, 국번)
└── README.md            # 이 파일
```
