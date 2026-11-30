import unittest

from backend.qcy_protocol import (
    AUTO_OFF_DISABLED,
    KEY_LEFT_DOUBLE,
    AncMode,
    BatteryLevels,
    EqBand,
    EqParams,
    FirmwareVersion,
    QcyAdvertisement,
    WearingDetectionState,
    build_anc_command,
    build_dual_device_command,
    build_eq_v2_command,
    build_find_earbuds_command,
    build_game_mode_command,
    build_in_ear_detection_command,
    build_ldac_command,
    build_power_off_command,
    build_request_data_command,
    build_sleep_mode_command,
    build_sound_balance_command,
    derive_ble_random_candidates_from_classic,
    parse_eq_data,
    parse_eq_v2_params,
    parse_key_function_data,
    parse_packet,
    parse_power_off_minutes,
    serialize_key_functions,
)


class TestQcyHt08Protocol(unittest.TestCase):
    def test_anti_wind_command_exact_bytes(self) -> None:
        pkt = build_anc_command(AncMode.ANTI_WIND)
        self.assertEqual(pkt, bytes([0xFF, 0x05, 0x17, 0x03, 0x01, 0x04, 0x00]))

    def test_all_anc_modes_and_roundtrip(self) -> None:
        expected = {
            AncMode.ADAPTIVE: bytes([0xFF, 0x05, 0x17, 0x03, 0x01, 0x05, 0x00]),
            AncMode.INDOOR: bytes([0xFF, 0x05, 0x17, 0x03, 0x01, 0x01, 0x02]),
            AncMode.COMMUTING: bytes([0xFF, 0x05, 0x17, 0x03, 0x01, 0x02, 0x02]),
            AncMode.NOISY: bytes([0xFF, 0x05, 0x17, 0x03, 0x01, 0x03, 0x02]),
            AncMode.ANTI_WIND: bytes([0xFF, 0x05, 0x17, 0x03, 0x01, 0x04, 0x00]),
            AncMode.TRANSPARENCY: bytes([0xFF, 0x05, 0x17, 0x03, 0x03, 0x01, 0x04]),
            AncMode.OFF: bytes([0xFF, 0x05, 0x17, 0x03, 0x02, 0x00, 0x00]),
        }
        for mode, raw in expected.items():
            pkt = build_anc_command(mode)
            self.assertEqual(pkt, raw, f"Falha para {mode}")
            parsed = parse_packet(pkt)
            self.assertEqual(len(parsed), 1)
            op, params = parsed[0]
            self.assertEqual(op, 0x17)
            self.assertEqual(AncMode.from_ack(params[0], params[1], params[2]), mode)

    def test_transparency_level_zero_remaps_subscene(self) -> None:
        pkt = build_anc_command(AncMode.TRANSPARENCY, level=0)
        self.assertEqual(pkt, bytes([0xFF, 0x05, 0x17, 0x03, 0x03, 0x02, 0x00]))

    def test_classic_to_ble_random_derivation(self) -> None:
        cands = derive_ble_random_candidates_from_classic(0x801122334455)
        self.assertEqual(cands[0], 0xC01122334456)

    def test_wearing_detection_0x2c(self) -> None:
        ws = WearingDetectionState.parse([0x00, 0x01, 0x01, 0x00])
        self.assertIsNotNone(ws)
        assert ws is not None
        self.assertFalse(ws.enabled)
        self.assertEqual(
            ws.build_set_command(True),
            bytes([0xFF, 0x06, 0x2C, 0x04, 0x01, 0x01, 0x01, 0x02]),
        )

    def test_toggle_and_feature_commands(self) -> None:
        self.assertEqual(build_game_mode_command(True), bytes([0xFF, 0x03, 0x09, 0x01, 0x01]))
        self.assertEqual(build_game_mode_command(False), bytes([0xFF, 0x03, 0x09, 0x01, 0x02]))
        self.assertEqual(build_sleep_mode_command(True), bytes([0xFF, 0x03, 0x10, 0x01, 0x01]))
        self.assertEqual(build_in_ear_detection_command(False), bytes([0xFF, 0x03, 0x06, 0x01, 0x02]))
        self.assertEqual(build_ldac_command(True), bytes([0xFF, 0x03, 0x23, 0x01, 0x01]))
        self.assertEqual(build_dual_device_command(True), bytes([0xFF, 0x03, 0x24, 0x01, 0x01]))
        self.assertEqual(build_find_earbuds_command(True), bytes([0xFF, 0x03, 0x05, 0x01, 0x01]))
        self.assertEqual(build_sound_balance_command(50), bytes([0xFF, 0x03, 0x16, 0x01, 0x32]))
        self.assertEqual(build_request_data_command(0x17), bytes([0xFF, 0x03, 0xFE, 0x01, 0x17]))

    def test_auto_off_roundtrip(self) -> None:
        pkt = build_power_off_command(AUTO_OFF_DISABLED)
        op, params = parse_packet(pkt)[0]
        self.assertEqual(op, 0x14)
        self.assertEqual(parse_power_off_minutes(params), AUTO_OFF_DISABLED)

        pkt60 = build_power_off_command(60)
        self.assertEqual(parse_power_off_minutes(parse_packet(pkt60)[0][1]), 60)

    def test_advertisement_ht08_vendor_and_battery(self) -> None:
        payload = bytearray(20)
        payload[0] = 0x4D
        payload[1] = 0x4A
        payload[5] = 85 | 0x80
        payload[6] = 90
        payload[7] = 0
        payload[11:17] = bytes([0x22, 0x11, 0x33, 0x66, 0x55, 0x44])
        adv = QcyAdvertisement.parse(payload)
        self.assertIsNotNone(adv)
        assert adv is not None
        self.assertEqual(adv.vendor_id, 19786)
        self.assertEqual(adv.left_battery, 85)
        self.assertTrue(adv.left_charging)
        self.assertEqual(adv.right_battery, 90)
        self.assertEqual(adv.control_mac, "11:22:33:44:55:66")

        batt = BatteryLevels.from_bytes([95, 100, 0]).merged_with(adv)
        self.assertEqual(batt.left, 95)
        self.assertEqual(batt.right, 100)
        self.assertIsNone(batt.case_level)

    def test_eq_v2_and_simple_char_roundtrip(self) -> None:
        eq = EqParams(
            preset_index=8,
            master_gain_db=-1.5,
            bands=[EqBand(freq_hz=31, gain_db=3.5, q=1.0, band_type=0)],
        )
        pkt = build_eq_v2_command(eq)
        op, params = parse_packet(pkt)[0]
        self.assertEqual(op, 0x22)
        parsed = parse_eq_v2_params(params)
        self.assertIsNotNone(parsed)
        assert parsed is not None
        self.assertEqual(parsed.preset_index, 8)
        self.assertEqual(parsed.bands[0].freq_hz, 31)
        self.assertAlmostEqual(parsed.bands[0].gain_db, 3.5, places=2)

        simple = parse_eq_data([1] + [0] * 10)
        self.assertIsNotNone(simple)
        assert simple is not None
        self.assertEqual(simple.preset_index, 1)
        self.assertEqual(len(simple.bands), 10)

    def test_key_functions_roundtrip_ignores_zero_padding(self) -> None:
        raw = bytes.fromhex("0100020003010401050406030700080000000000")
        parsed = parse_key_function_data(raw)
        self.assertNotIn(0x00, parsed)
        self.assertEqual(parsed[KEY_LEFT_DOUBLE], 0x01)
        self.assertEqual(parse_key_function_data(serialize_key_functions(parsed)), parsed)

    def test_firmware_version_parse(self) -> None:
        self.assertEqual(FirmwareVersion.from_bytes([2, 0, 6, 2, 0, 6]).display(), "2.0.6")
        self.assertEqual(FirmwareVersion.from_bytes([1, 2, 3, 1, 2, 4]).display(), "E: 1.2.3 / D: 1.2.4")


if __name__ == "__main__":
    unittest.main()
