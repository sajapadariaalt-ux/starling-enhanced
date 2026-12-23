import importlib.util
import pathlib
import tempfile
import unittest
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("starling_modc", ROOT / "tools/starling_modc.py")
mod = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(mod)

class ModCompilerTests(unittest.TestCase):
    def test_scaffold_and_validation(self):
        with tempfile.TemporaryDirectory() as temp:
            project = pathlib.Path(temp) / "demo"
            mod.scaffold(project, "demo_mod", "Demo Mod")
            text = (project / "sunrise-mod.toml").read_text().replace(
                "REPLACE_WITH_EXACT_GAME_BUILD_COMMIT", "a" * 40)
            (project / "sunrise-mod.toml").write_text(text)
            manifest = mod.validate_dir(project)
            self.assertEqual(manifest["id"], "demo_mod")
            self.assertNotIn("\\nuse mod_api", (project / "src/lib.rs").read_text())
            self.assertEqual(mod.ABI, "armeabi-v7a")
            package = pathlib.Path(temp) / "demo_mod.smod"
            mod.pack(project, package)
            packed, cargo = mod.read_package(package)
            self.assertEqual(packed["id"], "demo_mod")
            self.assertEqual(cargo["package"]["name"], "demo_mod")


    def test_placeholder_game_pin_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            project = pathlib.Path(temp) / "demo"
            mod.scaffold(project, "demo_mod", "Demo Mod")
            with self.assertRaises(SystemExit):
                mod.validate_dir(project)

    def test_arm64_is_not_selected(self):
        self.assertEqual(mod.ABI, "armeabi-v7a")
        self.assertEqual(mod.RUST_TARGET, "armv7-linux-androideabi")

    def test_invalid_id_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaises(SystemExit):
                mod.scaffold(pathlib.Path(temp) / "bad", "Bad-ID", "Bad")

    def test_package_path_traversal_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            package = pathlib.Path(temp) / "evil.smod"
            with zipfile.ZipFile(package, "w") as z:
                z.writestr("../escape", "bad")
            with self.assertRaises(SystemExit):
                mod.read_package(package)

    def test_package_repeated_separator_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            package = pathlib.Path(temp) / "alias.smod"
            with zipfile.ZipFile(package, "w") as z:
                z.writestr("src//lib.rs", "bad")
            with self.assertRaises(SystemExit):
                mod.read_package(package)

if __name__ == "__main__":
    unittest.main()
