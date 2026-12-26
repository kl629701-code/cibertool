"""Dispositivos Bluetooth ya emparejados, según el sistema operativo.

No hay una única API multiplataforma para esto, así que cada sistema
usa su propia herramienta. "Olvidar" un dispositivo solo actúa sobre
el propio equipo y nunca sobre equipos de terceros.
"""
import json
import platform
import subprocess


class BtOsError(RuntimeError):
    pass


def _run(args, timeout=10):
    return subprocess.run(args, capture_output=True, text=True, timeout=timeout,
                          encoding="utf-8", errors="replace")


def list_paired():
    system = platform.system()
    if system == "Windows":
        out = _run(["powershell", "-NoProfile", "-Command",
                   "Get-PnpDevice -Class Bluetooth | Where-Object Status -EQ OK | "
                   "Select-Object FriendlyName,InstanceId | ConvertTo-Json"])
        if out.returncode != 0:
            raise BtOsError(out.stderr.strip() or "PowerShell falló.")
        try:
            data = json.loads(out.stdout or "[]")
        except json.JSONDecodeError:
            return []
        data = data if isinstance(data, list) else [data]
        return [{"nombre": d.get("FriendlyName") or "(sin nombre)", "id": d.get("InstanceId")}
                for d in data]
    if system == "Linux":
        out = _run(["bluetoothctl", "devices", "Paired"])
        if out.returncode != 0 or "Invalid" in out.stdout:  # BlueZ antiguo
            out = _run(["bluetoothctl", "paired-devices"])
        if out.returncode != 0:
            raise BtOsError(out.stderr.strip() or "bluetoothctl falló. ¿Está instalado BlueZ?")
        devices = []
        for line in out.stdout.splitlines():
            parts = line.split(maxsplit=2)
            if len(parts) == 3 and parts[0] == "Device":
                devices.append({"nombre": parts[2], "id": parts[1]})
        return devices
    raise BtOsError(f"No soportado en {system} desde esta app de escritorio.")


def forget(mac_or_id):
    system = platform.system()
    if system == "Linux":
        out = _run(["bluetoothctl", "remove", mac_or_id])
        if out.returncode != 0 or "Failed" in out.stdout:
            raise BtOsError(out.stdout.strip() or out.stderr.strip() or "bluetoothctl no pudo olvidarlo.")
        return True
    if system == "Windows":
        import os
        os.startfile("ms-settings:bluetooth")  # Windows no deja desemparejar por línea de comandos sin admin
        raise BtOsError("Windows no lo permite por comando: se abrió Ajustes > Bluetooth, quitalo ahí.")
    raise BtOsError(f"No soportado en {system} desde esta app de escritorio.")
