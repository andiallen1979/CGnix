"""Tests for reconciling CGNIX profile intent with resolved ESP-IDF settings."""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))
import cgnix_profile
import cgnix_build_truth


class BuildTruthTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.targets = self.root / "targets"
        shutil.copytree(cgnix_profile.TARGETS_DIR, self.targets)
        self.original_targets = cgnix_profile.TARGETS_DIR
        cgnix_profile.TARGETS_DIR = self.targets
        self.profile_path = self.targets / "yd-esp32-23.profile.json"

    def tearDown(self):
        cgnix_profile.TARGETS_DIR = self.original_targets
        self.tmp.cleanup()

    def resolve(self, path=None):
        return cgnix_profile.resolve_profile_set(path or self.profile_path)

    def write_sdkconfig(self, *, display=True, psram=True, flash_frequency=80, spi_mode="DIO"):
        lines = [
            'CONFIG_IDF_TARGET="esp32s3"',
            "CONFIG_ESPTOOLPY_FLASHSIZE_16MB=y",
            f"CONFIG_ESPTOOLPY_FLASHMODE_{spi_mode}=y",
            f"CONFIG_ESPTOOLPY_FLASHFREQ_{flash_frequency}M=y",
            "CONFIG_ESP_CONSOLE_USB_SERIAL_JTAG=y",
            "CONFIG_CGNIX_DISPLAY_BUILD=y" if display else "# CONFIG_CGNIX_DISPLAY_BUILD is not set",
            "CONFIG_CGNIX_DISPLAY_ENABLE=y" if display else "# CONFIG_CGNIX_DISPLAY_ENABLE is not set",
        ]
        if psram:
            lines += [
                "CONFIG_SPIRAM=y",
                "CONFIG_SPIRAM_MODE_OCT=y",
                "CONFIG_SPIRAM_TYPE_AUTO=y",
                "CONFIG_SPIRAM_SPEED_40M=y",
            ]
        else:
            lines.append("# CONFIG_SPIRAM is not set")
        path = self.root / "sdkconfig"
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return path

    def test_matching_sdkconfig_is_attested(self):
        resolved = self.resolve()
        sdkconfig = self.write_sdkconfig()
        manifest = cgnix_build_truth.attest(resolved, sdkconfig, "v6.1.1")
        self.assertEqual(manifest["manifest_status"], "sdkconfig-attested-pre-build")
        self.assertEqual(manifest["build_attestation"]["status"], "configuration-matched")
        self.assertEqual(manifest["build_attestation"]["driver_link_status"], "not-proven-by-sdkconfig")
        self.assertIsNone(manifest["build_attestation"]["source_revision"])
        self.assertTrue(manifest["build_attestation"]["build_identity_sha256"])
        self.assertEqual(
            manifest["build_attestation"]["truth_sheet_sha256"],
            manifest["truth_sheet_sha256"],
        )

    def test_flash_frequency_mismatch_is_rejected(self):
        resolved = self.resolve()
        sdkconfig = self.write_sdkconfig(flash_frequency=40)
        with self.assertRaisesRegex(cgnix_build_truth.TruthError, "FLASHFREQ_80M"):
            cgnix_build_truth.attest(resolved, sdkconfig)

    def test_psram_mode_mismatch_is_rejected(self):
        resolved = self.resolve()
        sdkconfig = self.write_sdkconfig()
        text = sdkconfig.read_text(encoding="utf-8").replace(
            "CONFIG_SPIRAM_MODE_OCT=y", "# CONFIG_SPIRAM_MODE_OCT is not set"
        )
        sdkconfig.write_text(text, encoding="utf-8")
        with self.assertRaisesRegex(cgnix_build_truth.TruthError, "SPIRAM_MODE_OCT"):
            cgnix_build_truth.attest(resolved, sdkconfig)

    def test_display_build_mismatch_is_rejected(self):
        resolved = self.resolve()
        sdkconfig = self.write_sdkconfig(display=False)
        with self.assertRaisesRegex(cgnix_build_truth.TruthError, "CGNIX_DISPLAY_BUILD"):
            cgnix_build_truth.attest(resolved, sdkconfig)

    def test_headless_target_attests_without_display_driver(self):
        resolved = self.resolve(self.targets / "yd-esp32-23-headless.profile.json")
        sdkconfig = self.write_sdkconfig(display=False)
        manifest = cgnix_build_truth.attest(resolved, sdkconfig)
        self.assertEqual(manifest["build_attestation"]["status"], "configuration-matched")
        self.assertFalse(manifest["hardware"]["build_features"]["display"])

    def test_psram_can_be_present_but_not_enabled_in_image(self):
        spec = json.loads(self.profile_path.read_text(encoding="utf-8"))
        spec["target"]["memory"]["psram"]["build_enable"] = False
        self.profile_path.write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")
        resolved = self.resolve()
        sdkconfig = self.write_sdkconfig(psram=False)
        manifest = cgnix_build_truth.attest(resolved, sdkconfig)
        self.assertTrue(manifest["hardware"]["memory"]["psram"]["present"])
        self.assertFalse(manifest["hardware"]["memory"]["psram"]["build_enable"])

    def test_attestation_writes_json_report_and_c_header(self):
        resolved = self.resolve()
        sdkconfig = self.write_sdkconfig()
        manifest = cgnix_build_truth.attest(resolved, sdkconfig)
        outdir = self.root / "truth"
        outdir.mkdir()
        (outdir / "cgnix-hardware-truth.json").write_text(
            json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
        )
        (outdir / "cgnix-hardware-truth.txt").write_text(
            cgnix_build_truth.render_report(manifest), encoding="utf-8"
        )
        cgnix_build_truth.write_header(manifest, outdir / "cgnix_hardware_truth.h")
        header = (outdir / "cgnix_hardware_truth.h").read_text(encoding="utf-8")
        self.assertIn("CGNIX_HARDWARE_TRUTH_TARGET_ID", header)
        self.assertIn("CGNIX_HARDWARE_TRUTH_BUILD_ID", header)
        self.assertIn(manifest["build_attestation"]["build_identity_sha256"], header)
        self.assertIn("cgnix_hardware_truth_json", header)
        self.assertIn(manifest["truth_sheet_sha256"], header)


    def test_build_identity_changes_with_source_revision(self):
        resolved = self.resolve()
        sdkconfig = self.write_sdkconfig()
        first = cgnix_build_truth.attest(resolved, sdkconfig, "v6.1.1", "revision-a")
        second = cgnix_build_truth.attest(resolved, sdkconfig, "v6.1.1", "revision-b")
        self.assertNotEqual(
            first["build_attestation"]["build_identity_sha256"],
            second["build_attestation"]["build_identity_sha256"],
        )

    def test_attestor_rejects_non_profile_resolution_input(self):
        resolved = self.resolve()
        resolved["manifest_status"] = "sdkconfig-attested-pre-build"
        with self.assertRaisesRegex(cgnix_build_truth.TruthError, "not a CGNIX pre-build"):
            cgnix_build_truth.attest(resolved, self.write_sdkconfig())

    def test_truth_sheet_hash_scope_is_explicit(self):
        resolved = self.resolve()
        manifest = cgnix_build_truth.attest(resolved, self.write_sdkconfig())
        self.assertIn("canonical UTF-8 JSON", manifest["truth_sheet_hash_scope"])
        self.assertIn("before adding truth_sheet_sha256", manifest["truth_sheet_hash_scope"])


if __name__ == "__main__":
    unittest.main()
