from android_native import devices, runtime
from modules.base import Module, Action, Result


def _need_android():
    if not runtime.is_android():
        raise RuntimeError("NFC real: solo en Android. Activá Simulación para ver un ejemplo.")


class Nfc(Module):
    name = "NFC"
    hardware = "Teléfono Android con NFC"
    hint = "Texto a escribir"
    color = "#00b7ff"

    def actions(self):
        return [Action("Leer etiqueta", self.read), Action("Escribir texto", self.write, True)]

    def read(self, target, sim):
        if sim:
            return Result(["[SIM] UID: 04A2197B", "[SIM] Registro: Laboratorio"])
        _need_android()
        text = devices.nfc()
        return Result(text.split("\n"), [("nfc", text.split("\n")[0], {"detalle": text})])

    def write(self, target, sim):
        if sim:
            return Result([f"[SIM] Escrito: {target or '(vacío)'}"])
        _need_android()
        if not target:
            raise ValueError("Escribí el texto.")
        return Result([devices.nfc(target)])


MODULE = Nfc()
