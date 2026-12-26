from hardware import serial_port
from modules.base import Module, Action, Result


class Usb(Module):
    name = "USB y UART"
    hardware = "Adaptador USB-serie, ESP32 o Arduino (en Android, cable OTG)"
    hint = "puerto;velocidad;texto  (velocidad y texto opcionales)"
    color = "#ff8c00"

    def actions(self):
        return [Action("Listar puertos", self.ports), Action("Leer UART 5 s", self.uart),
                Action("Enviar y leer", self.send, True)]

    @staticmethod
    def parse(target):
        parts = (target or "").split(";", 2) + ["", ""]
        return parts[0].strip(), int(parts[1] or 115200), parts[2]

    def ports(self, target, sim):
        ports = [("SIM0", "ESP32 simulado")] if sim else serial_port.list_ports()
        return Result([f"{'[SIM] ' if sim else ''}{d}: {t}" for d, t in ports] or ["No hay puertos."])

    def uart(self, target, sim):
        if sim:
            return Result(["[SIM] boot ok", "[SIM] temp=23.4"])
        port, baud, _ = self.parse(target)
        return Result(serial_port.exchange(port, baud) or [f"Sin datos a {baud} baudios."])

    def send(self, target, sim):
        if sim:
            return Result(["[SIM] No se envió nada."])
        port, baud, text = self.parse(target)
        return Result([f"Enviado a {port}"] + (serial_port.exchange(port, baud, text, 3) or ["Sin respuesta."]))


MODULE = Usb()
