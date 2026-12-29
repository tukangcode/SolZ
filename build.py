"""Build the SolZ Phase 0 probe with the original Luna writer, offline."""
import argparse
import os
from pathlib import Path
import shutil
import sys
import tempfile

from libzim.reader import Archive

ROOT = Path(__file__).resolve().parent
# (module (func (export "flip") (param i32 i32) (result i32)
#   local.get 0 local.get 1 i32.xor))
# Tiny fixed module avoids an additional compiler dependency.
FLIP = bytes.fromhex(
    "0061736d01000000 01070160027f7f017f 03020100 "
    "07080104666c69700000 0a0901070020002001730b"
)
ASSETS = {
    "index.html": "text/html", "style.css": "text/css", "app.js": "application/javascript",
    "hints.js": "application/javascript", "flip.wasm": "application/wasm",
}


def build(zims):
    if not (zims / "luna/core/zim_builder.py").is_file():
        raise SystemExit("Luna was not found. Pass --zims /path/to/ZIMS (see README).")
    sys.path.insert(0, str(zims))
    from luna.core import zim_builder as luna

    output = ROOT / "dist" / "solz-phase0.zim"
    output.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        web = Path(tmp) / "web"
        web.mkdir()
        for name in ASSETS:
            if name != "flip.wasm":
                shutil.copyfile(ROOT / "web" / name, web / name)
        (web / "flip.wasm").write_bytes(FLIP)
        archive_path = Path(tmp) / output.name
        # Extend the MIME map only for this invocation. Never edit ZIMS.
        original = luna.MIMES
        try:
            luna.MIMES = {**original, ".wasm": "application/wasm"}
            luna.package_workspace_to_zim(
                str(web), str(archive_path), "SolZ · Sun Circuit", "solz-phase0",
                language="ind", publisher="SolZ", creator_name="SolZ",
                description="Puzzle offline dan uji kompatibilitas browser SolZ.",
                enable_ftindex=False,
            )
        finally:
            luna.MIMES = original
        verify(archive_path, web)
        os.replace(archive_path, output)
    print(f"Verified {output} ({output.stat().st_size} bytes)")


def verify(path, web):
    archive = Archive(str(path))
    if not archive.check() or archive.main_entry.get_item().path != "index.html":
        raise ValueError("Invalid ZIM checksum or landing page")
    for name, mime in ASSETS.items():
        item = archive.get_entry_by_path(name).get_item()
        if item.mimetype.split(";")[0] != mime or bytes(item.content) != (web / name).read_bytes():
            raise ValueError(f"Unexpected MIME or content for {name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zims", type=Path, default=ROOT.parent / "ZIMS")
    build(parser.parse_args().zims.resolve())
