#!/usr/bin/env python3
"""Stage 2 diagnostic: identify ELF ABI and reject cross-architecture native libraries.

This tool does not compile, load, convert, or claim compatibility for native mods.
"""
from __future__ import annotations
import argparse, json, struct, sys, zipfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "packaging/android/starling-enhanced-mod-abis.json"
MACHINES = {3: "x86", 40: "armeabi-v7a", 62: "x86_64", 183: "arm64-v8a"}
CLASS_NAMES = {1: 32, 2: 64}

def load_config():
    data = json.loads(CONFIG.read_text(encoding="utf-8"))
    if data.get("schema_version") != 1 or not isinstance(data.get("targets"), dict):
        raise ValueError("invalid Starling Enhanced ABI configuration")
    return data

def inspect_elf(data: bytes, label="<memory>"):
    if len(data) < 20 or data[:4] != b"\x7fELF":
        raise ValueError(f"{label}: not a valid ELF file")
    elf_class, endian = data[4], data[5]
    if elf_class not in (1, 2) or endian not in (1, 2):
        raise ValueError(f"{label}: unsupported ELF class or byte order")
    machine = struct.unpack(("<" if endian == 1 else ">") + "H", data[18:20])[0]
    return {"file": str(label), "elf_class": CLASS_NAMES[elf_class], "machine_id": machine,
            "machine": MACHINES.get(machine, "unknown"), "abi": MACHINES.get(machine)}

def check_target(info, abi, config):
    if abi not in config["targets"]:
        raise ValueError(f"unsupported Android ABI: {abi}")
    expected = config["targets"][abi]
    problems = []
    if info["elf_class"] != expected["elf_class"]:
        problems.append(f"ELF class {info['elf_class']} bits; expected {expected['elf_class']}")
    if info["machine_id"] != expected["elf_machine"]:
        problems.append(f"ELF machine {info['machine_id']}; expected {expected['elf_machine']}")
    if info.get("abi") != abi:
        problems.append(f"binary ABI {info.get('abi') or 'unknown'}; expected {abi}")
    return {"compatible_architecture": not problems, "requested_abi": abi, "problems": problems}

def inspect_apk(path: Path):
    config = load_config(); rows = []
    with zipfile.ZipFile(path) as apk:
        for name in sorted(apk.namelist()):
            if not name.startswith("lib/") or not name.endswith(".so"):
                continue
            parts = name.split("/")
            if len(parts) != 3 or parts[1] not in config["targets"]:
                rows.append({"file": name, "error": "library stored under an unsupported ABI directory"}); continue
            try:
                info = inspect_elf(apk.read(name), name); info["directory_abi"] = parts[1]
                info["check"] = check_target(info, parts[1], config); rows.append(info)
            except ValueError as exc:
                rows.append({"file": name, "error": str(exc)})
    return {"apk": str(path), "native_libraries": rows,
            "all_architectures_match": all(r.get("check", {}).get("compatible_architecture", False) for r in rows) if rows else True}

def main():
    parser = argparse.ArgumentParser(description=__doc__); sub = parser.add_subparsers(dest="command", required=True)
    elf = sub.add_parser("elf", help="inspect one native ELF library"); elf.add_argument("file", type=Path)
    elf.add_argument("--abi", choices=("armeabi-v7a", "arm64-v8a"))
    apk = sub.add_parser("apk", help="inspect every packaged .so and its ABI directory"); apk.add_argument("file", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "elf":
            info = inspect_elf(args.file.read_bytes(), args.file)
            if args.abi: info["check"] = check_target(info, args.abi, load_config())
            result = info
        else: result = inspect_apk(args.file)
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        print(f"starling-mod-abi: {exc}", file=sys.stderr); return 2
    print(json.dumps(result, indent=2))
    if args.command == "elf" and args.abi and not result["check"]["compatible_architecture"]: return 1
    if args.command == "apk" and not result["all_architectures_match"]: return 1
    return 0
if __name__ == "__main__": raise SystemExit(main())
