"""Contrato común de los módulos y registro automático."""
import importlib
import pkgutil
from dataclasses import dataclass, field
from typing import Callable

import modules


@dataclass
class Result:
    lines: list
    records: list = field(default_factory=list)  # (tipo, nombre, dict)


@dataclass
class Action:
    label: str
    func: Callable  # func(objetivo: str, simular: bool) -> Result
    sensitive: bool = False


class Module:
    name = "Módulo"
    hardware = "Sin requisitos"
    hint = "Objetivo (opcional)"
    color = "#39ff14"

    def actions(self) -> list:
        raise NotImplementedError


def need_sim(simular, what):
    """Falla con un mensaje claro si no hay backend real."""
    if not simular:
        raise RuntimeError(f"Modo real no disponible: {what}. Activá Simulación.")


def load_modules():
    """Cada subpaquete de modules/ que defina MODULE se carga solo."""
    found = []
    for info in pkgutil.iter_modules(modules.__path__):
        if info.ispkg:
            found.append(importlib.import_module(f"modules.{info.name}").MODULE)
    return found
