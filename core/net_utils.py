"""LAN address and single-use QR codes."""
import io
import socket

from core.auth import pairing
from core.config import HTTP_PORT, HTTP_SCHEME


def get_local_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as route:
            route.connect(("8.8.8.8", 80))
            return route.getsockname()[0]
    except OSError:
        print("Network unreachable. Using loopback (127.0.0.1)")
        return "127.0.0.1"


LOCAL_IP = get_local_ip()


def get_pairing_url(*, desktop=False):
    return f"{HTTP_SCHEME}://{LOCAL_IP}:{HTTP_PORT}/remote#pair={pairing.issue(desktop=desktop)}"


def get_qr_svg_data(*, desktop=False, url=None) -> bytes:
    """Generate an expiring, single-use QR code."""
    import qrcode
    import qrcode.image.svg

    qr = qrcode.QRCode(border=2, box_size=10, image_factory=qrcode.image.svg.SvgPathImage)
    qr.add_data(url or get_pairing_url(desktop=desktop))
    buf = io.BytesIO()
    qr.make_image().save(buf)
    return buf.getvalue()
