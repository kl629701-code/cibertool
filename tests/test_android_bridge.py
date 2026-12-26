import unittest
from unittest.mock import patch

from android_native import devices, runtime, wifi
from hardware import lan_devices, serial_port
from modules.infrared import parse_signal
from wireless_diagnostics.wifi.analysis import classify


class AndroidBridgeTests(unittest.TestCase):
    def test_permissions_depend_on_api(self):
        self.assertNotIn("android.permission.BLUETOOTH_SCAN", runtime.permissions_for("ble_scan", 30))
        self.assertIn("android.permission.BLUETOOTH_SCAN", runtime.permissions_for("ble_scan", 31))
        self.assertEqual(runtime.permissions_for("ble_connect", 24), [])

    def test_capabilities_to_security(self):
        cases = {"[ESS]": "abierta", "[WPA2-PSK-CCMP][ESS]": "wpa2", "[RSN-SAE-CCMP]": "wpa3",
                 "[WPA2-PSK-CCMP][RSN-PSK+SAE-CCMP]": "transicion", "[WEP]": "wep",
                 "[RSN-OWE-CCMP]": "owe", "[WPA-PSK-TKIP]": "wpa", "[WAPI-PSK]": "desconocido"}
        for caps, expected in cases.items():
            self.assertEqual(classify({"auth": wifi.auth_from_capabilities(caps)}), expected, caps)

    def test_channels(self):
        self.assertEqual(wifi.channel_band(2437), (6, "2.4 GHz"))
        self.assertEqual(wifi.channel_band(5180), (36, "5 GHz"))
        self.assertEqual(wifi.channel_band(5955), (1, "6 GHz"))

    def test_gatt_rows(self):
        services = devices.parse_services(["s1\t\t0", "s1\tc1\t10"])
        self.assertEqual(services[0]["characteristics"][0]["properties"], ["read", "write"])

    def test_nec(self):
        frequency, pattern = parse_signal("NEC;0x04;0x08")
        self.assertEqual((frequency, len(pattern), pattern[:2]), (38000, 67, [9000, 4500]))
        self.assertRaises(ValueError, devices.nec_pattern, 300, 0)

    def test_arp_blocked_on_android_10(self):
        with patch("android_native.runtime.is_android", return_value=True), \
                patch("android_native.runtime.sdk", return_value=29):
            self.assertRaises(RuntimeError, lan_devices.scan)

    def test_serial_validation(self):
        self.assertRaises(ValueError, serial_port.exchange, "", 9600)
        self.assertRaises(ValueError, serial_port.exchange, "x", 1234)
