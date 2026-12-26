import csv
import statistics
import threading
import time
from pathlib import Path

from android_native import devices as android, runtime
from hardware import ble, bt_os
from modules.base import Action, Module, Result, need_sim

SIM_DEVICES = [("AA:BB:CC:00:00:01", "Sensor-Lab", -48),
               ("AA:BB:CC:00:00:02", "Pulsera-Demo", -71),
               ("AA:BB:CC:00:00:03", "Parlante-Aula", -60)]


class Bluetooth(Module):
    name = "Bluetooth y BLE"
    hardware = "Adaptador BLE (modo real: escritorio, con bleak)"
    hint = "Según la acción: dirección, nombre a filtrar, 'direccion;uuid' o 'direccion;uuid;hex'"
    color = "#00b7ff"

    def __init__(self):
        self._lock = threading.Lock()
        self._last_rssi = {}       # dirección -> último RSSI visto
        self._history = []         # lista de lecturas, para diagnóstico/CSV
        self._lab_thread = None
        self._lab_stop = threading.Event()
        self._lab_pause = threading.Event()
        self._lab_samples = []

    def actions(self):
        return [
            Action("Buscar dispositivos", self.scan),
            Action("Historial de señal", self.history),
            Action("Diagnóstico de saturación", self.diagnose),
            Action("Dispositivos emparejados (SO)", self.paired),
            Action("Olvidar dispositivo emparejado", self.forget, True),
            Action("Explorar GATT", self.gatt, True),
            Action("Leer característica", self.read_char),
            Action("Escribir característica", self.write_char, True),
            Action("Exportar historial a CSV", self.export_csv),
            Action("Laboratorio: iniciar", self.lab_start),
            Action("Laboratorio: pausar / reanudar", self.lab_pause),
            Action("Laboratorio: ver resultados", self.lab_results),
            Action("Laboratorio: DETENER (emergencia)", self.lab_stop, True),
        ]

    # 1) Detector -----------------------------------------------------
    def scan(self, target, sim):
        if sim:
            found = list(SIM_DEVICES)
        else:
            found = [(d["address"], d["name"], d["rssi"]) for d in ble.scan(5)]
        if target:
            needle = target.lower()
            found = [d for d in found if needle in d[0].lower() or needle in (d[1] or "").lower()]
        lines, records = [], []
        now = time.strftime("%H:%M:%S")
        with self._lock:
            for addr, name, rssi in found:
                previous = self._last_rssi.get(addr)
                delta = "" if previous is None else f" ({'+' if rssi >= previous else ''}{rssi - previous} dBm)"
                lines.append(f"{name:<18} {addr}  {rssi} dBm{delta}")
                self._last_rssi[addr] = rssi
                self._history.append({"hora": now, "direccion": addr, "nombre": name, "rssi": rssi})
                records.append(("dispositivo", name, {"direccion": addr, "rssi": rssi}))
        self._history = self._history[-500:]
        if not lines:
            lines = ["Sin dispositivos para ese filtro." if target else "Sin dispositivos."]
        return Result(([f"[SIM] {len(found)} de ejemplo:" ] if sim else []) + lines, records)

    # historial de señal -----------------------------------------------
    def history(self, target, sim):
        with self._lock:
            rows = list(self._history[-30:])
        if not rows:
            return Result(["Todavía no escaneaste nada."])
        return Result([f"{r['hora']} {r['nombre']:<18} {r['direccion']}  {r['rssi']} dBm" for r in rows])

    # 2) Diagnóstico ----------------------------------------------------
    def diagnose(self, target, sim):
        with self._lock:
            rows = list(self._history[-100:])
        if not rows:
            return Result(["Escaneá primero para tener datos."])
        por_dispositivo = {}
        for r in rows:
            por_dispositivo.setdefault(r["direccion"], []).append(r["rssi"])
        lines = [f"{len(por_dispositivo)} dispositivo(s) distintos en las últimas {len(rows)} lecturas."]
        for addr, valores in por_dispositivo.items():
            variacion = round(statistics.pstdev(valores), 1) if len(valores) > 1 else 0.0
            estado = "inestable" if variacion > 8 else "estable"
            lines.append(f"{addr}  señal media {round(statistics.fmean(valores))} dBm, "
                         f"variación {variacion} ({estado})")
        lines.append("Nota: el escaneo BLE no mide todo el espectro 2.4 GHz; para eso hace falta "
                     "hardware especializado (un analizador o SDR), no alcanza con esto solo.")
        return Result(lines)

    # 4) Administrador de dispositivos -----------------------------------
    def paired(self, target, sim):
        if sim:
            devices = [{"nombre": "Auriculares-Demo", "id": "sim-0001"}]
        elif runtime.is_android():
            devices = android.bonded()
        else:
            try:
                devices = bt_os.list_paired()
            except bt_os.BtOsError as error:
                return Result([f"No se pudo consultar: {error}"])
        lines = [f"{d['nombre']}  {d['id']}" for d in devices] or ["No hay dispositivos emparejados."]
        return Result([f"{'[SIM] ' if sim else ''}Emparejados:"] + lines)

    def forget(self, target, sim):
        if sim:
            return Result([f"[SIM] Se olvidaría: {target or '(elegí un dispositivo)'}"])
        if not target:
            raise ValueError("Escribí la dirección o el id del dispositivo (ver 'Dispositivos emparejados').")
        try:
            if runtime.is_android():
                return Result(["Android: quitalo desde Ajustes > Bluetooth."])
            bt_os.forget(target)
        except bt_os.BtOsError as error:
            return Result([str(error)])
        return Result([f"Olvidado: {target}"])

    # GATT ---------------------------------------------------------------
    def gatt(self, target, sim):
        if sim:
            return Result(["Servicio 180F (batería)", "  2A19 [read, notify]"])
        if not target:
            raise ValueError("Escribí la dirección de tu dispositivo.")
        lines = []
        for service in ble.services(target):
            lines.append(f"Servicio {service['uuid']}")
            lines += [f"  {c['uuid']} {c['properties']}" for c in service["characteristics"]]
        return Result(lines)

    def _split(self, target, n):
        parts = [p.strip() for p in (target or "").split(";")]
        if len(parts) < n:
            raise ValueError("Formato esperado: " + ";".join(["direccion", "uuid", "hex"][:n]))
        return parts

    def read_char(self, target, sim):
        if sim:
            return Result(["[SIM] Valor leído: 64 (0x40)"])
        addr, uuid = self._split(target, 2)
        value = ble.read(addr, uuid)
        return Result([f"Valor leído de {uuid}: {value.hex()} ({list(value)})"])

    def write_char(self, target, sim):
        if sim:
            return Result([f"[SIM] Escrito en {target or '(direccion;uuid;hex)'}"])
        addr, uuid, hexval = self._split(target, 3)
        data = bytes.fromhex(hexval)
        if not 1 <= len(data) <= 20:
            raise ValueError("Se admiten de 1 a 20 bytes.")
        ble.write(addr, uuid, data)
        return Result([f"Escrito en {uuid}: {hexval}"])

    # CSV ------------------------------------------------------------------
    def export_csv(self, target, sim):
        with self._lock:
            rows = list(self._history)
        path = Path.cwd() / "bluetooth_historial.csv"
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=["hora", "direccion", "nombre", "rssi"])
            writer.writeheader()
            writer.writerows(rows)
        return Result([f"Exportado ({len(rows)} filas) a {path}"])

    # 3) Laboratorio de interferencias (siempre simulado) --------------------
    def _lab_loop(self):
        fase = ["antes", "durante", "después"]
        i = 0
        while not self._lab_stop.is_set():
            if not self._lab_pause.is_set():
                etapa = fase[min(i // 4, 2)]
                muestra = {"etapa": etapa, "latencia_ms": 20 + (40 if etapa == "durante" else 0),
                          "perdida_pct": 0 if etapa != "durante" else 12,
                          "desconexiones": 0 if etapa != "durante" else 1}
                with self._lock:
                    self._lab_samples.append(muestra)
                i += 1
            time.sleep(1)

    def lab_start(self, target, sim):
        need_sim(sim, "el laboratorio siempre simula, nunca interfiere con dispositivos ajenos")
        with self._lock:
            if self._lab_thread and self._lab_thread.is_alive():
                return Result(["El laboratorio ya está corriendo."])
            self._lab_samples.clear()
            self._lab_stop.clear()
            self._lab_pause.clear()
            self._lab_thread = threading.Thread(target=self._lab_loop, daemon=True)
            self._lab_thread.start()
        return Result(["[SIM] Laboratorio iniciado: simulando pérdida de señal y desconexiones."])

    def lab_pause(self, target, sim):
        if not (self._lab_thread and self._lab_thread.is_alive()):
            return Result(["El laboratorio no está corriendo."])
        if self._lab_pause.is_set():
            self._lab_pause.clear()
            return Result(["Laboratorio reanudado."])
        self._lab_pause.set()
        return Result(["Laboratorio en pausa."])

    def lab_results(self, target, sim):
        with self._lock:
            samples = list(self._lab_samples)
        if not samples:
            return Result(["Todavía no hay muestras. Iniciá el laboratorio."])
        lines = [f"{s['etapa']:<8} latencia {s['latencia_ms']} ms  pérdida {s['perdida_pct']}%  "
                 f"desconexiones {s['desconexiones']}" for s in samples[-20:]]
        return Result([f"Muestras ({len(samples)} totales, últimas {len(lines)}):"] + lines)

    def lab_stop(self, target, sim):
        self._lab_stop.set()
        with self._lock:
            n = len(self._lab_samples)
        return Result([f"Laboratorio detenido. Se guardaron {n} muestras."])


MODULE = Bluetooth()
