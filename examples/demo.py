"""Build a real two-game collection, using a folder and a wrapped ZIP."""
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


def demo(zims, flash=False):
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
        subprocess.run([sys.executable, ROOT / "solz.py", "pack", *games,
                        "--zims", zims, "--title", "Orbit Arcade", "--strict", "--force",
                        "-o", ROOT / "dist" / output], check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zims", type=Path, default=ROOT.parent / "ZIMS")
    parser.add_argument("--flash", action="store_true")
    args = parser.parse_args()
    demo(args.zims, args.flash)
