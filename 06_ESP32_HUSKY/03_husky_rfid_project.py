from machine import Pin, I2C, SPI
from mfrc522 import MFRC522
import time
import struct


# =================================
# 1. 사용자 설정
# =================================

# 등록된 RFID 카드 및 태그
VALID_UIDS = [
    "024C0B07",
    "CD2C3307"
]

# 등록된 얼굴 ID
TARGET_ID = 1

# 얼굴 인증 제한 시간(ms)
FACE_TIMEOUT = 5000

# 인증 성공 시 LED 점등 시간(ms)
LED_TIME = 3000


# =================================
# 2. LED 설정
# =================================

led = Pin(2, Pin.OUT)
led.off()


# =================================
# 3. 허스키렌즈 I2C 설정
# =================================

i2c = I2C(
    0,
    scl=Pin(22),
    sda=Pin(21),
    freq=50000
)

ADDRESS = 0x32
buffer = b""


# =================================
# 4. RFID SPI 설정
# =================================

spi = SPI(
    2,
    baudrate=1000000,
    polarity=0,
    phase=0,
    sck=Pin(18),
    mosi=Pin(23),
    miso=Pin(19)
)

rfid = MFRC522(
    spi=spi,
    gpioRst=27,
    gpioCs=5
)


# =================================
# 5. 허스키렌즈 명령 전송
# =================================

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


# =================================
# 6. 허스키렌즈 응답 수신
# =================================

def receive_packet(timeout=1000):

    global buffer

    start = time.ticks_ms()

    while time.ticks_diff(
        time.ticks_ms(), start
    ) < timeout:

        while len(buffer) >= 2:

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

            checksum = sum(packet[:-1]) & 0xFF

            if checksum != packet[-1]:
                buffer = buffer[1:]
                continue

            buffer = buffer[total:]

            return packet[4], packet[5:-1]

        buffer += i2c.readfrom(ADDRESS, 16)

        time.sleep_ms(5)

    raise OSError("허스키렌즈 응답 시간 초과")


# =================================
# 7. 허스키렌즈 연결 확인
# =================================

def check_connection():

    send_command(0x2C)

    time.sleep_ms(100)

    command, data = receive_packet()

    return command == 0x2E


# =================================
# 8. 얼굴 ID 가져오기
# =================================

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


# =================================
# 9. RFID UID 읽기
# =================================

def read_rfid():

    status, tag_type = rfid.request(
        rfid.REQIDL
    )

    if status == rfid.OK:

        status, uid = rfid.anticoll()

        if status == rfid.OK:

            card_uid = "".join(
                "%02X" % x for x in uid[:4]
            )

            return card_uid

    return None


# =================================
# 10. 얼굴 인증
# =================================

def authenticate_face():

    start = time.ticks_ms()

    print("얼굴 인증을 시작합니다.")
    print("카메라를 바라보세요.")

    while time.ticks_diff(
        time.ticks_ms(), start
    ) < FACE_TIMEOUT:

        try:

            faces = get_faces()

            print("인식된 얼굴 ID:", faces)

            elapsed = time.ticks_diff(
                time.ticks_ms(), start
            )

            if elapsed >= FACE_TIMEOUT:
                return False

            if TARGET_ID in faces:

                print("얼굴 인증 성공!")

                return True

        except OSError as e:

            print("얼굴 인식 오류:", e)

        time.sleep_ms(200)

    print("얼굴 인증 시간 초과!")

    return False


# =================================
# 11. 시스템 초기화
# =================================

print("============================")
print("AI RFID 이중 인증 시스템")
print("============================")

time.sleep(1)

if ADDRESS not in i2c.scan():
    raise RuntimeError("허스키렌즈 검색 실패")

if not check_connection():
    raise RuntimeError("허스키렌즈 연결 실패")

print("허스키렌즈 연결 성공!")

version = rfid._rreg(0x37)

print("RC522 Version:", hex(version))

if version in (0x00, 0xFF):
    raise RuntimeError("RFID 통신 실패")

print("RFID 초기화 완료!")

print("등록된 UID:", VALID_UIDS)
print("등록된 얼굴 ID:", TARGET_ID)

print("============================")
print("RFID 카드를 태그하세요.")


# =================================
# 12. 메인 프로그램
# =================================

try:

    while True:

        led.off()

        try:

            uid = read_rfid()

            if uid is not None:

                print("----------------------------")
                print("RFID UID:", uid)

                # RFID 인증
                if uid in VALID_UIDS:

                    print("RFID 인증 성공!")

                    # 얼굴 인증
                    if authenticate_face():

                        print("============================")
                        print("최종 인증 성공!")
                        print("LED ON")
                        print("============================")

                        led.on()

                        time.sleep_ms(LED_TIME)

                        led.off()

                    else:

                        print("최종 인증 실패!")
                        led.off()

                else:

                    print("등록되지 않은 RFID입니다.")
                    print("RFID 인증 실패!")

                    led.off()

                # 같은 카드의 반복 인증 방지
                print("카드를 제거하세요.")

                absent_count = 0

                while absent_count < 5:

                    if read_rfid() is None:
                        absent_count += 1
                    else:
                        absent_count = 0

                    time.sleep_ms(100)

                print("----------------------------")
                print("RFID 카드를 태그하세요.")

        except OSError as e:

            led.off()
            print("통신 오류:", e)

            time.sleep_ms(500)

        time.sleep_ms(100)

finally:

    led.off()
