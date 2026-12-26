"""Adaptadores de herramientas de terceros. No se copia código suyo: API, proceso o archivo."""
import base64
import csv
import json
import os
import re
import urllib.parse
import urllib.request

from ..permissions.authorization import require, normalize_target
from ..risk_analysis.findings import Finding
from .base import Engine, EngineError, AVAILABLE, UNAVAILABLE
from .native import run

GH = "https://github.com/"
DESKTOP = ("Windows", "Linux", "Darwin")


def _local_json(url, headers):
    """GET de solo lectura, limitado a este equipo para no enviar credenciales afuera."""
    parts = urllib.parse.urlparse(url)
    if parts.hostname not in ("127.0.0.1", "localhost", "::1"):
        raise EngineError("Por seguridad la API debe estar en 127.0.0.1 (usá un túnel SSH si es remota).")

    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args, **kwargs):
            return None
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect)
    try:
        with opener.open(urllib.request.Request(url, headers=headers), timeout=10) as r:
            return json.load(r)
    except (OSError, ValueError) as error:
        raise EngineError(f"No se pudo leer la API local: {error}")


def _network(ssid, bssid, channel, auth, signal_dbm=None):
    band = "?" if not channel else "2.4 GHz" if channel <= 14 else "5 GHz"
    return {"ssid": ssid or "(oculto)", "bssid": bssid, "channel": channel, "frequency_mhz": None,
            "rssi_pct": None, "rssi_dbm": signal_dbm, "band": band, "auth": auth, "cipher": None}


class Kismet(Engine):
    id, name, technology, mode = "kismet", "Kismet (API)", "ambas", "API REST local, solo lectura"
    url, license, platforms = GH + "kismetwireless/kismet", "GPL-2.0", ("Windows", "Linux", "Darwin")
    needs = "Servidor Kismet en marcha (Linux, o WSL con fuente remota) y variable KISMET_API_KEY."

    def extra_status(self):
        return (AVAILABLE if os.getenv("KISMET_API_KEY") else UNAVAILABLE), self.needs

    def devices(self):
        self.ready()
        data = _local_json(os.getenv("KISMET_URL", "http://127.0.0.1:2501") + "/devices/views/all/devices.json",
                           {"Cookie": "KISMET=" + os.environ["KISMET_API_KEY"]})
        return self.parse(data)

    @staticmethod
    def parse(data):
        wifi, bt = [], []
        for d in data:
            get = lambda k: d.get("kismet.device.base." + k)
            signal = (get("signal") or {}).get("kismet.common.signal.last_signal") or None
            phy = get("phyname") or ""
            if phy == "IEEE802.11" and "AP" in (get("type") or ""):
                channel = re.match(r"\d+", str(get("channel") or ""))
                wifi.append(_network(get("name"), get("macaddr"), int(channel[0]) if channel else None,
                                     get("crypt"), signal))
            elif phy in ("Bluetooth", "BTLE"):
                bt.append({"address": get("macaddr"), "name": get("name") or "(sin nombre)",
                           "type": phy, "rssi": signal, "services": []})
        return wifi, bt


class Bettercap(Engine):
    id, name, technology, mode = "bettercap", "Bettercap (API)", "ambas", "API REST local, solo GET"
    url, license, platforms = GH + "bettercap/bettercap", "GPL-3.0", DESKTOP
    needs = ("api.rest activo en 127.0.0.1:8081 y variables BETTERCAP_USER / BETTERCAP_PASS. "
             "CyberTool no envía comandos.")

    def extra_status(self):
        ok = os.getenv("BETTERCAP_USER") and os.getenv("BETTERCAP_PASS")
        return (AVAILABLE if ok else UNAVAILABLE), self.needs

    def devices(self):
        self.ready()
        token = base64.b64encode(f"{os.environ['BETTERCAP_USER']}:{os.environ['BETTERCAP_PASS']}".encode())
        return self.parse(_local_json("http://127.0.0.1:8081/api/session",
                                      {"Authorization": "Basic " + token.decode()}))

    @staticmethod
    def parse(data):
        wifi = [_network(a.get("hostname"), a.get("mac"), a.get("channel"),
                         a.get("encryption"), a.get("rssi"))
                for a in (data.get("wifi") or {}).get("aps", [])]
        bt = [{"address": d.get("mac"), "name": d.get("name") or "(sin nombre)", "type": "BLE",
               "rssi": d.get("rssi"), "services": []} for d in (data.get("ble") or {}).get("devices", [])]
        return wifi, bt


class Aircrack(Engine):
    id, name, technology, mode = "aircrack", "Aircrack-ng (importar CSV)", "wifi", "archivo airodump-ng"
    url, license = GH + "aircrack-ng/aircrack-ng", "GPL-2.0"
    platforms = ("Windows", "Linux", "Darwin", "Android")
    needs = "Solo importa el CSV; no ejecuta airmon, aireplay ni aircrack."

    @staticmethod
    def parse_csv(text):
        networks, header = [], None
        for row in csv.reader(text.splitlines(), skipinitialspace=True):
            row = [c.strip() for c in row]
            if row and row[0] == "Station MAC":
                break  # no se guardan clientes (datos personales)
            if row and row[0] == "BSSID":
                header = row
            elif header and len(row) >= len(header):
                r = dict(zip(header, row))
                essid = ",".join(row[header.index("ESSID"):len(row) - 1]).strip()
                channel, power = int(r.get("channel") or 0), int(r.get("Power") or 0)
                auth = f"{r.get('Privacy', '')} {r.get('Authentication', '')}".strip()
                n = _network(essid, r["BSSID"], channel if channel > 0 else None, auth or None,
                             power if power < -1 else None)
                n["cipher"] = r.get("Cipher") or None
                if r.get("Privacy") == "OPN":
                    n["auth"] = "OPN"
                networks.append(n)
        if header is None:
            raise EngineError("No es un CSV de airodump-ng.")
        return networks


class PcapAnalyzer(Engine):
    """PyShark es un envoltorio de tshark; se llama a tshark directo para no mezclar asyncio con Kivy."""
    id, name, technology, mode = "pcap", "Capturas (tshark)", "wifi", "proceso, solo archivos"
    url, license, platforms, tool = GH + "KimiNewt/pyshark", "tshark GPL-2.0 (PyShark MIT)", DESKTOP, "tshark"
    needs = "Instalar Wireshark/tshark."
    FIELDS = ("frame.time_epoch", "wlan.fc.type_subtype", "wlan.bssid", "wlan.rsn.capabilities.mfpc")

    def analyze(self, path):
        self.ready()
        args = ["tshark", "-n", "-r", os.path.abspath(path), "-T", "fields", "-E", "separator=|",
                "-Y", "wlan.fc.type_subtype in {8, 10, 12}"]
        for field in self.FIELDS:
            args += ["-e", field]
        return self.rules(run(args, timeout=120))

    @staticmethod
    def rules(text):
        events, no_pmf = {}, set()
        for line in text.splitlines():
            parts = line.split("|")
            if len(parts) != 4:
                continue
            stamp, subtype, bssid, mfpc = parts
            kind = int(subtype, 0)
            if kind in (10, 12):
                events.setdefault(bssid, []).append(float(stamp))
            elif kind == 8 and mfpc.lower() in ("0", "false"):
                no_pmf.add(bssid)
        findings = []
        for bssid, times in events.items():
            times.sort()
            peak = start = 0
            for end, t in enumerate(times):
                while t - times[start] > 10:
                    start += 1
                peak = max(peak, end - start + 1)
            if peak >= 20:
                findings.append(Finding(
                    "Ráfaga de desautenticación/desasociación", "Wi-Fi", bssid,
                    "Muchas tramas de desconexión en poco tiempo.",
                    f"{peak} tramas en 10 s ({len(times)} en total)", "Media",
                    "Posible intento de desconectar clientes.",
                    "Activar PMF (802.11w), usar WPA3 y revisar el origen.", "Medio",
                    falsos_positivos="Reinicio del router, itinerancia o balanceo de banda."))
        for bssid in sorted(no_pmf):
            findings.append(Finding(
                "PMF no anunciado", "Wi-Fi", bssid, "El beacon indica que no admite tramas protegidas.",
                "wlan.rsn.capabilities.mfpc = 0", "Alta",
                "Las tramas de gestión pueden falsificarse.", "Activar PMF si los clientes lo admiten.", "Bajo"))
        return findings


class Caeruleus(Engine):
    id, name, technology, mode = "caeruleus", "Caeruleus (check-auth)", "bluetooth", "proceso, prueba activa"
    url, license, platforms, tool = GH + "praetorian-inc/caeruleus", "Apache-2.0", ("Linux",), "caeruleus"
    needs = "go install github.com/praetorian-inc/caeruleus/cmd/caeruleus@latest (BlueZ)."

    def assess(self, address, authorization):
        require(authorization, address)
        self.ready()
        # Sin --probe-write ni fuzz: solo comprueba qué se lee sin emparejar
        out = run(["caeruleus", "assess", "check-auth", "-b", normalize_target(address), "-o", "json"], 120)
        try:
            return self.parse(json.loads(out))
        except ValueError:
            raise EngineError("Caeruleus no devolvió JSON; probá 'caeruleus doctor'.")

    @staticmethod
    def parse(data):
        levels = {"info": "Informativo", "low": "Bajo", "medium": "Medio", "high": "Alto", "critical": "Crítico"}
        return [Finding(
            f.get("title", "Hallazgo"), "BLE", data.get("address", "?"),
            "Resultado de Caeruleus assess check-auth.",
            # no se guarda el valor leído: puede contener secretos
            f"handle={f.get('handle')} uuid={f.get('uuid')} (valor omitido)", "Media",
            "Según el dato expuesto.", "Exigir emparejamiento cifrado para esa característica.",
            levels.get(str(f.get("severity")).lower(), "Informativo"),
            Caeruleus.url) for f in data.get("findings") or []]


class BudsAudit(Engine):
    id, name, technology, mode = "buds_audit", "buds-audit (importar JSON)", "bluetooth", "archivo de --assess"
    url, license = GH + "SpiritualMachines/buds-audit", "MIT"
    platforms = ("Windows", "Linux", "Darwin", "Android")
    needs = ("Ejecutalo en Linux sobre tus auriculares: python buds_audit.py --assess --target MAC "
             "--json r.json, y después importá r.json.")

    @staticmethod
    def parse(data):
        levels = {"info": "Informativo", "low": "Bajo", "medium": "Medio", "high": "Alto", "critical": "Crítico"}
        return [Finding(
            f.get("flag_id", "Hallazgo"), "Bluetooth", data.get("address", "?"),
            f.get("description", ""), f"veredicto de buds-audit: {data.get('verdict')} (evidencia en el JSON original)",
            "Media", "Ver referencia del CVE.", f.get("remediation") or "Actualizar el firmware.",
            levels.get(str(f.get("severity")).lower(), "Informativo"), f.get("cve") or BudsAudit.url,
            "Depende del catálogo de dispositivos y la versión de buds-audit.")
            for f in data.get("flags") or []]


class Marauder(Engine):
    id, name, technology, mode = "marauder", "ESP32 Marauder", "ambas", "firmware por puerto serie"
    url, license, platforms = GH + "justcallmekoko/ESP32Marauder", "MIT", DESKTOP
    needs = "ESP32 con Marauder por USB y pyserial. CyberTool solo pide 'info'."

    def extra_status(self):
        try:
            from serial.tools import list_ports
        except ImportError:
            return UNAVAILABLE, "pip install pyserial"
        ports = [p.device for p in list_ports.comports()]
        return (AVAILABLE if ports else UNAVAILABLE), f"Puertos: {', '.join(ports) or 'ninguno'}. {self.needs}"

    def info(self, port):
        self.ready()
        import serial
        try:
            with serial.Serial(port, 115200, timeout=2) as link:
                link.write(b"info\n")
                return link.read(2000).decode("utf-8", "replace")
        except serial.SerialException as error:
            raise EngineError(str(error))


def _excluded(eid, ename, repo, lic, reason, tech):
    return type(ename, (Engine,), dict(id=eid, name=ename, url=GH + repo, license=lic, excluded=reason,
                                       technology=tech, mode="no se ejecuta", platforms=("Linux",)))


Wifite = _excluded("wifite", "Wifite", "ParrotSec/wifite", "GPL-2.0",
                   "Automatiza obtención y crackeo de claves; sin cambios desde 2019.", "wifi")
BlueToolkit = _excluded("bluetoolkit", "BlueToolkit", "sgxgsx/BlueToolkit", "CC BY-NC-SA 4.0",
                        "Ejecuta exploits (DoS, MitM, RCE) y su licencia prohíbe uso comercial.", "bluetooth")
Bluescan = _excluded("bluescan", "bluescan", "decentL/bluescan", "GPL-3.0",
                     "Fork sin cambios desde 2020 (documenta hasta Python 3.8). Usar BlueZ/bleak.", "bluetooth")
Btlejack = _excluded("btlejack", "Btlejack", "virtualabs/btlejack", "MIT",
                     "Sniffing, jamming y secuestro BLE con micro:bit; fuera del alcance.", "bluetooth")
