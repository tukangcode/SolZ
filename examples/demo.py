"""Build a collection of original HTML5 and optional console, Flash and DOS games."""
import argparse
import json
from pathlib import Path
from shutil import copyfile
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from build import FLIP, ASSETS


def demo(zims, flash=False, dos=False, retro=False):
    with TemporaryDirectory() as temp:
        sun = Path(temp) / "Sun Circuit"
        sun.mkdir()
        for name in ASSETS:
            if name != "flip.wasm":
                copyfile(ROOT / "web" / name, sun / name)
        (sun / "flip.wasm").write_bytes(FLIP)
        copyfile(ROOT / "examples/sun.svg", sun / "cover.svg")
        (sun / "solz.json").write_text(json.dumps({
            "title": "Sun Circuit", "description": "Nyalakan sembilan matahari dalam tiga orbit.",
            "cover": "cover.svg",
        }), encoding="utf8")
        tide = Path(temp) / "Pasang Surut.zip"
        with ZipFile(tide, "w", compression=ZIP_DEFLATED) as archive:
            for file in sorted((ROOT / "examples/tide").rglob("*")):
                if file.is_file():
                    archive.write(file, file.relative_to(ROOT / "examples"))
        games = [sun, tide]
        output = "solz-phase1.zim"
        if flash:
            from orbit import export
            orbit = Path(temp) / "Orbit Kembar"
            export(orbit)
            games.insert(0, orbit)
            output = "solz-phase2.zim"
        if dos:
            kargo = Path(temp) / "Kargo Bulan"
            kargo.mkdir()
            obj = Path(temp) / "kargo.o"
            copyfile(ROOT / "examples/kargo.s", kargo / "KARGO.S")
            subprocess.run(["as", "--32", "-o", obj, kargo / "KARGO.S"], check=True)
            subprocess.run(["ld", "-m", "elf_i386", "--oformat", "binary", "-Ttext", "0x100",
                            "-o", kargo / "KARGO.COM", obj], check=True)
            copyfile(ROOT / "examples/kargo.svg", kargo / "cover.svg")
            (kargo / "solz.json").write_text(json.dumps({
                "title": "Kargo Bulan", "entry": "KARGO.COM", "cover": "cover.svg",
                "description": "Dorong peti ke berlian hijau dengan panah atau ketuk petak di sebelah rover. Esc membatalkan satu langkah. Spasi mengulang misi.",
            }), encoding="utf8")
            games.insert(0, kargo)
            output = "solz-mixed.zim" if flash else "solz-phase3-input.zim"
        if retro:
            from cartridges import export
            games[:0] = export(Path(temp))
            output = "solz-all.zim" if flash or dos else "solz-phase4-1.zim"
        subprocess.run([sys.executable, ROOT / "solz.py", "pack", *games,
                        "--zims", zims, "--title", "Orbit Arcade 4.1" if retro else "Orbit Arcade", "--strict", "--force",
                        "-o", ROOT / "dist" / output], check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zims", type=Path, default=ROOT.parent / "ZIMS")
    parser.add_argument("--flash", action="store_true")
    parser.add_argument("--dos", action="store_true")
    parser.add_argument("--retro", action="store_true")
    args = parser.parse_args()
    demo(args.zims, args.flash, args.dos, args.retro)
