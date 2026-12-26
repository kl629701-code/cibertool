"""Panel de diagnóstico inalámbrico. Solo datos reales: ignora el modo simulación."""
import threading

from kivy.clock import Clock
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.popup import Popup
from kivy.uix.progressbar import ProgressBar
from kivy.uix.screenmanager import Screen
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.utils import get_color_from_hex as hexa

from android_native import runtime
from wireless_diagnostics.hardware import capabilities
from wireless_diagnostics.risk_analysis.findings import SEVERITIES, worst
from wireless_diagnostics.service import Session

RISK_COLORS = {"Informativo": "#00b7ff", "Bajo": "#39ff14", "Medio": "#ffe600",
               "Alto": "#ff8c00", "Crítico": "#ff2d55"}


class WirelessScreen(Screen):
    def __init__(self, app, button, label, **kw):
        super().__init__(name="wireless", **kw)
        self.session = Session(app.folder)
        self.button, self.label = button, label
        self.busy, self.view = False, "wifi"

        root = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(6))
        root.add_widget(self.row(button("Volver al panel", "#00b7ff", lambda: app.go("home")),
                                 button("Panel Wi-Fi", "#00b7ff", lambda: self.show("wifi")),
                                 button("Panel Bluetooth", "#00b7ff", lambda: self.show("bt"))))
        self.state = label("Datos reales únicamente. Usalo en equipos propios o autorizados.", "#ff8c00")
        root.add_widget(self.state)
        self.own = self.field("Tus SSID, separados por coma (define el alcance)")
        self.bssids = self.field("BSSID de tus routers, separados por coma (opcional)")
        self.target = self.field("MAC del dispositivo propio para prueba activa, o ruta de archivo a importar")
        for w in (self.own, self.bssids, self.target):
            root.add_widget(w)
        root.add_widget(self.row(button("Diagnóstico", "#39ff14", self.diagnose),
                                 button("Analizar vulnerabilidades", "#ff8c00", self.analyze),
                                 button("Prueba activa BT", "#ff2d55", self.confirm_active)))
        root.add_widget(self.row(button("Importar archivo", "#e6f1ff", self.import_file),
                                 button("Exportar informe", "#e6f1ff", self.export),
                                 button("Motores y adaptadores", "#e6f1ff", self.show_status)))
        self.progress = ProgressBar(max=100, size_hint_y=None, height=dp(10))
        root.add_widget(self.progress)
        self.risk = label("Riesgo: sin analizar", "#00b7ff", font_size="18sp")
        root.add_widget(self.risk)
        self.items = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(4))
        self.items.bind(minimum_height=self.items.setter("height"))
        root.add_widget(self.scroll(self.items, .6))
        self.log = label("", "#39ff14")
        root.add_widget(self.scroll(self.log, .4))
        self.add_widget(root)

    # --- construcción ---
    def row(self, *widgets):
        box = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(6))
        for w in widgets:
            w.height = dp(48)
            box.add_widget(w)
        return box

    def field(self, hint):
        return TextInput(hint_text=hint, multiline=False, size_hint_y=None, height=dp(36))

    def scroll(self, child, weight):
        view = ScrollView(size_hint_y=weight, bar_width=dp(8), scroll_type=["bars", "content"])
        view.add_widget(child)
        return view

    # --- acciones ---
    def split(self, field):
        return [v.strip() for v in field.text.split(",") if v.strip()]

    def work(self, title, job):
        """Ejecuta en un hilo; la interfaz solo se toca desde Clock."""
        if self.busy:
            self.state.text = "Hay una tarea en curso."
            return
        self.busy = True
        self.session.own_ssids, self.session.known_bssids = self.split(self.own), self.split(self.bssids)
        self.state.text = f"{title}..."
        pulse = Clock.schedule_interval(
            lambda _: setattr(self.progress, "value", (self.progress.value + 4) % 100), .1)

        def run():
            message = f"{title}: terminado"
            try:
                job()
            except Exception as error:
                message = f"{title}: {error}"
                self.session.event(message)
            finally:
                runtime.detach()

            def done(_):
                pulse.cancel()
                self.progress.value = 100
                self.busy = False
                self.state.text = message
                self.show(self.view)
            Clock.schedule_once(done)
        threading.Thread(target=run, daemon=True).start()

    def diagnose(self):
        def job():
            self.session.scan_wifi() if self.view == "wifi" else self.session.scan_bluetooth()
            self.session.analyze()
        self.work("Diagnóstico " + ("Wi-Fi" if self.view == "wifi" else "Bluetooth"), job)

    def analyze(self):
        self.work("Análisis de vulnerabilidades", self.session.analyze)

    def import_file(self):
        path = self.target.text
        self.work("Importación", lambda: self.session.import_file(path))

    def export(self):
        self.work("Exportación", self.session.export)

    def confirm_active(self):
        target = self.target.text.strip()
        box = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(8))
        box.add_widget(self.label(
            f"Objetivo: {target or '(vacío)'}\nSe conectará y enumerará servicios. No escribe datos.\n"
            "¿Es tuyo o tenés autorización expresa?"))
        popup = Popup(title="Prueba activa", content=box, size_hint=(.9, .5))

        def accept():
            popup.dismiss()
            self.work("Prueba activa", lambda: self.session.active_audit(target, True))
        box.add_widget(self.button("Sí, autorizo esta prueba", "#ff8c00", accept))
        box.add_widget(self.button("Cancelar", "#00b7ff", popup.dismiss))
        popup.open()

    def show_status(self):
        def job():
            info = capabilities.snapshot()
            lines = [f"{info['sistema']} {info['version']} · administrador: {'sí' if info['administrador'] else 'no'}",
                     f"Adaptadores Wi-Fi: {', '.join(info['adaptadores_wifi']) or 'ninguno detectado'}",
                     f"Adaptadores Bluetooth: {', '.join(info['adaptadores_bluetooth']) or 'ninguno detectado'}", ""]
            for e in self.session.engines.values():
                state, reason = e.status()
                lines.append(f"[{state.upper()}] {e.name}: {reason}")

            def popup(_):
                view = ScrollView()
                view.add_widget(self.label("\n".join(lines)))
                Popup(title="Motores y adaptadores", content=view, size_hint=(.95, .9)).open()
            Clock.schedule_once(popup)
        self.work("Comprobación de motores", job)

    def pick(self, address):
        self.target.text = address

    # --- resultados ---
    def show(self, view):
        self.view = view
        s = self.session
        self.items.clear_widgets()
        if view == "wifi":
            for n in s.networks:
                security = n.get("auth") or "cifrado no informado"
                dbm = n.get("rssi_dbm")
                signal = n.get("rssi_pct")
                text = (f"{n['ssid']}  {n.get('bssid') or ''}  canal {n.get('channel') or '?'} "
                        f"{n.get('band')}  {security}  " +
                        (f"{signal}%" if signal is not None else f"{dbm} dBm" if dbm is not None else "señal n/d"))
                self.items.add_widget(self.label(text))
                self.bar(signal, dbm)
        else:
            for d in s.devices:
                rssi = d.get("rssi")
                text = (f"{d['name']}  {d['address']}  {d['type']}  "
                        f"{str(rssi) + ' dBm' if rssi is not None else 'señal n/d'}"
                        f"  servicios anunciados: {len(d.get('services') or [])}")
                self.items.add_widget(self.button(text, "#e6f1ff", lambda a=d["address"]: self.pick(a)))
                self.bar(None, rssi)
        if not self.items.children and not s.findings:
            self.items.add_widget(self.label("Sin datos. Tocá Diagnóstico.", "#00b7ff"))
        for f in sorted(s.findings, key=lambda f: -SEVERITIES.index(f.severidad)):
            self.items.add_widget(self.label(
                f"[{f.severidad}] {f.nombre} — {f.objetivo}\nEvidencia: {f.evidencia}\n"
                f"Confianza: {f.confianza}. Impacto: {f.impacto}\nMitigación: {f.mitigacion}"
                + (f"\nPosible falso positivo: {f.falsos_positivos}" if f.falsos_positivos else ""),
                RISK_COLORS[f.severidad]))
        if s.findings:
            level = worst(s.findings)
            self.risk.text, self.risk.color = f"Riesgo máximo: {level} ({len(s.findings)} hallazgos)", hexa(RISK_COLORS[level])
        else:
            self.risk.text, self.risk.color = "Riesgo: sin hallazgos (no implica que sea seguro)", hexa("#00b7ff")
        self.log.text = "\n".join(reversed(s.events[-30:]))

    def bar(self, percent, dbm):
        """La barra en dBm usa la escala -100..-30; no convierte entre unidades."""
        if percent is None and dbm is None:
            return
        value = percent if percent is not None else max(0, min(100, (dbm + 100) * 100 / 70))
        self.items.add_widget(ProgressBar(max=100, value=value, size_hint_y=None, height=dp(6)))
