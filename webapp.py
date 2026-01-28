from flask import Flask, render_template, Response
import cv2
import config

app = Flask(__name__)
camera = cv2.VideoCapture(config.RTSP_URL)
camera.set(cv2.CAP_PROP_BUFFERSIZE, 1)  # Chống delay


def generate_frames():
    while True:
        success, frame = camera.read()
        if not success:
            break
        else:
            # Resize nhẹ cho điện thoại load nhanh
            frame = cv2.resize(frame, (640, 360))

            # Chuyển ảnh thành dạng streaming
            ret, buffer = cv2.imencode('.jpg', frame)
            frame = buffer.tobytes()

            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')


@app.route('/')
def index():
    # Giao diện web đơn giản
    return """
    <html>
      <head>
        <title>Camera An Ninh AI</title>
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <style>
            body { text-align: center; background-color: #222; color: white; font-family: sans-serif; }
            h1 { color: #00ff00; }
            img { width: 100%; max-width: 640px; border: 2px solid #00ff00; }
        </style>
      </head>
      <body>
        <h1> CAMERA GIÁM SÁT</h1>
        <img src="/video_feed">
        <br><br>
        <p>Hệ thống đang chạy trên Laptop...</p>
      </body>
    </html>
    """


@app.route('/video_feed')
def video_feed():
    return Response(generate_frames(), mimetype='multipart/x-mixed-replace; boundary=frame')


if __name__ == "__main__":
    # host='0.0.0.0' để điện thoại cùng wifi có thể truy cập được
    app.run(host='0.0.0.0', port=5000, debug=False)