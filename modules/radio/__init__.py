import random
from android_native import devices, runtime
from modules.base import Module, Action, Result, need_sim


class Radio(Module):
    name = "Radiofrecuencia"
    hardware = "SDR tipo RTL-SDR (solo recepción)"
    hint = "Frecuencia central en MHz"

    def actions(self):
        return [Action("Detectar SDR por USB", self.detect), Action("Ver espectro", self.spectrum)]

    def detect(self, target, sim):
        if sim:
            return Result(["[SIM] RTL-SDR de ejemplo"])
        if not runtime.is_android():
            return Result(["Detección por USB implementada solo en Android."])
        found = [d["name"] for d in devices.usb_devices() if (d["vendor"], d["product"]) in devices.SDR_IDS]
        return Result([f"SDR detectado en {n}. La recepción todavía no está implementada." for n in found]
                      or ["No se detectó un RTL-SDR ni HackRF."])

    def spectrum(self, target, sim):
        need_sim(sim, "backend SDR pendiente")
        center = float((target or "100").replace(",", "."))
        lines = []
        for i in range(-5, 6):
            level = random.randint(2, 6) + (18 if i == 0 else 0)
            lines.append(f"{center + i * 0.1:8.2f} MHz  {'#' * level}")
        return Result(["[SIM] Espectro recibido"] + lines,
                      [("muestra", f"{center} MHz", {"espectro": lines})])


MODULE = Radio()
