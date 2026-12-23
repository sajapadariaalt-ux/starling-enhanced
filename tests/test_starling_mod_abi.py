import importlib.util, pathlib, struct, unittest
ROOT = pathlib.Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("starling_mod_abi", ROOT / "tools/starling_mod_abi.py")
mod = importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(mod)
def elf(bits, machine, endian=1):
    ident = bytearray(b"\x7fELF" + bytes([1 if bits == 32 else 2, endian, 1, 0, 0])); ident.extend(bytes(7))
    return bytes(ident) + struct.pack(("<" if endian == 1 else ">") + "HHI", 3, machine, 1) + bytes(64)
class AbiTests(unittest.TestCase):
    def test_armv7_detected_and_accepted(self):
        info = mod.inspect_elf(elf(32, 40)); self.assertEqual(info["abi"], "armeabi-v7a")
        self.assertTrue(mod.check_target(info, "armeabi-v7a", mod.load_config())["compatible_architecture"])
    def test_arm64_rejected_for_armv7(self):
        info = mod.inspect_elf(elf(64, 183)); self.assertFalse(mod.check_target(info, "armeabi-v7a", mod.load_config())["compatible_architecture"])
    def test_unknown_machine_rejected(self):
        info = mod.inspect_elf(elf(32, 999)); self.assertFalse(mod.check_target(info, "armeabi-v7a", mod.load_config())["compatible_architecture"])
    def test_invalid_elf_rejected(self):
        with self.assertRaises(ValueError): mod.inspect_elf(b"not an elf")
    def test_big_endian_header_supported(self):
        self.assertEqual(mod.inspect_elf(elf(32, 40, 2))["abi"], "armeabi-v7a")
if __name__ == "__main__": unittest.main()
