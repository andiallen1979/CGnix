"""Unit tests for CGNIX hardware profile resolution (stdlib only)."""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))
import cgnix_profile


class ProfileResolutionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.targets = Path(self.tmp.name) / "targets"
        shutil.copytree(cgnix_profile.TARGETS_DIR, self.targets)
        self.original_targets = cgnix_profile.TARGETS_DIR
        cgnix_profile.TARGETS_DIR = self.targets
        self.spec_path = self.targets / "yd-esp32-23.profile.json"

    def tearDown(self):
        cgnix_profile.TARGETS_DIR = self.original_targets
        self.tmp.cleanup()

    def read_spec(self):
        return json.loads(self.spec_path.read_text(encoding="utf-8"))

    def write_spec(self, value):
        self.spec_path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")

    def test_current_yd_target_resolves(self):
        result = cgnix_profile.resolve_profile_set(self.spec_path)
        self.assertEqual(result["profiles"]["soc"]["id"], "esp32s3")
        self.assertEqual(result["profiles"]["board"]["id"], "yd-esp32-23")
        self.assertEqual(result["profiles"]["addons"][0]["id"], "gmt020-02-8p")
        self.assertEqual(result["hardware"]["devices"][0]["physical_presence"], True)
        self.assertEqual(result["hardware"]["devices"][0]["connected_or_wired"], True)
        self.assertEqual(result["hardware"]["devices"][0]["driver_build_requested"], True)
        assigned = {item["gpio"] for item in result["hardware"]["pin_assignments"]}
        self.assertEqual(assigned, {9, 10, 11, 12, 14})

    def test_headless_target_is_valid(self):
        spec = self.read_spec()
        spec["target"]["addons"] = []
        spec["target"]["build"]["features"]["display"] = False
        self.write_spec(spec)
        result = cgnix_profile.resolve_profile_set(self.spec_path)
        self.assertEqual(result["hardware"]["devices"], [])
        self.assertEqual(result["hardware"]["pin_assignments"], [])

    def test_duplicate_or_reserved_pin_is_rejected(self):
        spec = self.read_spec()
        spec["target"]["addons"][0]["connections"]["cs"]["gpio"] = 12
        self.write_spec(spec)
        with self.assertRaisesRegex(cgnix_profile.ProfileError, "GPIO12|reserved"):
            cgnix_profile.resolve_profile_set(self.spec_path)

    def test_non_bonded_gpio_is_rejected(self):
        spec = self.read_spec()
        spec["target"]["addons"][0]["connections"]["cs"]["gpio"] = 22
        self.write_spec(spec)
        with self.assertRaisesRegex(cgnix_profile.ProfileError, "not in the SoC profile"):
            cgnix_profile.resolve_profile_set(self.spec_path)

    def test_required_addon_signal_must_be_connected(self):
        spec = self.read_spec()
        del spec["target"]["addons"][0]["connections"]["iovcc"]
        self.write_spec(spec)
        with self.assertRaisesRegex(cgnix_profile.ProfileError, "iovcc"):
            cgnix_profile.resolve_profile_set(self.spec_path)

    def test_board_and_target_soc_profiles_must_match(self):
        spec = self.read_spec()
        spec["target"]["soc_profile"] = "soc/esp32s31.json"
        self.write_spec(spec)
        with self.assertRaisesRegex(cgnix_profile.ProfileError, "board profile references SoC"):
            cgnix_profile.resolve_profile_set(self.spec_path)

    def test_profile_path_cannot_escape_targets_directory(self):
        spec = self.read_spec()
        spec["target"]["soc_profile"] = "../../outside.json"
        self.write_spec(spec)
        with self.assertRaisesRegex(cgnix_profile.ProfileError, "escapes targets"):
            cgnix_profile.resolve_profile_set(self.spec_path)


    def test_board_integrated_rgb_is_preserved_as_expected_inventory(self):
        result = cgnix_profile.resolve_profile_set(self.spec_path)
        rgb = result["hardware"]["board_integrated_devices"][0]
        self.assertEqual(rgb["instance"], "onboard_rgb")
        self.assertEqual(rgb["gpio"], 48)
        self.assertEqual(rgb["found_state"], "not-probed")
        self.assertIn("not verified", rgb["evidence_status"])

    def test_octal_memory_pin_use_is_reported_as_caution(self):
        spec = self.read_spec()
        spec["target"]["addons"][0]["connections"]["cs"]["gpio"] = 34
        self.write_spec(spec)
        result = cgnix_profile.resolve_profile_set(self.spec_path)
        self.assertTrue(any("GPIO34" in warning and "flash/PSRAM" in warning
                            for warning in result["validation"]["warnings"]))

    def test_addon_power_rail_voltage_must_match_module_limits(self):
        spec = self.read_spec()
        spec["target"]["power"]["rails"]["3v3"]["voltage_v"] = 5.0
        self.write_spec(spec)
        with self.assertRaisesRegex(cgnix_profile.ProfileError, "outside module range"):
            cgnix_profile.resolve_profile_set(self.spec_path)

    def test_signal_references_a_declared_target_bus(self):
        spec = self.read_spec()
        spec["target"]["addons"][0]["connections"]["sclk"]["bus"] = "spi9"
        self.write_spec(spec)
        with self.assertRaisesRegex(cgnix_profile.ProfileError, "not declared in target.buses"):
            cgnix_profile.resolve_profile_set(self.spec_path)

    def test_resolve_writes_prebuild_manifest_and_report(self):
        result = cgnix_profile.resolve_profile_set(self.spec_path)
        outdir = Path(self.tmp.name) / "output"
        cgnix_profile.write_outputs(result, outdir)
        manifest = json.loads((outdir / "cgnix-hardware-truth.json").read_text(encoding="utf-8"))
        report = (outdir / "cgnix-hardware-truth.txt").read_text(encoding="utf-8")
        self.assertEqual(manifest["manifest_status"], "pre-build-profile-resolution-only")
        self.assertIn('"found_state": "not-probed"', (outdir / "cgnix-hardware-truth.json").read_text(encoding="utf-8"))
        self.assertIn("not the final firmware build truth sheet", report)


    def test_configured_bus_is_exported_to_manifest(self):
        result = cgnix_profile.resolve_profile_set(self.spec_path)
        bus = result["hardware"]["buses"][0]
        self.assertEqual(bus["id"], "spi2")
        self.assertEqual(bus["controller"], "SPI2")
        self.assertEqual(bus["clock_hz"], 10_000_000)
        self.assertEqual(bus["mode"], 0)

    def test_bus_reference_must_be_declared(self):
        spec = self.read_spec()
        del spec["target"]["buses"]["spi2"]
        self.write_spec(spec)
        with self.assertRaisesRegex(cgnix_profile.ProfileError, "not declared in target.buses"):
            cgnix_profile.resolve_profile_set(self.spec_path)

    def test_bus_controller_must_exist_on_selected_soc(self):
        spec = self.read_spec()
        spec["target"]["buses"]["spi2"]["controller"] = "SPI9"
        self.write_spec(spec)
        with self.assertRaisesRegex(cgnix_profile.ProfileError, "controller 'SPI9' is not available"):
            cgnix_profile.resolve_profile_set(self.spec_path)

    def test_spi_mode_must_be_supported(self):
        spec = self.read_spec()
        spec["target"]["buses"]["spi2"]["mode"] = 4
        self.write_spec(spec)
        with self.assertRaisesRegex(cgnix_profile.ProfileError, "mode must be an integer from 0 through 3"):
            cgnix_profile.resolve_profile_set(self.spec_path)

    def test_bus_type_must_match_addon_signal_interface(self):
        spec = self.read_spec()
        spec["target"]["buses"]["spi2"]["type"] = "i2c"
        spec["target"]["buses"]["spi2"]["controller"] = "I2C0"
        spec["target"]["buses"]["spi2"].pop("mode")
        spec["target"]["buses"]["spi2"]["clock_hz"] = 400_000
        self.write_spec(spec)
        with self.assertRaisesRegex(cgnix_profile.ProfileError, "requires spi bus, not 'i2c'"):
            cgnix_profile.resolve_profile_set(self.spec_path)


    def test_spi_clock_and_data_wires_can_be_shared_on_same_bus(self):
        spec = self.read_spec()
        second = json.loads(json.dumps(spec["target"]["addons"][0]))
        second["instance"] = "display1"
        second["connections"]["cs"]["gpio"] = 15
        second["connections"]["dc"]["gpio"] = 16
        second["connections"]["reset"]["gpio"] = 17
        spec["target"]["addons"].append(second)
        self.write_spec(spec)
        result = cgnix_profile.resolve_profile_set(self.spec_path)
        assignments = {item["gpio"]: item["owners"] for item in result["hardware"]["pin_assignments"]}
        self.assertEqual(len(assignments[12]), 2)
        self.assertTrue(all(owner["shareable"] for owner in assignments[12]))

    def test_chip_select_gpio_cannot_be_shared_between_devices(self):
        spec = self.read_spec()
        second = json.loads(json.dumps(spec["target"]["addons"][0]))
        second["instance"] = "display1"
        second["connections"]["dc"]["gpio"] = 16
        second["connections"]["reset"]["gpio"] = 17
        spec["target"]["addons"].append(second)
        self.write_spec(spec)
        with self.assertRaisesRegex(cgnix_profile.ProfileError, "GPIO10 has conflicting assignments"):
            cgnix_profile.resolve_profile_set(self.spec_path)

    def test_spi_signal_requires_bus_binding(self):
        spec = self.read_spec()
        del spec["target"]["addons"][0]["connections"]["sclk"]["bus"]
        self.write_spec(spec)
        with self.assertRaisesRegex(cgnix_profile.ProfileError, "must reference a configured spi bus"):
            cgnix_profile.resolve_profile_set(self.spec_path)

    def test_separate_headless_profile_resolves_without_addons_or_buses(self):
        headless_path = self.targets / "yd-esp32-23-headless.profile.json"
        result = cgnix_profile.resolve_profile_set(headless_path)
        self.assertEqual(result["target"]["id"], "yd-esp32-23-headless")
        self.assertEqual(result["hardware"]["devices"], [])
        self.assertEqual(result["hardware"]["buses"], [])
        self.assertFalse(result["hardware"]["build_features"]["display"])


    def test_profile_configure_generates_sdkconfig_and_board_header(self):
        manifest = cgnix_profile.resolve_profile_set(self.spec_path)
        outdir = Path(self.tmp.name) / "generated"
        record = cgnix_profile.configure_profile_set(manifest, outdir, Path(self.tmp.name) / "resolved")
        sdk = (outdir / "sdkconfig.defaults.generated").read_text(encoding="utf-8")
        header = (outdir / "cgnix_board_config.h").read_text(encoding="utf-8")
        self.assertEqual(record["status"], "generated-build-inputs-not-compiled")
        self.assertEqual((outdir / "idf-target.txt").read_text().strip(), "esp32s3")
        self.assertIn("CONFIG_CGNIX_DISPLAY_BUILD=y", sdk)
        self.assertIn("CONFIG_CGNIX_DISPLAY_ENABLE=y", sdk)
        self.assertIn("#define CGNIX_PIN_LCD_SCLK 12", header)
        self.assertIn("#define CGNIX_PIN_LCD_DC 9", header)
        self.assertIn("#define CGNIX_LCD_CLOCK_HZ 10000000", header)
        self.assertIn("#define CGNIX_LCD_COLOR_INVERSION 1", header)
        self.assertIn("#define CGNIX_LCD_RGB_ORDER_BGR 0", header)
        self.assertTrue((outdir / "cgnix-build-configuration.json").is_file())

    def test_headless_profile_configures_display_out(self):
        headless = self.targets / "yd-esp32-23-headless.profile.json"
        manifest = cgnix_profile.resolve_profile_set(headless)
        outdir = Path(self.tmp.name) / "headless-generated"
        record = cgnix_profile.configure_profile_set(manifest, outdir, Path(self.tmp.name) / "resolved-headless")
        sdk = (outdir / "sdkconfig.defaults.generated").read_text(encoding="utf-8")
        self.assertIsNone(record["display"])
        self.assertIn("CONFIG_CGNIX_DISPLAY_BUILD=n", sdk)
        self.assertIn("CONFIG_CGNIX_DISPLAY_ENABLE=n", sdk)

    def test_profile_build_inputs_reject_unsupported_display_rotation(self):
        addon = self.targets / "addons" / "gmt020-02-8p.json"
        value = json.loads(addon.read_text(encoding="utf-8"))
        value["device"]["display"]["rotation"] = 90
        addon.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")
        manifest = cgnix_profile.resolve_profile_set(self.spec_path)
        with self.assertRaisesRegex(cgnix_profile.ProfileError, "rotation 0 only"):
            cgnix_profile._build_inputs(manifest)


    def test_board_profile_does_not_reserve_external_display_gpio(self):
        result = cgnix_profile.resolve_profile_set(self.targets / "yd-esp32-23-headless.profile.json")
        self.assertEqual(result["hardware"]["pin_reservations"], [])
        self.assertEqual(result["hardware"]["pin_assignments"], [])

    def test_same_soc_controller_cannot_have_two_active_bus_configs(self):
        spec = self.read_spec()
        spec["target"]["buses"]["spi2-alt"] = {
            "type": "spi",
            "controller": "SPI2",
            "enabled": True,
            "clock_hz": 5_000_000,
            "mode": 0
        }
        self.write_spec(spec)
        with self.assertRaisesRegex(cgnix_profile.ProfileError, "enabled by both target buses"):
            cgnix_profile.resolve_profile_set(self.spec_path)

    def test_malformed_soc_pin_list_is_reported_cleanly(self):
        soc_path = self.targets / "soc/esp32s3.json"
        soc = json.loads(soc_path.read_text(encoding="utf-8"))
        soc["constraints"]["gpio"]["strap_pins"] = ["45", 46]
        soc_path.write_text(json.dumps(soc, indent=2) + "\n", encoding="utf-8")
        with self.assertRaisesRegex(cgnix_profile.ProfileError, "strap_pins contains invalid GPIO"):
            cgnix_profile.resolve_profile_set(self.spec_path)


    def test_physical_psram_can_be_present_but_excluded_from_image(self):
        spec = self.read_spec()
        spec["target"]["memory"]["psram"]["build_enable"] = False
        self.write_spec(spec)
        result = cgnix_profile.resolve_profile_set(self.spec_path)
        self.assertTrue(result["hardware"]["memory"]["psram"]["present"])
        self.assertFalse(result["hardware"]["memory"]["psram"]["build_enable"])

    def test_psram_cannot_be_enabled_when_physically_absent(self):
        spec = self.read_spec()
        spec["target"]["memory"]["psram"]["present"] = False
        self.write_spec(spec)
        with self.assertRaisesRegex(cgnix_profile.ProfileError, "build_enable cannot be true"):
            cgnix_profile.resolve_profile_set(self.spec_path)

    def test_target_memory_population_must_match_board_profile(self):
        spec = self.read_spec()
        spec["target"]["memory"]["psram"]["size_mb"] = 4
        self.write_spec(spec)
        with self.assertRaisesRegex(cgnix_profile.ProfileError, "does not match board module population"):
            cgnix_profile.resolve_profile_set(self.spec_path)


    def test_profile_configure_generates_build_inputs_and_removes_stale_truth_header(self):
        result = cgnix_profile.resolve_profile_set(self.spec_path)
        outdir = Path(self.tmp.name) / "generated"
        outdir.mkdir()
        stale_header = outdir / "cgnix_hardware_truth.h"
        stale_header.write_text("stale target header", encoding="utf-8")
        resolution_dir = Path(self.tmp.name) / "resolved"
        record = cgnix_profile.configure_profile_set(result, outdir, resolution_dir)
        self.assertEqual(record["status"], "generated-build-inputs-not-compiled")
        self.assertFalse(stale_header.exists())
        sdkconfig = (outdir / "sdkconfig.defaults.generated").read_text(encoding="utf-8")
        self.assertIn("CONFIG_SPIRAM=y", sdkconfig)
        self.assertIn("CONFIG_CGNIX_DISPLAY_BUILD=y", sdkconfig)
        self.assertTrue((resolution_dir / "cgnix-hardware-truth.json").is_file())

    def test_profile_configure_keeps_physical_psram_when_image_support_is_off(self):
        spec = self.read_spec()
        spec["target"]["memory"]["psram"]["build_enable"] = False
        self.write_spec(spec)
        result = cgnix_profile.resolve_profile_set(self.spec_path)
        outdir = Path(self.tmp.name) / "generated"
        resolution_dir = Path(self.tmp.name) / "resolved"
        record = cgnix_profile.configure_profile_set(result, outdir, resolution_dir)
        sdkconfig = (outdir / "sdkconfig.defaults.generated").read_text(encoding="utf-8")
        self.assertNotIn("CONFIG_SPIRAM=y", sdkconfig)
        self.assertIn("PSRAM is physically present but support is disabled", sdkconfig)
        self.assertTrue(record["memory_build_selection"]["psram_physical_present"])
        self.assertFalse(record["memory_build_selection"]["psram_build_enable"])


    def test_peripheral_signal_requires_explicit_gpio_matrix_route(self):
        spec = self.read_spec()
        del spec["target"]["addons"][0]["connections"]["sclk"]["routing"]
        self.write_spec(spec)
        with self.assertRaisesRegex(cgnix_profile.ProfileError, "requires explicit routing"):
            cgnix_profile.resolve_profile_set(self.spec_path)

    def test_matrix_route_must_be_supported_by_soc_profile(self):
        spec = self.read_spec()
        soc_path = self.targets / "soc/esp32s3.json"
        soc = json.loads(soc_path.read_text(encoding="utf-8"))
        soc["gpio"]["matrix"]["supported"] = False
        soc_path.write_text(json.dumps(soc, indent=2) + "\n", encoding="utf-8")
        self.write_spec(spec)
        with self.assertRaisesRegex(cgnix_profile.ProfileError, "gpio-matrix route"):
            cgnix_profile.resolve_profile_set(self.spec_path)

    def test_direct_io_mux_route_requires_documented_signal_pin_route(self):
        spec = self.read_spec()
        spec["target"]["addons"][0]["connections"]["sclk"]["routing"] = "direct-io-mux"
        self.write_spec(spec)
        with self.assertRaisesRegex(cgnix_profile.ProfileError, "direct IO-MUX route"):
            cgnix_profile.resolve_profile_set(self.spec_path)

    def test_gpio48_board_device_keeps_vdd_spi_voltage_caution(self):
        result = cgnix_profile.resolve_profile_set(self.spec_path)
        warnings = result["validation"]["warnings"]
        self.assertTrue(any("GPIO48" in warning and "VDD_SPI/CPU" in warning for warning in warnings))


    def test_soc_profile_revision_must_match_target_lock(self):
        spec = self.read_spec()
        spec["target"]["soc_profile_revision"] = 2
        self.write_spec(spec)
        with self.assertRaisesRegex(cgnix_profile.ProfileError, "does not match selected soc profile revision"):
            cgnix_profile.resolve_profile_set(self.spec_path)

    def test_board_profile_revision_must_match_target_lock(self):
        spec = self.read_spec()
        spec["target"]["board_profile_revision"] = 2
        self.write_spec(spec)
        with self.assertRaisesRegex(cgnix_profile.ProfileError, "does not match selected board profile revision"):
            cgnix_profile.resolve_profile_set(self.spec_path)

    def test_addon_profile_revision_must_match_target_lock(self):
        spec = self.read_spec()
        spec["target"]["addons"][0]["profile_revision"] = 2
        self.write_spec(spec)
        with self.assertRaisesRegex(cgnix_profile.ProfileError, "does not match selected add-on profile revision"):
            cgnix_profile.resolve_profile_set(self.spec_path)

    def test_profile_revisions_are_embedded_in_resolved_truth(self):
        result = cgnix_profile.resolve_profile_set(self.spec_path)
        self.assertEqual(result["target"]["revision"], 2)
        self.assertEqual(result["profiles"]["soc"]["revision"], 1)
        self.assertEqual(result["profiles"]["board"]["revision"], 1)
        self.assertEqual(result["profiles"]["addons"][0]["revision"], 1)


    def test_optional_addon_driver_can_be_built_when_module_is_absent(self):
        spec = self.read_spec()
        addon = spec["target"]["addons"][0]
        addon["present"] = False
        addon["connected"] = False
        addon["driver"]["boot_enable"] = False
        self.write_spec(spec)
        result = cgnix_profile.resolve_profile_set(self.spec_path)
        device = result["hardware"]["devices"][0]
        self.assertTrue(device["driver_build_requested"])
        self.assertFalse(device["physical_presence"])
        self.assertFalse(device["connected_or_wired"])
        self.assertEqual(device["boot_enable_requested"], False)
        self.assertTrue(any("absent or disconnected" in w for w in result["validation"]["warnings"]))

    def test_optional_addon_boot_initialization_requires_connected_hardware(self):
        spec = self.read_spec()
        addon = spec["target"]["addons"][0]
        addon["connected"] = False
        addon["driver"]["boot_enable"] = True
        self.write_spec(spec)
        with self.assertRaisesRegex(cgnix_profile.ProfileError, "boot_enable requires connected=true"):
            cgnix_profile.resolve_profile_set(self.spec_path)


    def test_resolved_truth_carries_soc_gpio_and_peripheral_model(self):
        result = cgnix_profile.resolve_profile_set(self.spec_path)
        soc = result["hardware"]["soc"]
        self.assertEqual(soc["gpio"]["physical_count"], 45)
        self.assertEqual(soc["gpio"]["matrix"]["peripheral_input_signals"], 175)
        self.assertEqual(soc["gpio"]["matrix"]["peripheral_output_signals"], 184)
        self.assertIn("i2s", soc["peripherals"])

    def test_resolved_truth_carries_board_quirks_and_gpio48_voltage_caveat(self):
        result = cgnix_profile.resolve_profile_set(self.spec_path)
        board = result["hardware"]["board"]
        self.assertTrue(any(q["id"] == "rgb-addressable-led-gpio48" for q in board["quirks"]))
        rgb = board["board_devices"][0]
        self.assertEqual(rgb["gpio"], 48)
        self.assertIn("VDD_SPI", rgb["voltage_domain"])
        self.assertEqual(rgb["found_state"], "not-probed")

    def test_resolved_truth_carries_addon_electrical_requirements_and_provenance(self):
        result = cgnix_profile.resolve_profile_set(self.spec_path)
        device = result["hardware"]["devices"][0]
        self.assertEqual(device["module"]["model"], "GMT020-02")
        self.assertEqual(device["requirements"]["signals"][0]["name"], "sclk")
        self.assertIn("source_documents", device)
        self.assertEqual(device["found_state"], "not-probed")

    def test_driver_can_be_built_for_disconnected_optional_addon(self):
        spec = self.read_spec()
        addon = spec["target"]["addons"][0]
        addon["connected"] = False
        addon["driver"]["boot_enable"] = False
        self.write_spec(spec)
        result = cgnix_profile.resolve_profile_set(self.spec_path)
        device = result["hardware"]["devices"][0]
        self.assertTrue(device["driver_build_requested"])
        self.assertFalse(device["connected_or_wired"])
        self.assertFalse(device["boot_enable_requested"])


if __name__ == "__main__":
    unittest.main()
