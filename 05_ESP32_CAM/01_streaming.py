
import network
import socket
import time
import gc

from camera import Camera, PixelFormat, FrameSize

# =====================================
# 1. 카메라 초기화
# =====================================

print("카메라 초기화 시작")

cam = Camera(
    pixel_format=PixelFormat.JPEG,
    frame_size=FrameSize.QVGA,
    xclk_freq=20000000,
    fb_count=1
)

time.sleep(2)

print("카메라 초기화 완료")

# =====================================
# 2. Wi-Fi AP 생성
# =====================================

SSID = "ESP32_CAM"
PASSWORD = "12345678"

sta = network.WLAN(network.STA_IF)
sta.active(False)

ap = network.WLAN(network.AP_IF)
ap.active(True)

ap.config(
    essid=SSID,
    password=PASSWORD,
    authmode=network.AUTH_WPA2_PSK
)

while not ap.active():
    time.sleep(0.1)

ip = ap.ifconfig()[0]

print("Wi-Fi AP 생성 완료")
print("Wi-Fi 이름:", SSID)
print("비밀번호:", PASSWORD)
print("접속 주소: http://" + ip)

# =====================================
# 3. 웹페이지 구성
# =====================================

html = """<!DOCTYPE html>
<html lang="ko">
<head>
    <meta charset="UTF-8">
    <meta name="viewport"
          content="width=device-width, initial-scale=1.0">

    <title>ESP32-CAM Live</title>

    <style>
        body {
            margin: 0;
            padding: 20px;
            background: #0f172a;
            color: white;
            font-family: Arial, sans-serif;
            text-align: center;
        }

        .container {
            max-width: 800px;
            margin: auto;
        }

        .camera-box {
            background: #1e293b;
            border-radius: 15px;
            padding: 20px;
        }

        img {
            width: 100%;
            max-width: 640px;
            border-radius: 10px;
        }

        .status {
            color: #4ade80;
            font-weight: bold;
        }

        button {
            background: #2563eb;
            color: white;
            border: none;
            border-radius: 8px;
            padding: 12px 20px;
            margin: 10px 5px;
            font-size: 16px;
            cursor: pointer;
        }

        .stop {
            background: #dc2626;
        }

        .info {
            color: #94a3b8;
            font-size: 14px;
        }
    </style>
</head>

<body>
<div class="container">

    <h1>ESP32-CAM LIVE</h1>
    <p id="status" class="status">LIVE STREAMING</p>

    <div class="camera-box">
        <img id="camera" src="/stream">
    </div>

    <button onclick="startCamera()">
        영상 시작
    </button>

    <button class="stop" onclick="stopCamera()">
        영상 정지
    </button>

    <p class="info">
        OV5640 | QVGA 320 x 240 | MJPEG
    </p>

</div>

<script>
    function startCamera() {
        document.getElementById("camera").src =
            "/stream?t=" + Date.now();

        document.getElementById("status").innerText =
            "LIVE STREAMING";
    }

    function stopCamera() {
        document.getElementById("camera")
            .removeAttribute("src");

        document.getElementById("status").innerText =
            "STOPPED";
    }
</script>

</body>
</html>
"""

# =====================================
# 4. 데이터 전송 함수
# =====================================

def send_all(client, data):
    view = memoryview(data)

    while len(view):
        sent = client.send(view)

        if not sent:
            raise OSError("Connection closed")

        view = view[sent:]


# =====================================
# 5. 실시간 영상 전송 함수
# =====================================

def stream_camera(client):

    header = (
        "HTTP/1.1 200 OK\r\n"
        "Content-Type: multipart/x-mixed-replace; "
        "boundary=frame\r\n"
        "Cache-Control: no-cache\r\n"
        "Connection: close\r\n"
        "\r\n"
    )

    send_all(client, header.encode())

    print("영상 스트리밍 시작")

    frame_count = 0

    while True:

        # 카메라 이미지 촬영
        frame = cam.capture()

        if not frame:
            time.sleep_ms(50)
            continue

        try:
            # 이미지 헤더 생성
            frame_header = (
                "--frame\r\n"
                "Content-Type: image/jpeg\r\n"
                "Content-Length: {}\r\n"
                "\r\n"
            ).format(len(frame))

            # 이미지 전송
            send_all(client, frame_header.encode())
            send_all(client, frame)
            send_all(client, b"\r\n")

        finally:
            # 카메라 프레임 버퍼 반환
            cam.free_buffer()

        frame_count += 1

        if frame_count % 30 == 0:
            gc.collect()

        # 영상 전송 간격
        time.sleep_ms(100)


# =====================================
# 6. 웹서버 생성
# =====================================

server = socket.socket()

server.setsockopt(
    socket.SOL_SOCKET,
    socket.SO_REUSEADDR,
    1
)

server.bind(("0.0.0.0", 80))
server.listen(2)

print("웹서버 실행 완료")
print("클라이언트 접속 대기 중...")

# =====================================
# 7. 클라이언트 요청 처리
# =====================================

try:

    while True:

        client, addr = server.accept()

        print("클라이언트 접속:", addr)

        try:
            client.settimeout(5)

            request = client.recv(1024)

            if not request:
                continue

            path = request.split(b" ")[1]

            # 영상 스트리밍 요청
            if path.startswith(b"/stream"):

                stream_camera(client)

            # 메인 웹페이지 요청
            elif path == b"/":

                body = html.encode("utf-8")

                header = (
                    "HTTP/1.1 200 OK\r\n"
                    "Content-Type: text/html; charset=utf-8\r\n"
                    "Content-Length: {}\r\n"
                    "Connection: close\r\n"
                    "\r\n"
                ).format(len(body))

                send_all(client, header.encode())
                send_all(client, body)

            else:
                send_all(
                    client,
                    b"HTTP/1.1 404 Not Found\r\n"
                    b"Content-Length: 0\r\n"
                    b"Connection: close\r\n\r\n"
                )

        except OSError as e:
            print("연결 종료:", e)

        except Exception as e:
            print("오류:", e)

        finally:
            client.close()
            gc.collect()

finally:
    server.close()
    print("웹서버 종료")

