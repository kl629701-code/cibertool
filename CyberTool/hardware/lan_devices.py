"""Lista de dispositivos en la propia LAN a partir de la tabla ARP del sistema.

Lectura pasiva (arp -a): no escanea redes ajenas, solo lo que el equipo
ya tiene en su caché por haber hablado con esos dispositivos.
"""
import platform
import re
import subprocess

from android_native import runtime


def scan():
    if runtime.is_android() and runtime.sdk() >= 29:
        raise RuntimeError("Android 10 o superior no permite leer la tabla ARP. Mirá los clientes en el router.")
    system = platform.system()
    try:
        out = subprocess.run(["arp", "-a"], capture_output=True, text=True, timeout=10,
                             encoding="utf-8", errors="replace").stdout
    except (OSError, subprocess.SubprocessError) as error:
        raise RuntimeError(f"No se pudo leer la tabla ARP: {error}") from None
    pattern = (r"([\d.]+)\s+([0-9a-fA-F-]{17})" if system == "Windows"
               else r"\(([\d.]+)\) at ([0-9a-fA-F:]{17})")
    devices = []
    for m in re.finditer(pattern, out):
        ip, mac = m.group(1), m.group(2).replace("-", ":").lower()
        if mac == "ff:ff:ff:ff:ff:ff":
            continue
        devices.append({"ip": ip, "mac": mac})
    return devices
