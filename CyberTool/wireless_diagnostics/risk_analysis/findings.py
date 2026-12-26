from dataclasses import asdict, dataclass

SEVERITIES = ["Informativo", "Bajo", "Medio", "Alto", "Crítico"]
CONFIDENCE = ["Baja", "Media", "Alta"]


@dataclass
class Finding:
    nombre: str
    tecnologia: str
    objetivo: str
    descripcion: str
    evidencia: str
    confianza: str
    impacto: str
    mitigacion: str
    severidad: str = "Informativo"
    referencia: str = ""
    falsos_positivos: str = ""

    def __post_init__(self):
        if self.severidad not in SEVERITIES or self.confianza not in CONFIDENCE:
            raise ValueError("Severidad o confianza no válida")

    def as_dict(self):
        return asdict(self)


def worst(findings):
    return max((f.severidad for f in findings), key=SEVERITIES.index, default="Informativo")
