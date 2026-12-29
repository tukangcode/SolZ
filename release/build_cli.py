"""Freeze the command-line packager, then test an extracted copy outside the repo."""
import argparse
import importlib.metadata as metadata
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from libzim.reader import Archive
import retro_pack
from solz import VERSION

ZIMS_REV = "7b79f393cd9835fae56d73765b0b0ea5fd6b6c55"
WINDOWS = sys.platform == "win32"


def copy(source, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)


def include_assets(dest, zims):
    runtime = dest / "_internal"
    for name in ("catalog", "dos", "flash", "retro"):
        shutil.copytree(ROOT / name, runtime / name)
    modules = ROOT / "node_modules"
    for pattern in (
        "@ruffle-rs/ruffle/package.json", "@ruffle-rs/ruffle/ruffle.js",
        "@ruffle-rs/ruffle/*.wasm", "@ruffle-rs/ruffle/LICENSE_*",
        "fflate/umd/index.js", "fflate/LICENSE", "emulators/LICENSE",
        "emulators/package.json", "emulators/dist/emulators.js",
        "emulators/dist/wdosbox.js", "emulators/dist/wdosbox.wasm",
    ):
        for path in modules.glob(pattern):
            copy(path, runtime / path.relative_to(ROOT))
    for name in retro_pack.PACKAGES:
        path = retro_pack.package(name)
        copy(path, runtime / path.relative_to(ROOT))
    shutil.copytree(ROOT / "examples/tide", dest / "example")
    copy(ROOT / "README.md", dest / "README.md")
    copy(ROOT / "release/QUICKSTART.txt", dest / "QUICKSTART.txt")
    for name in ("luna/__init__.py", "luna/core/__init__.py", "luna/core/zim_builder.py",
                 "hub/__init__.py", "hub/libzim_compat.py", "LICENSES/LICENSE_GPLv3.txt"):
        copy(zims / name, dest / "source/ZIMS" / name)
    for path in ROOT.glob("*.py"):
        copy(path, dest / "source" / path.name)
    for name in ("requirements.txt", "package.json", "package-lock.json", "release/build_cli.py",
                 ".github/workflows/phase0.yml"):
        copy(ROOT / name, dest / "source" / name)
    licenses = dest / "licenses"
    for name in ("libzim", "Pillow", "PyInstaller"):
        package = metadata.distribution(name)
        for file in package.files:
            if ".dist-info/licenses/" in str(file):
                copy(package.locate_file(file), licenses / f"{name}-{package.version}" / file.name)
    for folder in (Path(sys.base_prefix), Path(os.__file__).parent):
        if (folder / "LICENSE.txt").is_file():
            copy(folder / "LICENSE.txt", licenses / "Python.txt")
            break
    for name in retro_pack.PACKAGES:
        with tarfile.open(retro_pack.package(name)) as tgz:
            if "package/LICENSE" in tgz.getnames():
                (licenses / (name + ".txt")).write_bytes(tgz.extractfile("package/LICENSE").read())


def test_archive(archive, temp):
    from examples.cartridges import nes, gb
    from examples.lagoon import gbc
    from examples.orbit import game
    from examples.ps1 import disc
    from struct import pack_into

    work = temp / "clean test"
    shutil.unpack_archive(archive, work)
    exe = work / "SolZ" / ("solz.exe" if WINDOWS else "solz")
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV")}
    env["PATH"] = str(Path(os.environ["SystemRoot"]) / "System32") if WINDOWS else "/usr/bin:/bin"

    def run(*args):
        return subprocess.run([exe, *args], cwd=work, env=env, check=True, text=True,
                              stdout=subprocess.PIPE, timeout=120).stdout

    if run("--version").strip() != "SolZ " + VERSION:
        raise RuntimeError("Binary version mismatch")
    run("check", "SolZ/example", "--strict")
    # Header-only packaging fixture for the PS1 path. Gameplay is tested separately.
    psx = bytearray(4096)
    psx[:8] = b"PS-X EXE"
    pack_into("<IIII", psx, 16, 0x80010000, 0, 0x80010000, 2048)
    games = {"orbit.swf": game(), "exit.com": b"\xcd\x20", "ship.nes": nes(),
             "garden.gb": gb(), "reef.gbc": gbc(), "disc.iso": disc(psx)}
    for name, data in games.items():
        (work / name).write_bytes(data)
    print(run("pack", "SolZ/example", *games, "--strict", "-o", "collection.zim"))
    zim = Archive(str(work / "collection.zim"))
    if not zim.check() or zim.main_entry.get_item().path != "index.html":
        raise RuntimeError("Broken CLI archive")
    manifest = bytes(zim.get_entry_by_path("manifest.json").get_item().content)
    kinds = [g["kind"] for g in json.loads(manifest)["games"]]
    if kinds != ["html5", "flash", "dos", "nes", "gb", "gbc", "ps1"]:
        raise RuntimeError(f"Unexpected game types: {kinds}")
    for core in set(retro_pack.CORES.values()):
        if not zim.has_entry_by_path(f"retro/cores/{core}-legacy-wasm.data"):
            raise RuntimeError(f"Missing core {core}")
    print("Extracted CLI verified offline with Luna, Ruffle, DOSBox and four EmulatorJS cores")


def build(zims):
    rev = subprocess.check_output(["git", "-C", zims, "rev-parse", "HEAD"], text=True).strip()
    if rev != ZIMS_REV:
        raise RuntimeError("Use the pinned ZIMS revision " + ZIMS_REV)
    if sys.platform not in ("linux", "win32") or platform.machine().lower() not in ("amd64", "x86_64"):
        raise RuntimeError("The release targets Linux and Windows x64")
    system = "windows" if WINDOWS else "linux"
    output = ROOT / "packages"
    output.mkdir(exist_ok=True)
    with TemporaryDirectory() as tmp:
        temp = Path(tmp)
        # libzim registers reader and writer at import time. Its native wheel
        # also ships libraries beside the extension on Windows.
        args = [sys.executable, "-m", "PyInstaller", "--onedir", "--noupx", "--name", "solz",
                "--paths", zims, "--distpath", temp / "out", "--workpath", temp / "work",
                "--specpath", temp, "--hidden-import=libzim", "--hidden-import=importlib.abc",
                "--hidden-import=uuid", "--hidden-import=typing"]
        wheel = metadata.distribution("libzim")
        for file in wheel.files:
            if file.suffix.lower() == ".dll" or file.name == "libzim.so.9":
                args.extend(["--add-binary", str(wheel.locate_file(file)) + os.pathsep + "."])
        subprocess.run([*args, ROOT / "solz.py"], cwd=ROOT, check=True)
        app = temp / "out/solz"
        include_assets(app, zims)
        # Use a consistently named top-level folder on both platforms.
        folder = temp / "bundle/SolZ"
        folder.parent.mkdir()
        app.rename(folder)
        name = f"SolZ-v{VERSION}-{system}-x64"
        archive = Path(shutil.make_archive(str(temp / name), "zip" if WINDOWS else "gztar",
                                           folder.parent, folder.name))
        test_archive(archive, temp)
        shutil.copyfile(archive, output / archive.name)
        print("Verified", archive.name, archive.stat().st_size, "bytes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zims", type=Path, required=True)
    build(parser.parse_args().zims.resolve())
