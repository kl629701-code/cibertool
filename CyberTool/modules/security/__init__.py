import ipaddress
import socket
from android_native import runtime, wifi
from hardware import netcheck
from modules.base import Module, Action, Result


class Security(Module):
    name = "Auditoría"
    hardware = "Ninguno (revisa solo este equipo)"
    color = "#ff8c00"

    def actions(self):
        return [Action("Revisar puertos locales", self.local_ports),
                Action("IP, DNS y puerta de enlace", self.net_info),
                Action("Puertos de un equipo propio (IP privada)", self.host_ports, True)]

    def net_info(self, target, sim):
        if sim:
            return Result(["[SIM] IP 192.168.0.10, puerta de enlace 192.168.0.1"])
        if runtime.is_android():
            return Result([f"{k}: {v}" for k, v in wifi.network_info().items()])
        return Result([f"Puerta de enlace: {netcheck.default_gateway() or 'no detectada'}",
                       f"IP: {socket.gethostbyname(socket.gethostname())}"])

    def host_ports(self, target, sim):
        if sim and not target:
            return Result(["[SIM] Escribí la IP de un equipo propio."])
        try:
            address = ipaddress.ip_address(target.strip())
        except ValueError:
            raise ValueError("Escribí la IP de un equipo tuyo, por ejemplo 192.168.0.1") from None
        if not address.is_private:
            raise ValueError("Solo se permiten direcciones privadas de tu red.")
        opened = []
        for port in (21, 22, 23, 53, 80, 443, 445, 3389, 5900, 8080):
            if not sim:
                with socket.socket(socket.AF_INET6 if address.version == 6 else socket.AF_INET) as s:
                    s.settimeout(0.5)
                    if s.connect_ex((str(address), port)) == 0:
                        opened.append(port)
        return Result([f"{'[SIM] ' if sim else ''}{address}: puertos abiertos {opened or 'ninguno de los revisados'}"])

    def local_ports(self, target, sim):
        opened = []
        for port in (21, 22, 23, 80, 443, 445, 3306, 3389, 5900, 8080):
            if sim:
                is_open = port in (22, 80)
            else:
                with socket.socket() as s:
                    s.settimeout(0.3)
                    is_open = s.connect_ex(("127.0.0.1", port)) == 0
            if is_open:
                opened.append(port)
        return Result([f"Puertos abiertos en 127.0.0.1: {opened or 'ninguno'}"],
                      [("informe", "Puertos locales", {"abiertos": opened, "simulado": sim})])


MODULE = Security()
