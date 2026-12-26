import json
from pathlib import Path

from .native import NativeWifi, NativeBluetooth, BlueZ, AndroidNote
from . import external as x

CLASSES = [NativeWifi, x.Kismet, x.Aircrack, x.Bettercap, x.Wifite, x.PcapAnalyzer,
           NativeBluetooth, BlueZ, x.BlueToolkit, x.Bluescan, x.Caeruleus, x.Btlejack, x.BudsAudit,
           x.Marauder, AndroidNote]


def load(config_path=None):
    """engines.json: {"disabled": ["kismet", ...]}. Un archivo dañado no rompe la app."""
    disabled = []
    if config_path and Path(config_path).exists():
        try:
            disabled = json.loads(Path(config_path).read_text(encoding="utf-8")).get("disabled", [])
        except (ValueError, AttributeError, OSError):
            pass
    engines = {}
    for cls in CLASSES:
        engine = cls()
        engine.enabled = engine.id not in disabled
        engines[engine.id] = engine
    return engines
