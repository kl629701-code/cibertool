"""Motores propios: herramientas del SO y bleak."""
import importlib.util
import re
import shutil
import subprocess

from hardware import ble, wifi_scan
from ..hardware import capabilities
from ..permissions.authorization import require, normalize_target
from .base import Engine, EngineError, AVAILABLE, UNAVAILABLE


def run(args, timeout=30):
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=timeout,
                              encoding="utf-8", errors="replace").stdout
    except (OSError, subprocess.SubprocessError) as error:
        raise EngineError(f"{args[0]} falló: {error}")


class NativeWifi(Engine):
    id, name, technology, mode = "wifi_so", "Wi-Fi del sistema", "wifi", "proceso (netsh/nmcli)"
    platforms = ("Windows", "Linux", "Android")
    needs = "Android exige ubicación activada. Windows 11 puede exigir permiso de ubicación."
    license = "parte del sistema operativo"

    def extra_status(self):
        if capabilities.system() == "Android":
            return AVAILABLE, self.needs
        tool = "netsh" if capabilities.system() == "Windows" else "nmcli"
        if not shutil.which(tool):
            return UNAVAILABLE, f"Falta '{tool}'. En Linux instalá NetworkManager; o importá un CSV."
        return AVAILABLE, self.needs

    def scan(self):
        self.ready()
        return wifi_scan.scan()


class NativeBluetooth(Engine):
    id, name, technology, mode = "ble_bleak", "BLE (bleak)", "bluetooth", "biblioteca"
    platforms = ("Windows", "Linux", "Darwin", "Android")
    license, url = "MIT", "https://github.com/hbldh/bleak"

    def extra_status(self):
        if capabilities.system() == "Android":
            return AVAILABLE, "API BluetoothLeScanner de Android."
        if not importlib.util.find_spec("bleak"):
            return UNAVAILABLE, "pip install bleak"
        return AVAILABLE, "Escaneo BLE; no ve dispositivos Classic."

    def scan(self):
        self.ready()
        try:
            return ble.scan(8)
        except Exception as error:
            raise EngineError(f"No se pudo usar Bluetooth: ¿adaptador encendido y servicio activo? ({error})")

    def gatt(self, address, authorization):
        """Conecta y enumera. Solo lee Device Information; nunca escribe."""
        require(authorization, address)
        self.ready()
        from ..bluetooth.analysis import DEVICE_INFO
        target = normalize_target(address)
        services, info = ble.services(target), {}
        for s in services:
            for c in s["characteristics"]:
                label = DEVICE_INFO.get(c["uuid"][:8])
                if label and "read" in c["properties"]:
                    try:
                        info[label] = ble.read(target, c["uuid"]).decode("utf-8", "replace")[:80]
                    except Exception:
                        pass  # puede exigir emparejamiento
        return services, info


class BlueZ(Engine):
    id, name, technology, mode = "bluez", "BlueZ (Classic, SDP)", "bluetooth", "proceso"
    platforms, tool = ("Linux",), "bluetoothctl"
    needs = "Instalar BlueZ. SDP usa sdptool (paquete bluez o bluez-deprecated-tools)."
    license, url = "GPL-2.0", "https://www.bluez.org"

    def scan(self):
        self.ready()
        text = re.sub(r"\x1b\[[0-9;]*m", "", run(["bluetoothctl", "--timeout", "10", "scan", "bredr"]))
        found = {}
        for mac, rest in re.findall(r"\[(?:NEW|CHG)\]\S* Device ([0-9A-F:]{17}) (.*)", text):
            d = found.setdefault(mac, {"address": mac, "name": "(sin nombre)", "type": "Classic",
                                       "rssi": None, "services": []})
            if rest.startswith("RSSI:"):
                numbers = re.findall(r"-\d+", rest)
                d["rssi"] = int(numbers[-1]) if numbers else None
            elif not re.match(r"[\w]+:", rest):
                d["name"] = rest
        return list(found.values())

    def adapter_info(self):
        self.ready()
        return run(["bluetoothctl", "show"])

    def device_info(self, address):
        self.ready()
        return run(["bluetoothctl", "info", normalize_target(address)])

    def sdp(self, address, authorization):
        require(authorization, address)
        self.ready()
        text = run(["sdptool", "browse", normalize_target(address)])
        return re.findall(r"Service Name:\s*(.+)", text)


class AndroidNote(Engine):
    id, name, technology, mode = "android_classic", "Bluetooth Classic en Android", "bluetooth", "no implementado"
    excluded = "El descubrimiento Classic en Android no está implementado; sí BLE y Wi-Fi."
    license = "-"
