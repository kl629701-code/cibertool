import shutil
from ..hardware import capabilities

AVAILABLE, UNAVAILABLE, EXCLUDED, DISABLED = "disponible", "no disponible", "excluido", "desactivado"


class EngineError(RuntimeError):
    pass


class Engine:
    """Interfaz común. Cada adaptador implementa solo lo que la herramienta hace de verdad."""
    id = name = url = license = mode = technology = needs = ""
    platforms = ()
    excluded = ""          # motivo por el que no se ejecuta
    tool = ""              # ejecutable requerido
    enabled = True

    def status(self):
        if self.excluded:
            return EXCLUDED, self.excluded
        if not self.enabled:
            return DISABLED, "Desactivado en engines.json"
        system = capabilities.system()
        if system not in self.platforms:
            return UNAVAILABLE, f"No compatible con {system}. Admite: {', '.join(self.platforms)}."
        if self.tool and not shutil.which(self.tool):
            return UNAVAILABLE, f"Falta '{self.tool}' en el PATH. {self.needs}"
        return self.extra_status()

    def extra_status(self):
        return AVAILABLE, self.needs

    def ready(self):
        state, reason = self.status()
        if state != AVAILABLE:
            raise EngineError(f"{self.name}: {state}. {reason}")
