from machine import Pin, SPI
from mfrc522 import MFRC522
import time

# SPI 통신 설정
spi = SPI(
    2,
    baudrate=1000000,
    polarity=0,
    phase=0,
    sck=Pin(18),
    mosi=Pin(23),
    miso=Pin(19)
)

# RFID 모듈 초기화
rfid = MFRC522(
    spi=spi,
    gpioRst=27,
    gpioCs=5
)

print("========================")
print("RFID 카드 인식 시스템")
print("========================")

# RC522 칩 버전 확인
version = rfid._rreg(0x37)

print("RC522 Version:", hex(version))
print("RFID 초기화 완료!")
print("카드를 가까이 가져오세요.")

while True:

    # RFID 카드 검색
    status, tag_type = rfid.request(rfid.REQIDL)

    if status == rfid.OK:

        # 카드 UID 읽기
        status, uid = rfid.anticoll()

        if status == rfid.OK:

            card_uid = "".join(
                "%02X" % x for x in uid[:4]
            )

            print("------------------------")
            print("카드 인식 성공!")
            print("UID:", card_uid)
            print("원본 데이터:", list(uid))

            time.sleep(1)

    time.sleep_ms(100)
