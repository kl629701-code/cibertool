"""Sistema operativo, privilegios y adaptadores realmente presentes."""
import json
import os
import platform
import shutil
import subprocess
from pathlib import Path


def system():
    if "ANDROID_ARGUMENT" in os.environ or "ANDROID_ROOT" in os.environ:
        return "Android"
    return platform.system()


def is_admin():
    try:
        if system() == "Windows":
            import ctypes
            return bool(ctypes.windll.shell32.IsUserAnAdmin())
        return os.geteuid() == 0
    except (OSError, AttributeError):
        return False


def _out(args):
    try:
        encoding = "oem" if system() == "Windows" else "utf-8"
        r = subprocess.run(args, capture_output=True, text=True, timeout=15, encoding=encoding, errors="replace")
        return r.stdout if r.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError, LookupError):
        return ""


def _pnp(cls):
    text = _out(["powershell", "-NoProfile", "-Command",
                 f"Get-PnpDevice -Class {cls} -PresentOnly | Select-Object FriendlyName,InstanceId,Status | ConvertTo-Json"])
    try:
        data = json.loads(text or "[]")
    except ValueError:
        return []
    return data if isinstance(data, list) else [data]


def wifi_adapters():
    if system() == "Linux":
        return [p.name for p in Path("/sys/class/net").glob("*") if (p / "wireless").exists()]
    if system() == "Windows":
        return [f"{d['FriendlyName']} ({d['Status']})" for d in _pnp("Net")
                if any(k in (d.get("FriendlyName") or "").lower() for k in ("wi-fi", "wireless", "wlan", "802.11"))]
    return []


def bluetooth_adapters():
    if system() == "Linux":
        return [p.name for p in Path("/sys/class/bluetooth").glob("hci*") if ":" not in p.name]
    if system() == "Windows":  # las radios cuelgan de USB/PCI; el resto son dispositivos emparejados
        return [f"{d['FriendlyName']} ({d['Status']})" for d in _pnp("Bluetooth")
                if (d.get("InstanceId") or "").upper().startswith(("USB\\", "PCI\\"))]
    return []


def snapshot():
    return {"sistema": system(), "version": platform.release(), "administrador": is_admin(),
            "adaptadores_wifi": wifi_adapters(), "adaptadores_bluetooth": bluetooth_adapters(),
            "herramientas": {t: bool(shutil.which(t)) for t in
                             ("netsh", "nmcli", "bluetoothctl", "sdptool", "tshark", "caeruleus")}}
