"""Reglas sobre datos anunciados por los puntos de acceso (análisis pasivo)."""
from ..risk_analysis.findings import Finding

WIFI_SEC = "https://www.wi-fi.org/discover-wi-fi/security"


def classify(network):
    """Devuelve: desconocido, abierta, owe, wep, wpa, mixta_wpa, wpa2, transicion, wpa3."""
    auth, cipher = network.get("auth"), (network.get("cipher") or "").upper()
    if auth is None:
        return "desconocido"
    a = auth.upper()
    if "OWE" in a or "ENHANCED OPEN" in a:
        return "owe"
    if "WEP" in a or "WEP" in cipher:
        return "wep"
    wpa3 = "WPA3" in a or "SAE" in a
    wpa2 = "WPA2" in a or "RSN" in a
    wpa1 = "WPA1" in a or a.startswith(("WPA-", "WPA ")) or a == "WPA"
    if wpa3:
        return "transicion" if wpa2 else "wpa3"
    if wpa2:
        return "mixta_wpa" if wpa1 or "TKIP" in cipher else "wpa2"
    if wpa1:
        return "wpa"
    if a in ("OPEN", "ABIERTA", "ABIERTO", "", "OPN"):
        return "abierta"
    return "desconocido"


RULES = {
    "abierta": ("Red abierta sin cifrado", "Alto",
                "El tráfico del enlace puede ser leído por equipos cercanos.",
                "Usar WPA3 u OWE; en redes de terceros, usar solo HTTPS o VPN."),
    "wep": ("Cifrado WEP obsoleto", "Crítico", "WEP se rompe con poco tráfico.",
            "Cambiar a WPA3 o WPA2-AES y reemplazar equipos que no lo soporten."),
    "wpa": ("WPA original (TKIP)", "Alto", "Protocolo retirado con debilidades conocidas.",
            "Configurar WPA2-AES o WPA3."),
    "mixta_wpa": ("Compatibilidad WPA/TKIP habilitada", "Medio", "Permite clientes con cifrado débil.",
                  "Desactivar WPA y TKIP."),
    "transicion": ("Modo de transición WPA2/WPA3", "Bajo", "Los clientes pueden conectarse con WPA2.",
                   "Pasar a solo WPA3 cuando todos los equipos lo admitan."),
    "wpa2": ("WPA2", "Informativo", "Seguridad dependiente de la fortaleza de la clave.",
             "Usar clave larga y única, desactivar WPS y activar PMF; evaluar WPA3."),
}


def analyze(networks, own_ssids=(), known_bssids=()):
    """Las redes fuera del alcance declarado se anotan solo como informativas."""
    own = {s.casefold() for s in own_ssids}
    known = {b.upper() for b in known_bssids}
    findings, by_ssid = [], {}
    for n in networks:
        ssid, bssid = n.get("ssid", "(oculto)"), (n.get("bssid") or "BSSID no disponible").upper()
        in_scope = ssid.casefold() in own
        kind = classify(n)
        by_ssid.setdefault(ssid, []).append((n, kind))
        if kind in RULES:
            name, severity, impact, fix = RULES[kind]
            if not in_scope:
                severity = "Informativo"
            findings.append(Finding(
                name, "Wi-Fi", f"{ssid} [{bssid}]",
                "Red propia declarada." if in_scope else "Red fuera del alcance: solo observada.",
                f"auth={n.get('auth')!r}, cipher={n.get('cipher')!r}, canal={n.get('channel')}",
                "Alta", impact, fix, severity, WIFI_SEC,
                "El SO resume lo anunciado; confirmalo en la configuración del router."))
        if in_scope and known and bssid not in known:
            findings.append(Finding(
                "BSSID no registrado para una red propia", "Wi-Fi", f"{ssid} [{bssid}]",
                "El nombre coincide con tu red pero el BSSID no está en tu lista.",
                f"BSSID observado {bssid}; registrados: {', '.join(sorted(known))}",
                "Baja", "Podría ser un punto de acceso suplantado.",
                "Comparar con la etiqueta y el panel de tus routers y repetidores.", "Medio",
                falsos_positivos="Otra banda, repetidor, nodo mesh o router reemplazado."))
    for ssid, entries in by_ssid.items():
        kinds = {k for _, k in entries if k != "desconocido"}
        if ssid != "(oculto)" and kinds & {"abierta"} and kinds - {"abierta", "owe"}:
            findings.append(Finding(
                "Mismo SSID con y sin cifrado", "Wi-Fi", ssid,
                "Hay puntos de acceso con ese nombre abiertos y protegidos.",
                "; ".join(f"{n.get('bssid')}={k}" for n, k in entries), "Media",
                "Un equipo podría unirse a la copia abierta.",
                "Verificar cuál es legítima antes de conectarse.",
                "Medio" if ssid.casefold() in own else "Informativo",
                falsos_positivos="Portales de invitados o configuraciones OWE de transición."))
    for n in networks:
        ch = n.get("channel")
        if n.get("ssid", "").casefold() not in own or n.get("band") != "2.4 GHz" or not ch:
            continue
        overlap = [m for m in networks if m is not n and m.get("band") == "2.4 GHz"
                   and m.get("channel") and abs(m["channel"] - ch) < 5]
        if len(overlap) >= 4:
            findings.append(Finding(
                "Posible congestión de canal", "Wi-Fi", f"{n['ssid']} canal {ch}",
                "Varias redes se solapan con el canal.", f"{len(overlap)} redes solapadas", "Baja",
                "Menor rendimiento.", "Probar otro canal (1, 6 u 11) o usar 5 GHz.", "Bajo",
                falsos_positivos="Contar redes no mide cuánto tiempo de aire usan."))
    return findings
