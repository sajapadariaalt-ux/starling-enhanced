#!/usr/bin/env python3
"""Starling Enhanced ARM32 mod toolchain front-end."""
from __future__ import annotations
import argparse, hashlib, json, os, re, subprocess, sys, tomllib, zipfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
ABI = "armeabi-v7a"
RUST_TARGET = "armv7-linux-androideabi"
ID_RE = re.compile(r"^[a-z][a-z0-9_]{0,47}$")

def fail(message):
    print(f"starling-modc: error: {message}", file=sys.stderr)
    raise SystemExit(2)

def read_package(path):
    try:
        with zipfile.ZipFile(path) as archive:
            bad = archive.testzip()
            if bad: fail(f"corrupt package member: {bad}")
            names = archive.namelist()
            if len(names) != len(set(names)):
                fail("package contains duplicate paths")
            total_uncompressed = 0
            for member in archive.infolist():
                name = member.filename
                normalized = name.replace(chr(92), "/")
                # ZIP directory entries conventionally end in one slash; every other
                # empty component is rejected so aliases such as a//b cannot bypass checks.
                checked_name = normalized[:-1] if member.is_dir() and normalized.endswith("/") else normalized
                parts = checked_name.split("/")
                mode = (member.external_attr >> 16) & 0o170000
                if (not checked_name or name.startswith(("/", chr(92))) or
                    any(part in ("", ".", "..") for part in parts) or
                    ":" in name or mode == 0o120000):
                    fail(f"package contains an unsafe path: {name}")
                total_uncompressed += member.file_size
                if member.file_size > 256 * 1024 * 1024 or total_uncompressed > 512 * 1024 * 1024:
                    fail("package exceeds the safe uncompressed size limit")
            for required in ("sunrise-mod.toml", "Cargo.toml", "src/lib.rs"):
                if required not in names: fail(f"package is missing {required}")
            manifest = tomllib.loads(archive.read("sunrise-mod.toml").decode("utf-8"))
            cargo = tomllib.loads(archive.read("Cargo.toml").decode("utf-8"))
    except (OSError, zipfile.BadZipFile, UnicodeDecodeError, tomllib.TOMLDecodeError) as exc:
        fail(f"cannot read native package: {exc}")
    mod_id = manifest.get("id", "")
    if not isinstance(mod_id, str) or not ID_RE.fullmatch(mod_id): fail("invalid mod id")
    native = manifest.get("native")
    if not isinstance(native, dict) or not native.get("game") or not native.get("sunrise"):
        fail("sunrise-mod.toml needs [native] with game and sunrise build pins")
    if not re.fullmatch(r"[0-9a-fA-F]{40}", str(native.get("sunrise", ""))):
        fail("native.sunrise must be the exact 40-character game build commit")
    if cargo.get("package", {}).get("name") != mod_id: fail("Cargo package name must match mod id")
    if "sunrise-mod-api" not in cargo.get("dependencies", {}): fail("missing sunrise-mod-api dependency")
    return manifest, cargo

def scaffold(path, mod_id, name):
    if not ID_RE.fullmatch(mod_id): fail("mod id must match [a-z][a-z0-9_]{0,47}")
    if path.exists() and any(path.iterdir()): fail(f"destination is not empty: {path}")
    path.mkdir(parents=True, exist_ok=True)
    (path/"src").mkdir(exist_ok=True)
    manifest = ('id = "'+mod_id+'"\nname = '+json.dumps(name, ensure_ascii=False)+
        '\nversion = "0.1.0"\napi = "0.2"\ndescription = "Starling Enhanced ARM32 native mod"\nside = "both"\n\n'
        '[native]\ngame = "26.3"\nsunrise = "REPLACE_WITH_EXACT_GAME_BUILD_COMMIT"\n')
    (path/"sunrise-mod.toml").write_text(manifest, encoding="utf-8")
    cargo = ('[package]\nname = "'+mod_id+'"\nversion = "0.1.0"\nedition = "2024"\n\n'
        '[lib]\ncrate-type = ["rlib"]\n\n[dependencies]\n'
        'sunrise-mod-api = { path = ".sunrise/sdk/api/crates/sunrise-mod-api" }\n')
    (path/"Cargo.toml").write_text(cargo, encoding="utf-8")
    source = "//! Starling Enhanced ARM32 native mod starter.\nuse mod_api::{self, Hooks};\n\n#[derive(Default)]\nstruct Mod;\n\n#[mod_api::sunrise_mod]\nimpl Hooks for Mod {}\n"
    (path/"src/lib.rs").write_text(source, encoding="utf-8")
    readme = ("# "+name+"\n\nStarling Enhanced native mod targeting ARM32 (`armeabi-v7a`).\n\n"
        "Replace `REPLACE_WITH_EXACT_GAME_BUILD_COMMIT` with the exact game build identity before packaging. "
        "ARM64 `.so` files are not ARM32 dependencies. Not every upstream hook is guaranteed to be supported.\n")
    (path/"README.md").write_text(readme, encoding="utf-8")
    print(f"Created {path}. Set the exact game build pin before packaging.")

def validate_dir(path):
    if not path.is_dir(): fail(f"not a mod project directory: {path}")
    for item in ("sunrise-mod.toml", "Cargo.toml", "src/lib.rs"):
        if not (path/item).is_file(): fail(f"missing {item}")
    try:
        manifest = tomllib.loads((path/"sunrise-mod.toml").read_text())
        cargo = tomllib.loads((path/"Cargo.toml").read_text())
    except (OSError, tomllib.TOMLDecodeError) as exc: fail(f"invalid project manifest: {exc}")
    mod_id = manifest.get("id", "")
    if not isinstance(mod_id, str) or not ID_RE.fullmatch(mod_id): fail("invalid mod id")
    if cargo.get("package", {}).get("name") != mod_id: fail("Cargo package name must match mod id")
    native = manifest.get("native")
    if not isinstance(native, dict) or not native.get("game") or not native.get("sunrise"): fail("missing [native] game/sunrise build pins")
    if not re.fullmatch(r"[0-9a-fA-F]{40}", str(native.get("sunrise", ""))):
        fail("native.sunrise must be the exact 40-character game build commit")
    if "sunrise-mod-api" not in cargo.get("dependencies", {}): fail("missing sunrise-mod-api dependency")
    result = {"valid": True, "id": mod_id, "target": ABI, "rust_target": RUST_TARGET,
              "game_pin": native["game"], "build_pin_set": native["sunrise"] != "REPLACE_WITH_EXACT_GAME_BUILD_COMMIT"}
    print(json.dumps(result, indent=2))
    return manifest

def pack(path, out):
    validate_dir(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists(): fail(f"output already exists: {out}")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for file in sorted(path.rglob("*")):
            if file.is_symlink():
                fail(f"project contains a symbolic link: {file}")
            if file.is_file() and not any(x in (".git", "target", ".sunrise") for x in file.relative_to(path).parts):
                archive.write(file, file.relative_to(path).as_posix())
    manifest, _ = read_package(out)
    print(json.dumps({"package": str(out), "id": manifest["id"], "abi_target": ABI,
        "sha256": hashlib.sha256(out.read_bytes()).hexdigest()}, indent=2))

def backend(command, out, packages, profile):
    for package in packages:
        manifest, _ = read_package(package)
        print(f"Validated {manifest['id']} for {ABI}")
    args = [sys.executable, str(ROOT/"tools/android_native_sdk.py"), "mods", str(out),
        *map(str, packages), "--profile", profile, "--abi", ABI]
    if command == "check": args.append("--check")
    env = dict(os.environ)
    env["RUSTFLAGS"] = (env.get("RUSTFLAGS", "") + " -C prefer-dynamic").strip()
    print("Running ARM32 backend:", " ".join(args), flush=True)
    subprocess.run(args, cwd=ROOT, env=env, check=True)
    if command == "build":
        index = out/"native-mods.json"
        if not index.is_file(): fail("backend finished without native-mods.json")
        data = json.loads(index.read_text())
        for row in data.get("libraries", []):
            lib = out/row["file"]
            if not lib.is_file(): fail(f"backend omitted {row['file']}")
            row["abi"] = ABI
            row["rust_target"] = RUST_TARGET
            row["sha256"] = hashlib.sha256(lib.read_bytes()).hexdigest()
        index.write_text(json.dumps(data, indent=2)+"\n")
        verify = [sys.executable, str(ROOT/"tools/starling_stage31.py"), "verify", str(out)]
        subprocess.run(verify, cwd=ROOT, check=True)
        (out/"starling-enhanced-build.json").write_text(json.dumps({
            "format": 1, "target_abi": ABI, "rust_target": RUST_TARGET,
            "mods": [read_package(p)[0]["id"] for p in packages],
            "note": "Runtime compatibility still requires device testing."
        }, indent=2)+"\n")

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="cmd", required=True)
    n=sub.add_parser("new"); n.add_argument("id"); n.add_argument("--name", required=True); n.add_argument("--out", type=Path, required=True)
    v=sub.add_parser("validate"); v.add_argument("project", type=Path)
    pk=sub.add_parser("pack"); pk.add_argument("project", type=Path); pk.add_argument("--out", type=Path, required=True)
    sub.add_parser("prepare", help="prepare the game's native mod workspace")
    for name in ("check","build"):
        b=sub.add_parser(name); b.add_argument("--out", type=Path, required=True)
        b.add_argument("--profile", default="quick", choices=("quick","dev","fast","release"))
        b.add_argument("packages", nargs="+", type=Path)
    args=parser.parse_args()
    if args.cmd=="new": scaffold(args.out,args.id,args.name)
    elif args.cmd=="validate": validate_dir(args.project)
    elif args.cmd=="pack": pack(args.project,args.out)
    elif args.cmd=="prepare":
        subprocess.run([sys.executable,str(ROOT/"tools/android_native_sdk.py"),"prepare"],cwd=ROOT,check=True)
    else: backend(args.cmd,args.out.resolve(),[x.resolve() for x in args.packages],args.profile)

if __name__=="__main__": main()
