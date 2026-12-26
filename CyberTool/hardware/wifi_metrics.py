"""Funciones de diagnóstico reproducibles para escaneos Wi-Fi."""
from collections import Counter


def channel_summary(networks):
    counts = Counter(n.get("channel") for n in networks if n.get("channel"))
    by_band = {"2.4 GHz": [], "5 GHz": [], "6 GHz": [], "?": []}
    for n in networks:
        by_band.setdefault(n.get("band", "?"), []).append(n)
    # Los canales 1/6/11 son la referencia habitual de planificación en
    # 2.4 GHz; no se presentan como recomendación universal para otros países.
    choices = {c: counts.get(c, 0) for c in (1, 6, 11)}
    best = min(choices, key=choices.get)
    networks_24 = [n for n in networks if n.get("band") == "2.4 GHz"]
    total_24 = len(networks_24)
    busy_24 = sum(1 for n in networks_24 if n.get("channel") in (1, 6, 11))
    saturation = min(100, round((busy_24 / max(total_24, 1)) * 100))
    return {"counts": dict(counts), "bands": {k: len(v) for k, v in by_band.items()},
            "recommended_24ghz": best, "channels_1_6_11": choices,
            "network_count": len(networks), "network_count_24ghz": total_24, "crowding_index_pct": saturation}


def signal_bar(percent, width=18):
    if percent is None:
        return "?" * width
    filled = round(width * max(0, min(100, percent)) / 100)
    return "█" * filled + "·" * (width - filled)


def trend(samples, key="rssi_pct"):
    values = [s.get(key) for s in samples if s.get(key) is not None]
    if len(values) < 2:
        return {"samples": len(values), "min": min(values) if values else None,
                "max": max(values) if values else None, "range": None, "stable": None}
    span = max(values) - min(values)
    return {"samples": len(values), "min": min(values), "max": max(values),
            "range": span, "stable": span <= 10}
