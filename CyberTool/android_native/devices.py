"""BLE, USB serie, NFC e infrarrojos."""
from . import runtime

PROPERTIES = {2: "read", 4: "write-without-response", 8: "write", 16: "notify", 32: "indicate"}
SDR_IDS = {(0x0BDA, 0x2832), (0x0BDA, 0x2838), (0x1D50, 0x6089)}  # RTL-SDR y HackRF One


def _bridge(name):
    return runtime.jclass("org.cybertool.bridge." + name)


def ble_scan(seconds=8):
    runtime.require("ble_scan")
    out = []
    for row in _bridge("BleBridge").scan(runtime.activity(), int(seconds * 1000)):
        mac, name, rssi, uuids = row.split("\t")
        out.append({"address": mac, "name": name or "(sin nombre)", "type": "BLE", "rssi": int(rssi),
                    "services": [u for u in uuids.split(",") if u]})
    return out


def bonded():
    runtime.require("ble_connect")
    return [{"id": r.split("\t")[0], "nombre": r.split("\t")[1]}
            for r in _bridge("BleBridge").bonded(runtime.activity())]


def parse_services(rows):
    services = {}
    for row in rows:
        service, char, mask = row.split("\t")
        entry = services.setdefault(service, {"uuid": service, "characteristics": []})
        if char:
            entry["characteristics"].append(
                {"uuid": char, "properties": [n for bit, n in PROPERTIES.items() if int(mask) & bit]})
    return list(services.values())


def gatt_services(mac):
    runtime.require("ble_connect")
    return parse_services(_bridge("BleBridge").services(runtime.activity(), mac.upper()))


def full_uuid(value):
    value = value.strip().lower()
    return f"0000{value}-0000-1000-8000-00805f9b34fb" if len(value) == 4 else value


def gatt_read(mac, uuid):
    runtime.require("ble_connect")
    return bytes.fromhex(_bridge("BleBridge").read(runtime.activity(), mac.upper(), full_uuid(uuid)))


def gatt_write(mac, uuid, data):
    runtime.require("ble_connect")
    _bridge("BleBridge").write(runtime.activity(), mac.upper(), full_uuid(uuid), data.hex())


def usb_devices():
    out = []
    for row in _bridge("UsbBridge").devices(runtime.activity()):
        name, vendor, product, driver = row.split("\t")
        out.append({"name": name, "vendor": int(vendor), "product": int(product), "driver": driver})
    return out


def usb_exchange(name, baud, text="", seconds=5):
    return _bridge("UsbBridge").exchange(runtime.activity(), name, baud, text, int(seconds * 1000))


def nfc(text=None):
    return _bridge("NfcBridge").tag(runtime.activity(), text)


def nec_pattern(address, command):
    """Tiempos en microsegundos del protocolo NEC (8 bits de dirección y de comando)."""
    if not (0 <= address <= 255 and 0 <= command <= 255):
        raise ValueError("Dirección y comando: de 0 a 255.")
    pattern = [9000, 4500]
    for byte in (address, address ^ 0xFF, command, command ^ 0xFF):
        for bit in range(8):
            pattern += [562, 1687 if byte >> bit & 1 else 562]
    return pattern + [562]


def ir_manager():
    manager = runtime.service("consumer_ir")
    if manager is None or not manager.hasIrEmitter():
        raise RuntimeError("Este teléfono no tiene emisor infrarrojo.")
    return manager


def ir_ranges():
    ranges = ir_manager().getCarrierFrequencies()
    return [(r.getMinFrequency(), r.getMaxFrequency()) for r in (ranges or [])]


def ir_send(frequency, pattern):
    if not 20000 <= frequency <= 60000 or not pattern or sum(pattern) > 2_000_000 or min(pattern) <= 0:
        raise ValueError("Señal fuera de rango (20-60 kHz, máximo 2 s).")
    ir_manager().transmit(frequency, pattern)
