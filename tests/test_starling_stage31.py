import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools" / "starling_stage31.py"

class Stage31Tests(unittest.TestCase):
    def test_source_audit_contracts(self):
        result = subprocess.run([sys.executable, str(TOOL), "audit"], cwd=ROOT,
                                text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        report = json.loads(result.stdout)
        self.assertTrue(report["all_checks_pass"])
        self.assertEqual(report["target_abi"], "armeabi-v7a")

    def test_missing_bundle_index_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            result = subprocess.run([sys.executable, str(TOOL), "verify", temp],
                                    cwd=ROOT, text=True, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("native-mods.json", result.stderr)

    def test_stage_refuses_to_overwrite_existing_mods_by_default(self):
        with tempfile.TemporaryDirectory() as temp:
            private = pathlib.Path(temp) / "private"
            target = private / "native-libs"
            target.mkdir(parents=True)
            (target / "keep.txt").write_text("existing user data")
            bundle = pathlib.Path(temp) / "bundle"
            bundle.mkdir()
            result = subprocess.run([sys.executable, str(TOOL), "stage", str(bundle), str(private)],
                                    cwd=ROOT, text=True, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("refusing to replace existing mods", result.stderr)
            self.assertEqual((target / "keep.txt").read_text(), "existing user data")

if __name__ == "__main__":
    unittest.main()
