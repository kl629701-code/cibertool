import unittest
from hardware.wifi_metrics import channel_summary, trend
from hardware.wifi_scan import band_from_freq_mhz, frequency_from_channel
from modules.wifi import MODULE, SIM_NETWORKS
from unittest.mock import patch
import hardware.wifi_scan as wifi_scan


class WifiAdvancedTests(unittest.TestCase):
    def test_band_and_frequency(self):
        self.assertEqual(band_from_freq_mhz(2412), "2.4 GHz")
        self.assertEqual(band_from_freq_mhz(5220), "5 GHz")
        self.assertEqual(band_from_freq_mhz(5975), "6 GHz")
        self.assertEqual(frequency_from_channel(1), 2412)

    def test_channel_summary_recommends_lowest_count(self):
        data = channel_summary(SIM_NETWORKS)
        self.assertEqual(data["recommended_24ghz"], 11)
        self.assertEqual(data["network_count"], 5)

    def test_signal_trend(self):
        result = trend([{"rssi_pct": 60}, {"rssi_pct": 80}])
        self.assertEqual(result["range"], 20)
        self.assertFalse(result["stable"])

    def test_nmcli_parser_handles_bssid_and_6ghz(self):
        sample = "Lab:AA:BB:CC:DD:EE:FF:5:5975:65"
        with patch("hardware.wifi_scan._run") as run:
            run.return_value.returncode = 0
            run.return_value.stdout = sample
            result = wifi_scan._scan_linux()
        self.assertEqual(result[0]["bssid"], "AA:BB:CC:DD:EE:FF")
        self.assertEqual(result[0]["frequency_mhz"], 5975)
        self.assertEqual(result[0]["band"], "6 GHz")

    def test_wifi_actions_simulated(self):
        for action in MODULE.actions():
            result = action.func("", True)
            self.assertTrue(result.lines, action.label)


if __name__ == "__main__":
    unittest.main()
