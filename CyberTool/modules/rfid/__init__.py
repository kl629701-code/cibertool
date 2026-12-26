from hardware import serial_port
from modules.base import Module, Action, Result


class Rfid(Module):
    name = "RFID"
    hardware = "Lector RFID externo que envíe texto por serie"
    hint = "Puerto del lector"

    def actions(self):
        return [Action("Leer etiqueta", self.read)]

    def read(self, target, sim):
        tags = ["SIM-0004A1B2"] if sim else serial_port.read_lines(target, 9600)
        return Result(tags or ["No se leyó ninguna etiqueta."],
                      [("rfid", t, {"uid": t, "simulado": sim}) for t in tags])


MODULE = Rfid()
