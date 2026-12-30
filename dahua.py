"""Local Dahua RTSP input for the browser detector."""
from subprocess import Popen, PIPE, DEVNULL
from urllib.parse import quote


def camera_command(settings):
    from imageio_ffmpeg import get_ffmpeg_exe

    password = settings.get("CAMERA_PASSWORD", "")
    if not password:
        raise ValueError("Set CAMERA_PASSWORD in the project .env file first.")
    user = quote(settings.get("CAMERA_USERNAME", "admin"), safe="")
    host = settings.get("CAMERA_IP", "192.168.1.108")
    port = int(settings.get("CAMERA_PORT", "554"))
    channel = int(settings.get("CAMERA_CHANNEL", "1"))
    subtype = int(settings.get("CAMERA_SUBTYPE", "1"))
    url = (f"rtsp://{user}:{quote(password, safe='')}@{host}:{port}/cam/realmonitor"
           f"?channel={channel}&subtype={subtype}")
    return [get_ffmpeg_exe(), "-nostdin", "-loglevel", "error", "-rtsp_transport", "tcp",
            "-timeout", "8000000", "-i", url, "-an", "-vf", "scale=min(1280\\,iw):-2",
            "-fpsmax", "30", "-q:v", "4", "-c:v", "mjpeg", "-f", "image2pipe", "pipe:1"]


def stream_camera(handler, command):
    # Do not log FFmpeg diagnostics: they can contain the authenticated URL.
    with Popen(command, stdout=PIPE, stderr=DEVNULL, stdin=DEVNULL) as process:
        try:
            chunk = process.stdout.read1(65536)
            if not chunk:
                handler.send_error(502, "Check camera connection, credentials and channel")
                return
            handler.send_response(200)
            handler.send_header("Content-Type", "application/octet-stream")
            handler.send_header("Cache-Control", "no-store")
            handler.send_header("Cross-Origin-Resource-Policy", "same-origin")
            handler.end_headers()
            while chunk:
                handler.wfile.write(chunk)
                chunk = process.stdout.read1(65536)
        except ConnectionError:
            pass
        finally:
            if process.poll() is None:
                process.kill()
