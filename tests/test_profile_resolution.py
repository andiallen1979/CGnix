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


if __name__ == "__main__":
    unittest.main()
