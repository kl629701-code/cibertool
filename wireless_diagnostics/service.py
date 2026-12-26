"""Fachada que usa la interfaz. Sin Kivy, para poder probarla. Nunca genera datos simulados."""
import json
import logging
import time
from pathlib import Path

from .bluetooth import analysis as bt_rules
from .engines import external, registry
from .engines.base import EngineError, AVAILABLE
from .hardware import capabilities
from .permissions.authorization import grant
from .reports.export import export
from .risk_analysis.findings import worst
from .wifi import analysis as wifi_rules

log = logging.getLogger("cybertool.wireless")


class Session:
    def __init__(self, folder):
        self.folder = Path(folder)
        self.engines = registry.load(self.folder / "engines.json")
        self.networks, self.devices, self.events, self.used, self.scope = [], [], [], set(), []
        self.own_ssids, self.known_bssids = [], []
        self._base, self._extra = [], []   # hallazgos de reglas / de pruebas e importaciones

    @property
    def findings(self):
        return self._base + self._extra

    def event(self, text):
        self.events.append(f"{time.strftime('%H:%M:%S')} {text}")
        del self.events[:-200]
        log.info(text)

    def _engine(self, eid):
        engine = self.engines[eid]
        engine.ready()
        self.used.add(engine.name)
        return engine

    def scan_wifi(self, eid="wifi_so"):
        engine = self._engine(eid)
        self.networks = engine.scan() if eid == "wifi_so" else engine.devices()[0]
        self.event(f"{engine.name}: {len(self.networks)} puntos de acceso")

    def scan_bluetooth(self):
        errors, found = [], {}
        for eid in ("ble_bleak", "bluez", "kismet", "bettercap"):
            engine = self.engines[eid]
            if engine.status()[0] != AVAILABLE:
                continue
            try:
                items = engine.scan() if eid in ("ble_bleak", "bluez") else engine.devices()[1]
                self.used.add(engine.name)
                for d in items:
                    found.setdefault(d["address"], d)
                self.event(f"{engine.name}: {len(items)} dispositivos")
            except Exception as error:
                errors.append(f"{engine.name}: {error}")
                self.event(errors[-1])
        if errors and not found:
            raise EngineError(" / ".join(errors))
        if not any(self.engines[e].status()[0] == AVAILABLE for e in ("ble_bleak", "bluez", "kismet", "bettercap")):
            raise EngineError("Ningún motor Bluetooth disponible; mirá 'Estado de motores'.")
        self.devices = list(found.values())

    def analyze(self):
        self._base = wifi_rules.analyze(self.networks, self.own_ssids, self.known_bssids)
        bluez = self.engines["bluez"]
        if bluez.status()[0] == AVAILABLE:
            try:
                self._base += bt_rules.analyze_adapter(bluez.adapter_info())
                self.used.add(bluez.name)
            except EngineError as error:
                self.event(str(error))
        self.event(f"Análisis: {len(self.findings)} hallazgos; máximo {worst(self.findings)}")

    def active_audit(self, address, confirmed):
        """Única entrada a pruebas activas: un objetivo, confirmado."""
        auth = grant(address, confirmed)
        target = auth.target
        self.scope.append(f"{target} autorizado {time.strftime('%Y-%m-%d %H:%M')}")
        self.event(f"Prueba activa autorizada: {target}")
        results, done = [], 0
        steps = [("ble_bleak", "GATT"), ("bluez", "SDP"), ("caeruleus", "check-auth")]
        for eid, label in steps:
            engine = self.engines[eid]
            if engine.status()[0] != AVAILABLE:
                continue
            try:
                if eid == "ble_bleak":
                    services, info = engine.gatt(target, auth)
                    results += bt_rules.analyze_gatt(target, services, info)
                    self.event(f"GATT: {len(services)} servicios")
                elif eid == "bluez":
                    results += bt_rules.analyze_pairing(target, engine.device_info(target))
                    names = engine.sdp(target, auth)
                    self.event(f"SDP: {', '.join(names) or 'sin respuesta'}")
                else:
                    results += engine.assess(target, auth)
                done += 1
                self.used.add(engine.name)
            except Exception as error:
                self.event(f"{label}: {error}")
        if not done:
            raise EngineError("No se pudo completar ninguna comprobación; revisá el registro.")
        self._extra = [f for f in self._extra if f.objetivo != target] + results

    def import_file(self, path):
        path = Path(str(path).strip().strip('"'))
        if not path.is_file():
            raise EngineError("No existe ese archivo.")
        if path.stat().st_size > 50_000_000:
            raise EngineError("Archivo mayor a 50 MB.")
        suffix = path.suffix.lower()
        if suffix == ".csv":
            engine = self._engine("aircrack")
            self.networks = engine.parse_csv(path.read_text(encoding="utf-8-sig", errors="replace"))
        elif suffix == ".json":
            try:
                data = json.loads(path.read_text(encoding="utf-8-sig"))
                if "flags" in data:
                    self._extra += self._engine("buds_audit").parse(data)
                elif "findings" in data:
                    self._extra += external.Caeruleus.parse(data)
                    self.used.add("Caeruleus (importado)")
                else:
                    raise EngineError("JSON no reconocido (buds-audit o Caeruleus).")
            except (ValueError, TypeError, AttributeError):
                raise EngineError("JSON no válido.")
        elif suffix in (".pcap", ".pcapng", ".cap"):
            self._extra += self._engine("pcap").analyze(path)
        else:
            raise EngineError("Formatos admitidos: .csv, .json, .pcap, .pcapng, .cap")
        self.scope.append(f"archivo importado: {path.name}")
        self.event(f"Importado {path.name}")
        self.analyze()

    def report(self):
        info = capabilities.snapshot()
        return {
            "fecha": time.strftime("%Y-%m-%d %H:%M:%S"),
            "sistema": f"{info['sistema']} {info['version']}",
            "herramientas": sorted(self.used),
            "adaptadores": {"wifi": info["adaptadores_wifi"], "bluetooth": info["adaptadores_bluetooth"]},
            "alcance": {"ssid_propios": self.own_ssids, "bssid_registrados": self.known_bssids,
                        "acciones": self.scope},
            "limitaciones": "No detectar un riesgo no demuestra que no exista. No se evalúa la fortaleza "
                            "de claves ni WPS.",
            "redes": self.networks, "dispositivos": self.devices,
            "hallazgos": [f.as_dict() for f in self.findings],
        }

    def export(self):
        # En Android, la carpeta externa de la app (accesible por USB) es la actual
        base = Path.cwd() if capabilities.system() == "Android" else self.folder
        paths = export(self.report(), base / "informes")
        self.event(f"Informes en {paths[0].parent}")
        return paths
