import csv
import html
import json
from pathlib import Path

from ..risk_analysis.findings import SEVERITIES

COLUMNS = ["severidad", "nombre", "tecnologia", "objetivo", "descripcion", "evidencia", "confianza",
           "impacto", "mitigacion", "referencia", "falsos_positivos"]


def _cell(value):
    """Un SSID puede ser una fórmula: se neutraliza para Excel."""
    text = str(value)
    return "'" + text if text.startswith(("=", "+", "-", "@", "\t", "\r")) else text


def export(report, folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    stem = "auditoria_" + report["fecha"].replace(":", "").replace(" ", "_")
    paths = [folder / f"{stem}.{ext}" for ext in ("json", "csv", "html")]
    findings = sorted(report["hallazgos"], key=lambda f: -SEVERITIES.index(f["severidad"]))
    paths[0].write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    with paths[1].open("w", newline="", encoding="utf-8-sig") as f:
        meta = ["fecha", "sistema", "herramientas", "adaptadores", "alcance"]
        writer = csv.writer(f)
        writer.writerow(meta + COLUMNS)
        for item in findings or [{}]:
            writer.writerow([_cell(json.dumps(report[m], ensure_ascii=False) if not isinstance(report[m], str)
                                   else report[m]) for m in meta] + [_cell(item.get(c, "")) for c in COLUMNS])
    e = lambda v: html.escape(str(v))
    header = "".join(f"<p><b>{k}:</b> {e(report[k])}</p>"
                     for k in ("fecha", "sistema", "herramientas", "adaptadores", "alcance", "limitaciones"))
    body = "".join("<section><h2>[%s] %s</h2>%s</section>" % (
        e(f["severidad"]), e(f["nombre"]),
        "".join(f"<p><b>{c}:</b> {e(f[c])}</p>" for c in COLUMNS[2:] if f[c])) for f in findings)
    paths[2].write_text(
        "<!doctype html><html lang='es'><meta charset='utf-8'><title>Auditoría CyberTool</title>"
        "<style>body{font-family:sans-serif;max-width:60em;margin:auto;padding:1em}"
        "section{border-top:1px solid #999}</style><h1>Informe de auditoría inalámbrica</h1>"
        + header + (body or "<p>Sin hallazgos. No implica que el entorno sea seguro.</p>") + "</html>",
        encoding="utf-8")
    return paths
