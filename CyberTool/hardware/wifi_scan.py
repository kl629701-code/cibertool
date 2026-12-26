"""Escaneo pasivo de redes Wi-Fi visibles.

Usa APIs/comandos del SO (Windows netsh, Linux NetworkManager/nmcli).
No activa modo monitor, no captura tráfico ajeno ni inyecta tramas.
RSSI en dBm solo se informa si el backend lo entrega; porcentaje no se
convierte en dBm porque sería una estimación engañosa.
"""
import platform
import re
import subprocess

from android_native import runtime
from android_native import wifi as android_wifi


class WifiScanError(RuntimeError):
    pass


def frequency_from_channel(channel, band=None):
    if not channel:
        return None
    if 1 <= channel <= 13:
        return 2407 + channel * 5
    if channel == 14:
        return 2484
    if 32 <= channel <= 177:
        return 5000 + channel * 5
    if 1 <= channel <= 233 and band == "6 GHz":
        return 5950 + channel * 5
    return None


def band_from_channel(channel):
    if channel is None:
        return "?"
    if 1 <= channel <= 14:
        return "2.4 GHz"
    if 32 <= channel <= 177:
        return "5 GHz"
    return "?"


def band_from_freq_mhz(freq):
    if freq is None:
        return "?"
    if freq < 3000:
        return "2.4 GHz"
    if freq < 5925:
        return "5 GHz"
    return "6 GHz"


def _run(args):
    # netsh escribe en la página de códigos OEM (en español, "Señal" se rompe con UTF-8)
    encoding = "oem" if platform.system() == "Windows" else "utf-8"
    return subprocess.run(args, capture_output=True, text=True, timeout=20,
                          encoding=encoding, errors="replace")


def scan():
    if runtime.is_android():
        return android_wifi.scan()
    system = platform.system()
    if system == "Windows":
        return _scan_windows()
    if system == "Linux":
        return _scan_linux()
    raise WifiScanError(f"Escaneo nativo no implementado para {system}. En Android hace falta un puente Java/Kotlin con permisos Wi-Fi; no se simula.")


def _network(ssid, auth=None, cipher=None):
    return {"ssid": ssid or "(oculto)", "bssid": None, "channel": None, "frequency_mhz": None,
            "rssi_pct": None, "rssi_dbm": None, "band": "?", "auth": auth, "cipher": cipher}


def parse_netsh(text):
    """Una fila por BSSID. auth/cipher quedan en None si netsh no los informa."""
    groups, group = [], None
    for line in text.splitlines():
        line = line.strip()
        if m := re.match(r"SSID \d+\s*:\s*(.*)", line):
            group = {"base": _network(m.group(1)), "aps": []}
            groups.append(group)
            continue
        if group is None:
            continue
        current = group["aps"][-1] if group["aps"] else group["base"]
        if m := re.match(r"BSSID \d+\s*:\s*(.*)", line):
            group["aps"].append(dict(group["base"], bssid=m.group(1)))
        elif m := re.match(r"(?:Authentication|Autenticaci.n)\s*:\s*(.*)", line, re.I):
            group["base"]["auth"] = m.group(1)
        elif m := re.match(r"(?:Encryption|Cifrado)\s*:\s*(.*)", line, re.I):
            group["base"]["cipher"] = m.group(1)
        elif m := re.match(r"(?:Signal|Se.al)\s*:\s*(\d+)\s*%", line, re.I):
            current["rssi_pct"] = int(m.group(1))
        elif m := re.match(r"(?:Band|Banda)\s*:\s*([\d.,]+)\s*GHz", line, re.I):
            current["band"] = m.group(1).replace(",", ".") + " GHz"
        elif m := re.match(r"(?:Channel|Canal)\s*:\s*(\d+)", line, re.I):
            current["channel"] = int(m.group(1))
    networks = [n for g in groups for n in (g["aps"] or [g["base"]])]
    for n in networks:
        if n["band"] == "?":
            n["band"] = band_from_channel(n["channel"])
        n["frequency_mhz"] = frequency_from_channel(n["channel"], n["band"])
        if n["band"] == "6 GHz" and n["channel"]:
            n["frequency_mhz"] = 5950 + n["channel"] * 5
    return networks


def _scan_windows():
    out = _run(["netsh", "wlan", "show", "networks", "mode=bssid"])
    if out.returncode != 0:
        raise WifiScanError((out.stderr or out.stdout).strip()
                            or "netsh falló. ¿Hay un adaptador activo y permiso de ubicación?")
    return parse_netsh(out.stdout)


def _scan_linux():
    out = _run(["nmcli", "-t", "--escape", "yes", "-f", "SSID,BSSID,CHAN,FREQ,SIGNAL,SECURITY",
                "dev", "wifi", "list", "--rescan", "yes"])
    if out.returncode != 0:
        raise WifiScanError(out.stderr.strip() or "nmcli falló. ¿Está instalado NetworkManager?")
    networks = []
    for line in out.stdout.splitlines():
        # nmcli escapa ':' como '\:' (incluso dentro del BSSID)
        line = line.replace("\\:", ":").replace("\\\\", "\\")
        match = re.match(r"^(.*?):([0-9A-Fa-f]{2}(?::[0-9A-Fa-f]{2}){5}):(\d+):(\d+)(?: MHz)?:(\d+)(?::(.*))?$", line)
        if not match:
            continue
        ssid, bssid, chan, freq, signal, security = match.groups()
        n = _network(ssid)
        if security is not None:
            n["auth"] = security if security not in ("", "--") else "Open"
        n.update(bssid=bssid, channel=int(chan), frequency_mhz=int(freq) or None,
                 rssi_pct=int(signal), band=band_from_freq_mhz(int(freq) or None))
        networks.append(n)
    return networks
