"""WifiManager y ConnectivityManager."""
import re
import time

from . import runtime


def auth_from_capabilities(caps):
    """'[WPA2-PSK-CCMP][ESS]' -> texto que entiende el analizador."""
    c = caps.upper()
    kinds = []
    if re.search(r"\[WPA-", c):
        kinds.append("WPA1")
    if re.search(r"\[(?:WPA2|RSN)-[^\]]*(?:PSK|EAP)", c):
        kinds.append("WPA2")
    if "SAE" in c or "SUITE_B" in c:
        kinds.append("WPA3")
    if "WEP" in c:
        kinds.append("WEP")
    if "OWE" in c:
        kinds.append("OWE")
    if kinds:
        return " ".join(kinds)
    return None if re.search(r"\[(?:WPA|RSN|WAPI|DPP)", c) else "Open"


def channel_band(freq):
    if 2412 <= freq <= 2472:
        return (freq - 2407) // 5, "2.4 GHz"
    if freq == 2484:
        return 14, "2.4 GHz"
    if 5000 < freq < 5925:
        return (freq - 5000) // 5, "5 GHz"
    if 5955 <= freq <= 7115:
        return (freq - 5950) // 5, "6 GHz"
    return None, "?"


def scan():
    runtime.require("wifi")
    context = runtime.jclass("android.content.Context")
    manager = runtime.activity().getApplicationContext().getSystemService(context.WIFI_SERVICE)
    if not manager.isWifiEnabled():
        raise RuntimeError("Activá el Wi-Fi.")
    location = runtime.service(context.LOCATION_SERVICE)
    if not (location.isProviderEnabled("gps") or location.isProviderEnabled("network")):
        raise RuntimeError("Activá la ubicación: Android la exige para listar redes.")
    fresh = manager.startScan()  # Android 9+ limita a 4 pedidos cada 2 minutos
    if fresh:
        time.sleep(4)
    results = manager.getScanResults()
    networks = []
    now_us = runtime.jclass("android.os.SystemClock").elapsedRealtime() * 1000
    for i in range(results.size()):
        r = results.get(i)
        channel, band = channel_band(r.frequency)
        networks.append({
            "ssid": r.SSID or "(oculto)", "bssid": r.BSSID, "channel": channel,
            "frequency_mhz": r.frequency, "band": band, "rssi_dbm": r.level, "rssi_pct": None,
            "auth": auth_from_capabilities(r.capabilities), "cipher": None,
            "antiguedad_s": max(0, int((now_us - r.timestamp) / 1_000_000))})
    return networks


def network_info():
    """IP, DNS y puerta de enlace de la red activa (API 23+)."""
    manager = runtime.service("connectivity")
    network = manager.getActiveNetwork()
    if network is None:
        raise RuntimeError("Sin conexión de red.")
    link = manager.getLinkProperties(network)
    addresses, dns = link.getLinkAddresses(), link.getDnsServers()
    info = {"interfaz": link.getInterfaceName(), "gateway": None,
            "ip": [addresses.get(i).toString() for i in range(addresses.size())],
            "dns": [dns.get(i).getHostAddress() for i in range(dns.size())]}
    routes = link.getRoutes()
    for i in range(routes.size()):
        route = routes.get(i)
        gateway = route.getGateway()
        if route.isDefaultRoute() and gateway is not None:
            address = gateway.getHostAddress()
            if address not in ("0.0.0.0", "::"):
                info["gateway"] = address
                if "." in address:
                    break
    return info
