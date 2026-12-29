"""Offline Flash support. Only use trusted SWF exports and the pinned Ruffle release."""
from html import escape
import json
from pathlib import Path
import shutil
from string import Template
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent
RUFFLE = ROOT / "node_modules/@ruffle-rs/ruffle"
VERSION = "0.8.0"
MAX_MOVIE = 256 * 1024 * 1024


def validate(movie):
    with movie.open("rb") as stream:
        head = stream.read(12)
    size = movie.stat().st_size
    length = int.from_bytes(head[4:8], "little")
    if (head[:3] not in (b"FWS", b"CWS", b"ZWS") or size < 16 or head[3] == 0
            or not 16 <= length <= MAX_MOVIE or size > MAX_MOVIE
            or (head[:3] == b"FWS" and length != size)):
        raise ValueError(f"Invalid or oversized SWF header: {movie.name}")


def install(web):
    meta = RUFFLE / "package.json"
    if not meta.is_file() or json.loads(meta.read_text("utf8")).get("version") != VERSION:
        raise ValueError(f"Ruffle {VERSION} is required. Run npm ci --ignore-scripts in SolZ.")
    out = web / "ruffle"
    out.mkdir()
    modules = list(RUFFLE.glob("*.wasm"))
    if len(modules) != 2:
        raise ValueError("Incomplete Ruffle runtime. Reinstall with npm ci --ignore-scripts")
    for path in [RUFFLE / "ruffle.js", *modules]:
        shutil.copyfile(path, out / path.name)
    for license_name in ("LICENSE_MIT", "LICENSE_APACHE"):
        shutil.copyfile(RUFFLE / license_name, out / (license_name + ".txt"))
    shutil.copyfile(ROOT / "flash/player.js", out / "player.js")


def wrapper(root, entry, title):
    player = root / "solz-player.html"
    if player.exists():
        raise ValueError("Flash export already contains solz-player.html")
    template = Template((ROOT / "flash/player.html").read_text("utf8"))
    with player.open("x", encoding="utf8") as stream:
        stream.write(template.substitute(title=escape(title), movie=quote(entry)))
    return player.name
