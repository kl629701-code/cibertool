"""Medición real de latencia y pérdida de paquetes con ping (sin dependencias)."""
import platform
import re
import subprocess

from android_native import runtime
from android_native import wifi as android_wifi


def default_gateway():
    if runtime.is_android():
        try:
            return android_wifi.network_info()["gateway"]
        except RuntimeError:
            return None
    system = platform.system()
    try:
        if system == "Windows":
            out = subprocess.run(["ipconfig"], capture_output=True, text=True,
                                 encoding="oem", errors="replace", timeout=10).stdout
            m = re.search(r"(?:Gateway|Puerta de enlace)[^:\r\n]*:\s*(\d+\.\d+\.\d+\.\d+)", out, re.IGNORECASE)
        else:
            out = subprocess.run(["ip", "route"], capture_output=True, text=True, timeout=10).stdout
            m = re.search(r"default via (\S+)", out)
        return m.group(1) if m else None
    except (OSError, subprocess.SubprocessError):
        return None


def ping(host, count=4):
    system = platform.system()
    args = ["ping", "-n" if system == "Windows" else "-c", str(count),
            "-w" if system == "Windows" else "-W", "2000" if system == "Windows" else "2", host]
    out = subprocess.run(args, capture_output=True, text=True, timeout=count * 3 + 5,
                         encoding="utf-8", errors="replace")
    text = out.stdout + out.stderr
    loss = re.search(r"(\d+)%", text)
    avg = (re.search(r"(?:Media|Average)\s*=\s*(\d+)\s*ms", text)
           or re.search(r"=\s*[\d.]+/([\d.]+)/", text))  # Linux: min/avg/max
    return {"host": host, "ok": out.returncode == 0,
            "perdida_pct": int(loss.group(1)) if loss else None,
            "latencia_ms": round(float(avg.group(1))) if avg else None, "crudo": text.strip()}
