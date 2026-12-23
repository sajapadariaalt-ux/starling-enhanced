#!/usr/bin/env python3
"""Starling Enhanced Stage 3.1: audit, verify and stage ARM32 native mod outputs.

This does not build APKs or modify Minecraft downloads, accounts, saves or game versions.
The game already reads native libraries from SUNRISE_PRIVATE/native-libs.
"""
from __future__ import annotations
import argparse, hashlib, json, os, shutil, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ABI = "armeabi-v7a"
RUST_TARGET = "armv7-linux-androideabi"
NDK_TRIPLE = "armv7a-linux-androideabi"

def fail(message: str) -> None:
    raise SystemExit(f"starling-stage31: error: {message}")

def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def audit() -> dict:
    apk = ROOT / "packaging/android/build_apk.py"
    sdk = ROOT / "tools/android_native_sdk.py"
    runtime = ROOT / "crates/sunrise-client/src/android_lib.rs"
    setup = ROOT / "crates/sunrise-client-gameplay/src/game/starling/setup/mod.rs"
    downloader = ROOT / "crates/sunrise-client/src/ha_launcher/browser/download.rs"
    checks = {
        "android_build_has_arm32_target": '"armeabi-v7a": ("armv7-linux-androideabi", "armv7a-linux-androideabi", "arm-linux-androideabi")' in apk.read_text(),
        "native_sdk_accepts_abi": '--abi' in sdk.read_text() and 'build_apk.TARGETS[abi]' in sdk.read_text(),
        "runtime_reads_native_libraries": 'private.join(NATIVE_LIBRARIES)' in runtime.read_text() and 'native-mods.json' in runtime.read_text(),
        "runtime_skips_invalid_mod_bundle": 'native mods left out' in runtime.read_text(),
        "setup_has_existing_java_and_file_preparation_flow": 'preparer::' in setup.read_text() and 'Stage::' in setup.read_text(),
        "downloader_uses_https_and_integrity_checks": 'https_address' in downloader.read_text() and 'checksum' in downloader.read_text().lower(),
    }
    return {
        "format": 1, "stage": "3.1", "target_abi": ABI,
        "rust_target": RUST_TARGET, "ndk_triple": NDK_TRIPLE,
        "checks": checks, "all_checks_pass": all(checks.values()),
        "scope": "Source audit only; not a device/runtime test and not an APK build."
    }

def verify(bundle: Path) -> dict:
    index = bundle / "native-mods.json"
    if not index.is_file():
        fail(f"missing {index.name}; build the mods with tools/starling_modc.py first")
    try:
        data = json.loads(index.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        fail(f"invalid native-mods.json: {exc}")
    rows = data.get("libraries")
    if not isinstance(rows, list):
        fail("native-mods.json has no libraries array")
    checked = []
    abi_tool = ROOT / "tools/starling_mod_abi.py"
    for row in rows:
        if not isinstance(row, dict):
            fail("invalid library entry in native-mods.json")
        name = row.get("file")
        mod_id = row.get("mod")
        held_mods = row.get("mods") if isinstance(row.get("mods"), list) else [mod_id]
        if not isinstance(name, str) or Path(name).name != name or not name.endswith(".so"):
            fail(f"unsafe native library filename: {name!r}")
        if not isinstance(mod_id, str) or not mod_id:
            fail("native library entry has no mod id")
        if any(not isinstance(value, str) or not value for value in held_mods):
            fail(f"{mod_id}: invalid mod list in native-mods.json")
        if row.get("abi") not in (None, ABI):
            fail(f"{mod_id}: manifest ABI is {row.get('abi')}, expected {ABI}")
        library = bundle / name
        if not library.is_file():
            fail(f"{mod_id}: missing {name}")
        digest = sha256(library)
        if row.get("sha256") and row["sha256"] != digest:
            fail(f"{mod_id}: SHA-256 mismatch")
        cmd = [sys.executable, str(abi_tool), "elf", str(library), "--abi", ABI]
        result = subprocess.run(cmd, text=True, capture_output=True)
        if result.returncode:
            fail(f"{mod_id}: ELF ABI check failed: {result.stderr.strip() or result.stdout.strip()}")
        info = json.loads(result.stdout)
        checked.append({"id": mod_id, "mods": held_mods, "file": name, "abi": ABI,
                        "sha256": digest, "architecture": info.get("machine")})
    packages = bundle / "sunrise-native-mods"
    for row in checked:
        for package_id in row["mods"]:
            package_dir = packages / package_id
            if not package_dir.is_dir() or package_dir.is_symlink():
                fail(f"{package_id}: missing or unsafe package directory under sunrise-native-mods/")
    for item in bundle.rglob("*"):
        if item.is_symlink():
            fail(f"refusing symlink in native mod bundle: {item.relative_to(bundle)}")
    return {"valid": True, "abi": ABI, "library_count": len(checked), "libraries": checked}

def stage(bundle: Path, private_dir: Path, replace_existing: bool = False) -> Path:
    private_dir.mkdir(parents=True, exist_ok=True)
    dest = private_dir / "native-libs"
    if dest.is_symlink():
        fail(f"refusing symlink destination: {dest}")
    if dest.exists() and not dest.is_dir():
        fail(f"destination exists and is not a directory: {dest}")
    if dest.exists() and not replace_existing:
        fail(f"{dest} already exists; refusing to replace existing mods. Pass --replace only after making a backup.")
    report = verify(bundle)
    tmp = Path(tempfile.mkdtemp(prefix=".native-libs-stage-", dir=private_dir))
    try:
        for item in bundle.iterdir():
            target = tmp / item.name
            if item.is_symlink():
                fail(f"refusing symlink in bundle: {item.name}")
            if item.is_dir():
                shutil.copytree(item, target, symlinks=False)
            elif item.is_file():
                shutil.copy2(item, target)
        marker = {"format": 1, "abi": ABI, "verified": True,
                  "library_count": report["library_count"]}
        (tmp / "starling-enhanced-stage31.json").write_text(json.dumps(marker, indent=2) + "\n")
        old = private_dir / ".native-libs-old"
        if old.exists():
            shutil.rmtree(old)
        moved_old = False
        if dest.exists():
            os.replace(dest, old)
            moved_old = True
        try:
            os.replace(tmp, dest)
        except Exception:
            if moved_old and old.exists() and not dest.exists():
                os.replace(old, dest)
            raise
        if old.exists():
            shutil.rmtree(old)
    except Exception:
        if tmp.exists():
            shutil.rmtree(tmp, ignore_errors=True)
        raise
    return dest

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("audit", help="audit source-level Android/ARM32 integration")
    v = sub.add_parser("verify", help="verify SDK output, hashes and ELF ABI")
    v.add_argument("bundle", type=Path)
    s = sub.add_parser("stage", help="stage verified output under app-private/native-libs")
    s.add_argument("bundle", type=Path); s.add_argument("private_dir", type=Path)
    s.add_argument("--replace", action="store_true", help="replace existing native-libs after explicit approval")
    args = parser.parse_args()
    if args.command == "audit":
        result = audit()
        print(json.dumps(result, indent=2))
        return 0 if result["all_checks_pass"] else 1
    if args.command == "verify":
        print(json.dumps(verify(args.bundle), indent=2)); return 0
    print(json.dumps({"staged_to": str(stage(args.bundle, args.private_dir, args.replace))}, indent=2))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
