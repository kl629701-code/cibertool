from android_native import runtime
from hardware import serial_port
from modules.base import Module, Action, Result


class Gpio(Module):
    name = "GPIO"
    hardware = "Raspberry Pi (gpiozero) o ESP32 por USB con docs/esp32/cybertool_gpio.ino"
    hint = "Raspberry: pin  ·  ESP32: puerto;pin"
    color = "#00b7ff"

    def __init__(self):
        self.pins = {}

    def actions(self):
        return [Action("Encender pin", lambda t, s: self.set(t, s, True), True),
                Action("Apagar pin", lambda t, s: self.set(t, s, False), True),
                Action("Leer pin / sensor (ESP32)", self.read)]

    def set(self, target, sim, on):
        port, _, pin = (target or "").rpartition(";")
        pin = int(pin or 17)
        if sim:
            return Result([f"[SIM] GPIO{pin} = {int(on)}"])
        if port:
            reply = serial_port.exchange(port, 115200, f"SET {pin} {int(on)}", 2)
            return Result(reply or ["El ESP32 no respondió."])
        if runtime.is_android():
            return Result(["El teléfono no tiene GPIO. Usá un ESP32 por USB: puerto;pin"])
        from gpiozero import LED
        led = self.pins.get(pin) or self.pins.setdefault(pin, LED(pin))
        led.on() if on else led.off()
        return Result([f"GPIO{pin} = {int(on)}"])

    def read(self, target, sim):
        if sim:
            return Result(["[SIM] VAL 34 1234"])
        port, _, pin = (target or "").rpartition(";")
        return Result(serial_port.exchange(port, 115200, f"GET {int(pin)}", 2) or ["El ESP32 no respondió."])


MODULE = Gpio()
