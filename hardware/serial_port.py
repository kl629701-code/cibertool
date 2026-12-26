"""Puerto serie: USB Host en Android, pyserial en escritorio."""
import time

from android_native import devices, runtime

BAUDS = (9600, 19200, 38400, 57600, 115200, 230400, 460800, 921600)


def list_ports():
    if runtime.is_android():
        return [(d["name"], f"{d['vendor']:04x}:{d['product']:04x} {d['driver'] or 'sin driver serie'}")
                for d in devices.usb_devices()]
    from serial.tools import list_ports as lp
    return [(p.device, p.description) for p in lp.comports()]


def exchange(port, baud=115200, text="", seconds=5):
    """Envía una línea opcional y devuelve lo recibido."""
    if not port:
        raise ValueError("Escribí el puerto (ver 'Listar puertos').")
    if baud not in BAUDS:
        raise ValueError(f"Velocidad no admitida. Usá una de {BAUDS}.")
    if len(text) > 200:
        raise ValueError("Texto demasiado largo (máximo 200).")
    if runtime.is_android():
        raw = devices.usb_exchange(port, baud, text, seconds)
    else:
        import serial
        with serial.Serial(port, baud, timeout=0.25, write_timeout=2) as link:
            if text:
                link.write((text + "\n").encode())
            data, end = bytearray(), time.time() + seconds
            while time.time() < end and len(data) < 16000:
                data += link.read(link.in_waiting or 1)
        raw = data.decode(errors="replace")
    return [line.strip() for line in raw.splitlines() if line.strip()][:200]


def read_lines(port, baud=115200, seconds=5):
    return exchange(port, baud, "", seconds)
