"""Reglas sobre lo que realmente se pudo observar. Exponer un servicio no es una vulnerabilidad."""
from ..risk_analysis.findings import Finding

DFU_SERVICES = {
    "0000fe59-0000-1000-8000-00805f9b34fb": "Nordic Secure DFU",
    "00001530-1212-efde-1523-785feabcd123": "Nordic Legacy DFU",
    "f000ffc0-0451-4000-b000-000000000000": "TI OAD",
}
DEVICE_INFO = {"00002a29": "Fabricante", "00002a24": "Modelo",
               "00002a26": "Firmware", "00002a28": "Software"}


def analyze_gatt(address, services, info=None):
    findings = []
    for s in services:
        if name := DFU_SERVICES.get(s["uuid"].lower()):
            findings.append(Finding(
                "Servicio de actualización de firmware visible", "BLE", address,
                f"Se anuncia {name}. No se probó si exige autenticación.", f"servicio {s['uuid']}",
                "Media", "Si no valida firma ni autenticación, podría instalarse firmware ajeno.",
                "Consultar al fabricante, actualizar y deshabilitar DFU si no se usa.", "Medio",
                falsos_positivos="DFU seguro con imágenes firmadas es normal."))
    writable = [c["uuid"] for s in services for c in s["characteristics"]
                if "write-without-response" in c["properties"] or "write" in c["properties"]]
    if writable:
        findings.append(Finding(
            "Características con escritura declarada", "BLE", address,
            "La propiedad no indica si hace falta emparejar; no se escribió nada.",
            ", ".join(writable[:10]), "Baja", "Depende de la función y de los permisos reales.",
            "Revisar en la documentación que las escrituras sensibles exijan cifrado."))
    if info:
        findings.append(Finding(
            "Versión de firmware para comparar", "BLE", address,
            "Datos del servicio Device Information.",
            "; ".join(f"{k}: {v}" for k, v in info.items()), "Alta",
            "No se determina si está desactualizado.",
            "Comparar con la última versión publicada por el fabricante."))
    return findings


def analyze_adapter(show_text):
    """Salida de `bluetoothctl show` (configuración de ESTE equipo)."""
    if "Discoverable: yes" not in show_text:
        return []
    return [Finding(
        "Adaptador propio en modo visible", "Bluetooth", "Este equipo",
        "Cualquier equipo cercano puede descubrirlo.", "bluetoothctl show: Discoverable: yes",
        "Alta", "Facilita solicitudes de emparejamiento no deseadas.",
        "Desactivar la visibilidad cuando no estés emparejando.", "Bajo")]


def analyze_pairing(address, info_text):
    """Salida de `bluetoothctl info <mac>`."""
    if "LegacyPairing: yes" not in info_text:
        return []
    return [Finding(
        "Emparejamiento heredado (sin SSP)", "Bluetooth", address,
        "BlueZ indica emparejamiento anterior a Secure Simple Pairing.", "LegacyPairing: yes",
        "Media", "Los PIN cortos son débiles.",
        "Actualizar o reemplazar el dispositivo; emparejar en un lugar controlado.", "Medio",
        "https://www.bluetooth.com/learn-about-bluetooth/key-attributes/bluetooth-security/",
        "El dato puede venir de la caché de BlueZ.")]
