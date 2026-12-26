import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from hardware.wifi_scan import parse_netsh
from wireless_diagnostics.bluetooth import analysis as bt
from wireless_diagnostics.engines import external, registry
from wireless_diagnostics.engines.base import EngineError, EXCLUDED, DISABLED
from wireless_diagnostics.engines.native import NativeBluetooth
from wireless_diagnostics.permissions.authorization import NotAuthorized, grant, require
from wireless_diagnostics.service import Session
from wireless_diagnostics.wifi.analysis import analyze, classify

# Datos de prueba (solo para tests)
NETSH_ES = """
SSID 1 : Casa
    Tipo de red             : Infraestructura
    Autenticación           : WPA2-Personal
    Cifrado                 : CCMP
    BSSID 1                 : aa:bb:cc:00:00:01
         Señal              : 80%
         Banda              : 2,4 GHz
         Canal              : 6
    BSSID 2                 : aa:bb:cc:00:00:02
         Señal              : 40%
         Banda              : 5 GHz
         Canal              : 36
SSID 2 : Libre
    Autenticación           : Abierta
    Cifrado                 : Ninguna
"""
AIRODUMP = """
BSSID, First time seen, Last time seen, channel, Speed, Privacy, Cipher, Authentication, Power, # beacons, # IV, LAN IP, ID-length, ESSID, Key
AA:BB:CC:00:00:09, x, x, 11, 54, WEP, WEP, , -60, 1, 0, 0.0.0.0, 5, Vieja,

Station MAC, First time seen
11:22:33:44:55:66, x
"""
MAC = "AA:BB:CC:00:00:01"


class WirelessTests(unittest.TestCase):
    def test_netsh_spanish_one_row_per_bssid(self):
        nets = parse_netsh(NETSH_ES)
        self.assertEqual([n["rssi_pct"] for n in nets], [80, 40, None])
        self.assertEqual([classify(n) for n in nets], ["wpa2", "wpa2", "abierta"])

    def test_nmcli_escaped_output(self):
        from hardware import wifi_scan
        with patch("hardware.wifi_scan._run") as run:
            run.return_value.returncode = 0
            run.return_value.stdout = r"Mi\:Red:AA\:BB\:CC\:DD\:EE\:FF:6:2437 MHz:70:WPA2 WPA3"
            n = wifi_scan._scan_linux()[0]
        self.assertEqual((n["ssid"], n["frequency_mhz"], classify(n)), ("Mi:Red", 2437, "transicion"))

    def test_unknown_security_is_not_reported_open(self):
        self.assertEqual(classify({"auth": None}), "desconocido")

    def test_scope_limits_severity(self):
        nets = parse_netsh(NETSH_ES)
        self.assertEqual({f.severidad for f in analyze(nets)}, {"Informativo"})
        self.assertIn("Alto", {f.severidad for f in analyze(nets, ["Libre"])})

    def test_unknown_bssid(self):
        found = analyze(parse_netsh(NETSH_ES), ["Casa"], [MAC])
        self.assertEqual(sum("no registrado" in f.nombre for f in found), 1)

    def test_airodump_ignores_stations(self):
        nets = external.Aircrack.parse_csv(AIRODUMP)
        self.assertEqual(len(nets), 1)
        self.assertEqual((nets[0]["ssid"], classify(nets[0])), ("Vieja", "wep"))

    def test_authorization(self):
        auth = grant(MAC.lower(), True)
        require(auth, MAC)
        for bad in (lambda: require(None, MAC), lambda: require(auth, "AA:BB:CC:00:00:02"),
                    lambda: grant(MAC, False)):
            self.assertRaises(NotAuthorized, bad)
        self.assertRaises(ValueError, grant, "--help", True)
        self.assertRaises(NotAuthorized, NativeBluetooth().gatt, MAC, None)
        self.assertRaises(NotAuthorized, external.Caeruleus().assess, MAC, None)

    def test_engines_disable_and_exclude(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "engines.json").write_text('{"disabled": ["kismet"]}')
            engines = registry.load(Path(d, "engines.json"))
        self.assertEqual(engines["kismet"].status()[0], DISABLED)
        for eid in ("wifite", "bluetoolkit", "btlejack", "bluescan"):
            self.assertEqual(engines[eid].status()[0], EXCLUDED)

    def test_local_api_only(self):
        self.assertRaises(EngineError, external._local_json, "http://example.com/x", {})

    def test_deauth_needs_a_burst(self):
        line = "{}|12|AA:BB:CC:00:00:01|"
        rules = external.PcapAnalyzer.rules
        self.assertFalse(rules("\n".join(line.format(i * 60) for i in range(30))))
        self.assertTrue(rules("\n".join(line.format(i / 10) for i in range(30))))

    def test_dfu_not_overstated(self):
        services = [{"uuid": "0000fe59-0000-1000-8000-00805f9b34fb", "characteristics": []}]
        self.assertEqual(bt.analyze_gatt(MAC, services)[0].severidad, "Medio")
        self.assertEqual(bt.analyze_gatt(MAC, []), [])

    def test_caeruleus_drops_secret_values(self):
        found = external.Caeruleus.parse({"address": MAC, "findings": [
            {"title": "x", "severity": "high", "evidence": "SECRETO"}]})
        self.assertNotIn("SECRETO", json.dumps(found[0].as_dict()))

    def test_import_and_export(self):
        with tempfile.TemporaryDirectory() as d:
            session = Session(d)
            source = Path(d, "a.csv")
            source.write_text(AIRODUMP.replace("Vieja", "=1+1"))
            session.own_ssids = ["=1+1"]
            session.import_file(source)
            json_path, csv_path, html_path = session.export()
            report = json.loads(json_path.read_text(encoding="utf-8"))
            self.assertEqual(report["hallazgos"][0]["severidad"], "Crítico")
            with csv_path.open(encoding="utf-8-sig") as handle:
                rows = list(csv.DictReader(handle))
            self.assertTrue(rows[0]["objetivo"].startswith("'="))
            self.assertIn("Cifrado WEP", html_path.read_text(encoding="utf-8"))
