import threading
from pathlib import Path

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.screenmanager import Screen, ScreenManager
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.uix.togglebutton import ToggleButton
from kivy.utils import get_color_from_hex as hexa

from android_native import runtime
from database.db import Database
from modules.base import load_modules
from ui.wireless_screen import WirelessScreen
from utils.report import write_report

BG, PANEL, GREEN, BLUE, ORANGE = "#07111f", "#10233d", "#39ff14", "#00b7ff", "#ff8c00"


def button(text, color, on_press, **kw):
    b = Button(text=text, background_normal="", background_color=hexa(PANEL), color=hexa(color),
               halign="center", size_hint_y=None, height=dp(56), **kw)
    b.bind(size=lambda w, s: setattr(w, "text_size", s), valign=lambda *a: None)
    b.valign = "middle"
    b.bind(on_release=lambda *_: on_press())
    return b


def label(text, color="#e6f1ff", **kw):
    lb = Label(text=text, color=hexa(color), size_hint_y=None, halign="left", markup=False, **kw)
    lb.bind(width=lambda w, v: setattr(w, "text_size", (v, None)),
            texture_size=lambda w, s: setattr(w, "height", s[1] + dp(8)))
    return lb


class CyberToolApp(App):
    title = "CyberTool Python"
    simulate = True

    def on_pause(self):
        return True  # no perder el estado al pedir permisos o cambiar de app

    def build(self):
        runtime.preload()
        self.simulate = not runtime.is_android()
        Window.clearcolor = hexa(BG)
        self.folder = Path(self.user_data_dir)
        self.db = Database(self.folder / "cybertool.db")
        self.out = Path.cwd() if runtime.is_android() else self.folder
        self.sm = ScreenManager()
        self.sm.add_widget(self.home())
        for m in load_modules():
            self.sm.add_widget(self.module_screen(m))
        self.sm.add_widget(WirelessScreen(self, button, label))
        Window.bind(on_keyboard=self.on_key)
        return self.sm

    def on_key(self, window, key, *args):
        # 27 = Esc en la PC y botón Atrás en Android
        if key == 27 and self.sm.current != "home":
            self.go("home")
            return True
        return False

    def go(self, name):
        self.sm.current = name

    def home(self):
        screen = Screen(name="home")
        root = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(10))
        root.add_widget(label("CyberTool", GREEN, font_size="28sp"))
        mode = ToggleButton(text="Modo simulación" if self.simulate else "Modo real (hardware)",
                            state="down" if self.simulate else "normal", size_hint_y=None, height=dp(48))

        def change(w, state):
            self.simulate = state == "down"
            w.text = "Modo simulación" if self.simulate else "Modo real (hardware)"
        mode.bind(state=change)
        root.add_widget(mode)

        grid = GridLayout(spacing=dp(10), size_hint_y=None)
        grid.bind(minimum_height=grid.setter("height"))
        # 1 columna en celular, hasta 4 en escritorio
        adapt = lambda *_: setattr(grid, "cols", max(1, min(4, int(Window.width / dp(220)))))
        Window.bind(width=adapt)
        adapt()
        for m in load_modules():
            grid.add_widget(button(m.name, m.color, lambda n=m.name: self.go(n)))
        grid.add_widget(button("Diagnóstico inalámbrico", "#ff2d55", lambda: self.go("wireless")))
        for text, func in (("Historial", self.history), ("Registro de errores", self.errors), ("Exportar datos", self.export),
                           ("Importar datos", self.restore), ("Respaldar", self.backup),
                           ("Crear informe", self.report)):
            grid.add_widget(button(text, "#e6f1ff", func))
        scroll = ScrollView()
        scroll.add_widget(grid)
        root.add_widget(scroll)
        self.status = label(f"Datos en: {self.folder}", BLUE)
        root.add_widget(self.status)
        screen.add_widget(root)
        return screen

    def module_screen(self, m):
        screen = Screen(name=m.name)
        root = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(8))
        root.add_widget(button("Volver al panel", BLUE, lambda: self.go("home")))
        root.add_widget(label(m.name, m.color, font_size="22sp"))
        root.add_widget(label(f"Hardware: {m.hardware}", ORANGE))
        target = TextInput(hint_text=m.hint, multiline=False, size_hint_y=None, height=dp(44))
        root.add_widget(target)
        console = label("Listo.", GREEN)
        # Las acciones se desplazan para que "Volver al panel" quede siempre visible
        actions = BoxLayout(orientation="vertical", spacing=dp(8), size_hint_y=None)
        actions.bind(minimum_height=actions.setter("height"))
        for action in m.actions():
            actions.add_widget(button(action.label, m.color,
                                      lambda a=action: self.ask(m, a, target.text.strip(), console)))
        menu = ScrollView(size_hint_y=.6, bar_width=dp(8), scroll_type=["bars", "content"])
        menu.add_widget(actions)
        root.add_widget(menu)
        scroll = ScrollView(size_hint_y=.4, bar_width=dp(8), scroll_type=["bars", "content"])
        scroll.add_widget(console)
        root.add_widget(scroll)
        screen.add_widget(root)
        return screen

    def ask(self, m, action, target, console):
        if not action.sensitive:
            return self.run_action(m, action, target, console)
        box = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(8))
        box.add_widget(label("¿El dispositivo es tuyo o tenés autorización?"))
        popup = Popup(title=action.label, content=box, size_hint=(.9, .45))

        def accept():
            popup.dismiss()
            self.run_action(m, action, target, console)
        box.add_widget(button("Sí, continuar", ORANGE, accept))
        box.add_widget(button("Cancelar", BLUE, popup.dismiss))
        popup.open()

    def run_action(self, m, action, target, console):
        sim = self.simulate
        console.text += f"\n> {action.label}..."

        def work():
            try:
                result = action.func(target, sim)
                for kind, name, data in result.records:
                    self.db.add(kind, name, data)
                lines, status = result.lines, "ok"
            except Exception as error:  # se muestra en la consola
                lines, status = [f"Error: {error}"], "error"
                self.db.add("historial", f"{m.name}: {action.label}: {error}", {"estado": "error"})
            runtime.detach()
            self.db.add("historial", f"{m.name}: {action.label}", {"estado": status, "simulado": sim})
            Clock.schedule_once(lambda _: setattr(console, "text", console.text + "\n" + "\n".join(lines)))
        threading.Thread(target=work, daemon=True).start()

    def history(self):
        rows = [f"{i['created']}  {i['name']}" for i in self.db.items(200) if i["kind"] == "historial"]
        scroll = ScrollView()
        scroll.add_widget(label("\n".join(rows) or "Todavía no hay operaciones."))
        Popup(title="Historial", content=scroll, size_hint=(.95, .85)).open()

    def errors(self):
        rows = [f"{i['created']}  {i['name']}" for i in self.db.items(300)
                if i["kind"] == "historial" and i["data"].get("estado") == "error"]
        log = Path(__file__).resolve().parents[1] / "error.log"
        if log.exists():
            rows.append(log.read_text(encoding="utf-8", errors="replace")[-3000:])
        scroll = ScrollView()
        scroll.add_widget(label("\n".join(rows) or "Sin errores registrados."))
        Popup(title="Registro de errores", content=scroll, size_hint=(.95, .85)).open()

    def safe(self, func, path, done):
        try:
            func(path)
            self.status.text = f"{done}: {path}"
        except Exception as error:
            self.status.text = f"No se pudo: {error}"

    def export(self):
        self.safe(self.db.export_json, self.out / "export.json", "Exportado")

    def restore(self):
        self.safe(self.db.import_json, self.out / "export.json", "Importado")

    def backup(self):
        self.safe(self.db.backup, self.folder / "respaldo.db", "Respaldo")

    def report(self):
        self.safe(lambda p: write_report(self.db, p), self.out / "informe.md", "Informe")
