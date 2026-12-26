from android_native import devices, runtime
from modules.base import Module, Action, Result


def parse_signal(target):
    """'NEC;0x04;0x08'  o  '38000;9000,4500,562,...'"""
    parts = [p.strip() for p in (target or "").split(";")]
    if len(parts) == 3 and parts[0].upper() == "NEC":
        return 38000, devices.nec_pattern(int(parts[1], 0), int(parts[2], 0))
    if len(parts) == 2:
        return int(parts[0]), [int(x) for x in parts[1].split(",")]
    raise ValueError("Formato: NEC;direccion;comando  o  frecuencia;tiempo,tiempo,...")


class Infrared(Module):
    name = "Infrarrojo"
    hardware = "Teléfono con emisor IR"
    hint = "NEC;0x04;0x08  o  38000;9000,4500,..."
    color = "#ff8c00"

    def actions(self):
        return [Action("Comprobar emisor", self.check), Action("Emitir señal", self.send, True)]

    def check(self, target, sim):
        if sim:
            return Result(["[SIM] Emisor de ejemplo, 38 kHz"])
        if not runtime.is_android():
            return Result(["Emisor IR real: solo en Android."])
        return Result(["Emisor IR presente."] + [f"{a}-{b} Hz" for a, b in devices.ir_ranges()])

    def send(self, target, sim):
        if sim:
            return Result([f"[SIM] Emitida: {target or '(ninguna)'}"])
        if not runtime.is_android():
            raise RuntimeError("Emisor IR real: solo en Android.")
        frequency, pattern = parse_signal(target)
        devices.ir_send(frequency, pattern)
        return Result([f"Señal enviada a {frequency} Hz. El teléfono no puede confirmar la recepción."])


MODULE = Infrared()
