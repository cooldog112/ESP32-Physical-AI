# ==========================
# 허스키 렌즈를 이용해 인증된 사람이 있으면 LED를 켠다
# LED 2
# ==========================

from machine import Pin, I2C
import time
import struct

# ==========================
# 1. 기본 설정
# ==========================

led = Pin(2, Pin.OUT)
led.off()

i2c = I2C(
    0,
    scl=Pin(22),
    sda=Pin(21),
    freq=50000
)

ADDRESS = 0x32
TARGET_ID = 1

buffer = b""


# ==========================
# 2. 명령 전송
# ==========================

def send_command(command, data=b""):

    global buffer

    buffer = b""

    packet = bytes([
        0x55, 0xAA, 0x11,
        len(data), command
    ]) + data

    checksum = sum(packet) & 0xFF

    packet += bytes([checksum])

    i2c.writeto(ADDRESS, packet)


# ==========================
# 3. 응답 데이터 수신
# ==========================

def receive_packet(timeout=2000):

    global buffer

    start = time.ticks_ms()

    while time.ticks_diff(
        time.ticks_ms(), start
    ) < timeout:

        while len(buffer) >= 2:

            # 패킷 시작 위치 확인
            if buffer[:2] != b"\x55\xAA":
                buffer = buffer[1:]
                continue

            if len(buffer) < 5:
                break

            length = buffer[3]
            total = length + 6

            if len(buffer) < total:
                break

            packet = buffer[:total]

            # 체크섬 검사
            checksum = sum(packet[:-1]) & 0xFF

            if checksum != packet[-1]:
                buffer = buffer[1:]
                continue

            # 처리한 데이터 제거
            buffer = buffer[total:]

            return packet[4], packet[5:-1]

        # 새로운 데이터 수신
        buffer += i2c.readfrom(ADDRESS, 16)

        time.sleep_ms(5)

    raise OSError("응답 시간 초과")


# ==========================
# 4. 연결 확인
# ==========================

def check_connection():

    send_command(0x2C)

    time.sleep_ms(100)

    command, data = receive_packet()

    return command == 0x2E


# ==========================
# 5. 얼굴 인식 데이터 수신
# ==========================

def get_faces():

    send_command(0x21)

    time.sleep_ms(50)

    command, data = receive_packet()

    if command != 0x29 or len(data) != 10:
        raise OSError("잘못된 응답 데이터")

    count, learned, frame, _, _ = \
        struct.unpack("<5H", data)

    faces = []

    for i in range(count):

        command, data = receive_packet()

        if command != 0x2A or len(data) != 10:
            raise OSError("잘못된 얼굴 데이터")

        x, y, w, h, face_id = \
            struct.unpack("<5H", data)

        faces.append(face_id)

    return faces


# ==========================
# 6. 시스템 초기화
# ==========================

print("==========================")
print("AI 얼굴 인식 시스템")
print("==========================")

time.sleep(1)

if ADDRESS not in i2c.scan():
    raise RuntimeError("허스키렌즈 검색 실패")

if not check_connection():
    raise RuntimeError("허스키렌즈 연결 실패")

print("허스키렌즈 연결 성공!")
print("인식 대상 ID:", TARGET_ID)
print("얼굴 인식 시작!")


# ==========================
# 7. 얼굴 인식 및 LED 제어
# ==========================

try:

    while True:

        try:

            faces = get_faces()

            print("--------------------")
            print("인식된 얼굴 ID:", faces)

            if TARGET_ID in faces:

                led.on()
                print("등록된 사람 인식!")
                print("LED ON")

            else:

                led.off()
                print("등록된 사람 없음")
                print("LED OFF")

        except OSError as e:

            led.off()
            print("통신 오류:", e)

        time.sleep(0.2)

finally:

    led.off()
