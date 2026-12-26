import csv
import json
import os
import socket
import threading
import time
from pathlib import Path

from android_native import runtime
from hardware import lan_devices, netcheck, wifi_scan, wifi_metrics, router_api
from modules.base import Action, Module, Result, need_sim

SIM_NETWORKS = [
    {"ssid": "CyberLab-24", "bssid": "AA:11:22:33:44:01", "channel": 1, "frequency_mhz": 2412, "rssi_pct": 82, "rssi_dbm": None, "band": "2.4 GHz"},
    {"ssid": "CyberLab-24", "bssid": "AA:11:22:33:44:02", "channel": 6, "frequency_mhz": 2437, "rssi_pct": 60, "rssi_dbm": None, "band": "2.4 GHz"},
    {"ssid": "Nearby-WiFi", "bssid": "BB:11:22:33:44:03", "channel": 1, "frequency_mhz": 2412, "rssi_pct": 45, "rssi_dbm": None, "band": "2.4 GHz"},
    {"ssid": "CyberLab-5G", "bssid": "AA:11:22:33:44:04", "channel": 44, "frequency_mhz": 5220, "rssi_pct": 70, "rssi_dbm": None, "band": "5 GHz"},
    {"ssid": "WiFi-6E-Lab", "bssid": "CC:11:22:33:44:05", "channel": 5, "frequency_mhz": 5975, "rssi_pct": 35, "rssi_dbm": None, "band": "6 GHz"},
]


def _bar(pct, width=20):
    pct = max(0, min(100, pct or 0))
    filled = round(width * pct / 100)
    return "#" * filled + "-" * (width - filled)


def _signal(n):
    if n.get("rssi_pct") is not None:
        return f"{n['rssi_pct']}%"
    return f"{n['rssi_dbm']} dBm" if n.get("rssi_dbm") is not None else "n/d"


def _device_name(ip):
    try:
        return socket.gethostbyaddr(ip)[0]
    except (OSError, socket.herror):
        return "sin nombre DNS"


class Wifi(Module):
    name = "Wi-Fi avanzado"
    hardware = "Windows netsh / Linux nmcli; Android requiere puente nativo; API de router opcional"
    hint = "Host, IP o MAC según la acción"
    color = "#00b7ff"

    def __init__(self):
        self._lab_lock = threading.Lock()
        self._lab_thread = None
        self._lab_stop = threading.Event()
        self._lab_pause = threading.Event()
        self._lab_samples = []
        self._monitor_stop = threading.Event()
        self._monitor_thread = None
        self._monitor_samples = []
        self._router = router_api.RouterAPI()

    def actions(self):
        return [
            Action("Radar / panel Wi-Fi", self.dashboard),
            Action("Escanear redes cercanas", self.scan),
            Action("Diagnóstico de canales y saturación", self.diagnose),
            Action("Medir latencia, pérdida y estabilidad", self.ping_test),
            Action("Monitoreo continuo: iniciar", self.monitor_start),
            Action("Monitoreo continuo: detener", self.monitor_stop),
            Action("Historial de señal / tendencias", self.signal_history),
            Action("Exportar informe CSV", self.export_report),
            Action("Dispositivos LAN (ARP + nombre)", self.devices),
            Action("Dispositivos del router (API)", self.router_clients),
            Action("Pausar dispositivo del router", self.router_pause, True),
            Action("Reanudar dispositivo del router", self.router_resume, True),
            Action("Consultar lista ACL del router", self.router_acl),
            Action("Actualizar ACL del router (JSON)", self.router_acl_set, True),
            Action("Laboratorio: iniciar escenario", self.lab_start),
            Action("Laboratorio: pausar / reanudar", self.lab_pause),
            Action("Laboratorio: ver comparación", self.lab_results),
            Action("Laboratorio: exportar CSV", self.lab_export),
            Action("Laboratorio: DETENER (emergencia)", self.lab_stop, True),
        ]

    def _scan(self, sim):
        return [dict(n) for n in SIM_NETWORKS] if sim else wifi_scan.scan()

    def scan(self, target, sim):
        nets = self._scan(sim)
        if not nets:
            return Result(["No se detectaron redes. ¿Wi-Fi activado y permisos concedidos?"])
        lines = []
        for n in nets:
            lines.append(f"{n.get('ssid','(oculto)')[:20]:<20} {n.get('bssid') or 'BSSID n/d':<18} "
                         f"ch{n.get('channel') or '?':<4} {n.get('frequency_mhz') or '?'} MHz "
                         f"{n.get('band','?'):<7} {_bar(n.get('rssi_pct'))} "
                         f"{n.get('rssi_pct') if n.get('rssi_pct') is not None else '?'}% "
                         f"{n.get('rssi_dbm') if n.get('rssi_dbm') is not None else 'dBm n/d'}")
        prefix = "[SIM] " if sim else ""
        return Result([f"{prefix}{len(nets)} redes visibles · escaneo pasivo"] + lines,
                      [("red_wifi", n.get("bssid") or n["ssid"], n) for n in nets])

    def diagnose(self, target, sim):
        nets = self._scan(sim)
        d = wifi_metrics.channel_summary(nets)
        lines = [f"Redes observadas: {d['network_count']}",
                 f"Bandas: {d['bands']}",
                 "Canales: " + " | ".join(f"{c}: {v} red(es)" for c, v in sorted(d["counts"].items())),
                 "2.4 GHz canales de referencia 1/6/11: " + str(d["channels_1_6_11"]),
                 f"Canal con menos redes observadas en 1/6/11: {d['recommended_24ghz']}",
                 f"Índice heurístico de ocupación: {d['crowding_index_pct']}%"]
        lines.append("Nota: cuenta redes detectadas, no mide utilización real del aire ni interferencia RF.")
        return Result((["[SIM] Diagnóstico de ejemplo"] if sim else []) + lines,
                      [("wifi_diagnostico", "canales", d)])

    def ping_test(self, target, sim):
        host = target or netcheck.default_gateway() or "1.1.1.1"
        samples = []
        if sim:
            samples = [{"ok": True, "perdida_pct": 0, "latencia_ms": x} for x in (12, 14, 15, 13)]
        else:
            for _ in range(4):
                samples.append(netcheck.ping(host, count=1))
        valid = [s["latencia_ms"] for s in samples if s.get("latencia_ms") is not None]
        loss = round(100 * sum(not s.get("ok") for s in samples) / max(1, len(samples)))
        avg = round(sum(valid) / len(valid), 1) if valid else None
        jitter = round(max(valid) - min(valid), 1) if len(valid) > 1 else None
        data = {"host": host, "samples": samples, "perdida_pct": loss, "latencia_media_ms": avg,
                "jitter_aprox_ms": jitter, "muestras": len(samples), "simulado": sim}
        return Result([f"{'[SIM] ' if sim else ''}Destino: {host}", f"Latencia media: {avg if avg is not None else 'n/d'} ms",
                       f"Pérdida observada: {loss}%", f"Variación max-min (jitter aproximado): {jitter if jitter is not None else 'n/d'} ms",
                       "Métrica de conectividad IP; no mide por sí sola rendimiento radioeléctrico."],
                      [("diagnostico_red", host, data)])

    def monitor_start(self, target, sim):
        if self._monitor_thread and self._monitor_thread.is_alive():
            return Result(["Monitoreo ya activo."])
        self._monitor_stop.clear()
        self._monitor_samples = []
        def loop():
            # Android limita los escaneos (4 cada 2 minutos en primer plano)
            while not self._monitor_stop.wait(30 if runtime.is_android() else 8):
                try:
                    nets = self._scan(sim)
                    stamp = time.strftime("%Y-%m-%d %H:%M:%S")
                    for n in nets:
                        self._monitor_samples.append({"timestamp": stamp, **n})
                except Exception as e:
                    self._monitor_samples.append({"timestamp": time.strftime("%Y-%m-%d %H:%M:%S"), "error": str(e)})
            runtime.detach()
        self._monitor_thread = threading.Thread(target=loop, daemon=True)
        self._monitor_thread.start()
        return Result(["Monitoreo iniciado; escaneo periódico (8 s en PC, 30 s en Android). Detenelo desde la acción correspondiente."])

    def monitor_stop(self, target, sim):
        self._monitor_stop.set()
        return Result([f"Monitoreo detenido. {len(self._monitor_samples)} registros en memoria."])

    def signal_history(self, target, sim):
        rows = self._monitor_samples[-50:]
        if not rows:
            # fallback: one fresh scan rather than claiming an existing time series
            rows = [{"timestamp": "escaneo actual", **n} for n in self._scan(sim)]
        lines = [f"{r.get('timestamp')} · {r.get('ssid','error')} · ch{r.get('channel','?')} · señal {_signal(r)}"
                 for r in rows]
        by_bssid = {}
        for r in rows:
            if r.get("bssid"):
                by_bssid.setdefault(r["bssid"], []).append(r)
        for mac, values in by_bssid.items():
            t = wifi_metrics.trend(values)
            lines.append(f"Tendencia {mac}: rango de señal {t['range'] if t['range'] is not None else 'muestras insuficientes'} puntos %")
        return Result(["Historial / tendencia (porcentaje del SO; no dBm):"] + lines)

    def export_report(self, target, sim):
        path = Path.cwd() / "wifi_diagnostico.csv"
        nets = self._scan(sim)
        summary = wifi_metrics.channel_summary(nets)
        with path.open("w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=["ssid", "bssid", "channel", "frequency_mhz", "band", "rssi_pct", "rssi_dbm"], extrasaction="ignore")
            w.writeheader()
            w.writerows(nets)
        return Result([f"CSV de redes guardado en {path}", f"Resumen: {json.dumps(summary, ensure_ascii=False)}"])

    def dashboard(self, target, sim):
        nets = self._scan(sim)
        d = wifi_metrics.channel_summary(nets)
        lines = ["╔════ CYBERTOOL · WIFI RADAR / DASHBOARD ════╗",
                 f"║ Redes visibles: {len(nets):<27} ║",
                 f"║ Índice heurístico: {d['crowding_index_pct']}%{' ':23}║",
                 "╠════ MAPA DE CANALES ═══════════════════════╣"]
        for ch, count in sorted(d["counts"].items()):
            lines.append(f"║ CH {ch:>3} {'█' * min(count, 18)} {count} red(es)")
        lines += ["╠════ RADAR / NIVEL DE SEÑAL ═════════════════╣"]
        for n in nets[:12]:
            lines.append(f"║ {n['ssid'][:15]:15} {_bar(n.get('rssi_pct'), 12)} {_signal(n)}")
        lines += ["╚═════════════════════════════════════════════╝",
                  "Estado: escaneo disponible; conexión/latencia se prueba con diagnóstico.",
                  "Radar gráfico animado nativo no implementado; panel textual actualizado al escanear."]
        return Result((["[SIM] Panel de ejemplo"] if sim else []) + lines)

    def devices(self, target, sim):
        devs = ([{"ip": "192.168.0.1", "mac": "aa:bb:cc:00:00:01"},
                 {"ip": "192.168.0.15", "mac": "aa:bb:cc:00:00:0f"}] if sim else lan_devices.scan())
        for d in devs:
            d["name"] = _device_name(d["ip"]) if not sim else "equipo de ejemplo"
            d["vendor"] = "fabricante no determinado (OUI local no disponible)"
            d["status"] = "visto en caché ARP"
        lines = [f"{d['ip']:<16} {d['mac']:<18} {d['name']} · {d['status']}" for d in devs] or ["Tabla ARP vacía."]
        return Result([f"{'[SIM] ' if sim else ''}{len(devs)} equipo(s) vistos; ARP no equivale a inventario completo:"] + lines,
                      [("dispositivo_lan", d["mac"], d) for d in devs])

    def router_clients(self, target, sim):
        if sim:
            data = [{"ip":"192.168.1.10","mac":"12:34:56:78:90:10","name":"cliente-demo","status":"connected"}]
            return Result(["[SIM] Cliente demo. API real no consultada."] + [str(x) for x in data])
        clients = self._router.clients()
        lines = [json.dumps(c, ensure_ascii=False) for c in clients] or ["API respondió sin clientes."]
        return Result(["Clientes informados por la API configurada del router:"] + lines,
                      [("router_cliente", str(c.get("mac", i)), c) for i, c in enumerate(clients)])

    def router_pause(self, target, sim):
        mac = target.strip()
        if not mac:
            return Result(["Ingresá la MAC exacta del cliente a pausar."])
        if sim:
            return Result([f"[SIM] Se solicitaría pausar {mac}; no se modificó router."])
        response = self._router.pause(mac)
        return Result([f"API router respondió: {response}"])

    def router_resume(self, target, sim):
        mac = target.strip()
        if not mac:
            return Result(["Ingresá la MAC exacta del cliente a reanudar."])
        if sim:
            return Result([f"[SIM] Se solicitaría reanudar {mac}; no se modificó router."])
        response = self._router.resume(mac)
        return Result([f"API router respondió: {response}"])

    def router_acl(self, target, sim):
        if sim:
            return Result(["[SIM] Lista ACL de ejemplo; no se consultó ni cambió router."])
        return Result([json.dumps(self._router.acl(), ensure_ascii=False, indent=2)])

    def router_acl_set(self, target, sim):
        if not target.strip():
            return Result(["Pegá el JSON de la ACL que admite tu router. No se envía nada sin contenido."])
        try:
            payload = json.loads(target)
        except json.JSONDecodeError as error:
            return Result([f"JSON inválido: {error}"])
        if sim:
            return Result(["[SIM] ACL validada como JSON; no se modificó el router."])
        response = self._router.set_acl(payload)
        return Result([f"API router respondió al cambio ACL: {response}"])

    # Laboratorio completamente software: no crea interferencia RF ni tráfico externo.
    def _lab_loop(self):
        phases = ["antes", "durante", "después"]
        i = 0
        while not self._lab_stop.is_set():
            if not self._lab_pause.is_set():
                phase = phases[min(i // 5, 2)]
                sample = {"timestamp": time.strftime("%H:%M:%S"), "etapa": phase,
                          "latencia_ms": 14 + (35 if phase == "durante" else 0) + (i % 3),
                          "perdida_pct": 0 if phase != "durante" else 7,
                          "throughput_mbps": 92 if phase != "durante" else 48,
                          "estabilidad_pct": 98 if phase != "durante" else 76}
                with self._lab_lock:
                    self._lab_samples.append(sample)
                i += 1
            self._lab_stop.wait(1)

    def lab_start(self, target, sim):
        need_sim(sim, "laboratorio de congestión solo simula valores; no genera RF ni tráfico")
        with self._lab_lock:
            if self._lab_thread and self._lab_thread.is_alive():
                return Result(["Laboratorio ya activo."])
            self._lab_samples.clear()
            self._lab_stop.clear()
            self._lab_pause.clear()
            self._lab_thread = threading.Thread(target=self._lab_loop, daemon=True)
            self._lab_thread.start()
        return Result(["[SIM] Escenario resiliencia iniciado: baseline → congestión simulada → recuperación.",
                       "Controles: pausar/reanudar, resultados, CSV y parada de emergencia."])

    def lab_pause(self, target, sim):
        if not (self._lab_thread and self._lab_thread.is_alive()):
            return Result(["Laboratorio no está corriendo."])
        if self._lab_pause.is_set():
            self._lab_pause.clear()
            return Result(["Laboratorio reanudado."])
        self._lab_pause.set()
        return Result(["Laboratorio pausado."])

    def lab_results(self, target, sim):
        with self._lab_lock:
            samples = list(self._lab_samples)
        if not samples:
            return Result(["Sin muestras. Iniciá el laboratorio."])
        phases = {}
        for s in samples:
            phases.setdefault(s["etapa"], []).append(s)
        lines = [f"{phase}: {len(rows)} muestras · latencia media {sum(x['latencia_ms'] for x in rows)/len(rows):.1f} ms · "
                 f"pérdida media {sum(x['perdida_pct'] for x in rows)/len(rows):.1f}% · "
                 f"rendimiento simulado {sum(x['throughput_mbps'] for x in rows)/len(rows):.1f} Mbps"
                 for phase, rows in phases.items()]
        return Result(["Comparación de resiliencia (datos simulados):"] + lines +
                      ["No representa medición de hardware ni una prueba RF real."])

    def lab_export(self, target, sim):
        with self._lab_lock:
            rows = list(self._lab_samples)
        if not rows:
            return Result(["No hay muestras para exportar."])
        path = Path.cwd() / "wifi_laboratorio.csv"
        with path.open("w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
        return Result([f"CSV del laboratorio guardado en {path}"])

    def lab_stop(self, target, sim):
        self._lab_stop.set()
        with self._lab_lock:
            count = len(self._lab_samples)
        return Result([f"PARADA DE EMERGENCIA ejecutada: laboratorio detenido; {count} muestras guardadas."])


MODULE = Wifi()
