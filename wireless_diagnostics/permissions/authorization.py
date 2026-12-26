"""Ninguna prueba activa se ejecuta sin una autorización para ese objetivo exacto."""
import re
import time
from dataclasses import dataclass

MAC = re.compile(r"^[0-9A-F]{2}(:[0-9A-F]{2}){5}$")
TTL_SECONDS = 600


class NotAuthorized(PermissionError):
    pass


def normalize_target(target):
    value = (target or "").strip().upper().replace("-", ":")
    if not MAC.match(value):
        raise ValueError("Indicá una dirección exacta, por ejemplo AA:BB:CC:DD:EE:FF.")
    if value == "FF:FF:FF:FF:FF:FF":
        raise ValueError("No se permiten objetivos de difusión.")
    return value


@dataclass(frozen=True)
class Authorization:
    target: str
    granted_at: float

    def check(self, target):
        if normalize_target(target) != self.target:
            raise NotAuthorized("La autorización es para otro objetivo.")
        if time.time() - self.granted_at > TTL_SECONDS:
            raise NotAuthorized("La autorización venció; confirmá de nuevo.")


def grant(target, confirmed):
    if confirmed is not True:
        raise NotAuthorized("Falta confirmar que el equipo es propio o que tenés autorización.")
    return Authorization(normalize_target(target), time.time())


def require(authorization, target):
    if not isinstance(authorization, Authorization):
        raise NotAuthorized("Esta prueba es activa y necesita confirmación.")
    authorization.check(target)
