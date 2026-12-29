"""Package trusted HTML5, DOS, console and Flash games into a single offline Luna ZIM."""
import argparse
import base64
from dataclasses import asdict
from html import escape
import json
import os
from pathlib import Path
import shutil
from string import Template
import sys
from tempfile import TemporaryDirectory
from urllib.parse import quote
from zipfile import BadZipFile

import flash_pack
import dos_pack
import retro_pack
from game_input import CHUNK, prepare

ROOT = Path(__file__).resolve().parent
VERSION = "1.0.0"
FROZEN = getattr(sys, "frozen", False)
EXTRA = {
    **{ext: "application/octet-stream" for ext in retro_pack.CARTRIDGES |
       {".chd", ".iso", ".cue", ".bin", ".exe", ".part"}},
    ".data": "application/octet-stream",
    ".jsdos": "application/zip",
    ".swf": "application/x-shockwave-flash",
    ".wasm": "application/wasm", ".mjs": "application/javascript",
    ".webmanifest": "application/manifest+json", ".ogg": "audio/ogg",
    ".oga": "audio/ogg", ".opus": "audio/ogg", ".wav": "audio/wav",
    ".aac": "audio/aac", ".flac": "audio/flac", ".avif": "image/avif",
    ".otf": "font/otf", ".map": "application/json", ".glb": "model/gltf-binary",
    ".gltf": "model/gltf+json", ".csv": "text/csv",
}


def catalog(web, title, games):
    cards = []
    cover_types = {".jpg": "jpeg", ".jpeg": "jpeg", ".svg": "svg+xml"}
    remaining = 1024 * 1024
    for i, game in enumerate(games, 1):
        image = f'<span class="placeholder">{i:02}</span>'
        if game.cover:
            path = web / game.cover
            url = quote(game.cover)
            size = path.stat().st_size
            # Avoid extra requests on first paint in offline WebViews.
            if size <= min(96 * 1024, remaining):
                ext = path.suffix.lower()
                mime = cover_types.get(ext, ext[1:])
                url = f"data:image/{mime};base64," + base64.b64encode(path.read_bytes()).decode("ascii")
                remaining -= size
            image = f'<img src="{url}" data-file="{quote(game.cover)}" alt="">'+image
        badge = '<b class="flash">FLASH</b>' if game.kind == "flash" else ""
        if game.kind == "dos":
            badge = '<b class="flash dos">DOS</b>'
        if game.kind in retro_pack.CORES:
            label = retro_pack.LABELS[game.kind]
            badge = f'<b class="flash dos">{label}</b>'
        cards.append(f'''<li><a class="card" href="{quote(game.entry)}">
          <div class="art">{image}{badge}</div>
          <div class="caption"><div class="info"><h2>{escape(game.title)}</h2>
          <p>{escape(game.description)}</p></div><span class="play" aria-hidden="true"></span></div>
        </a></li>''')
    template = Template((ROOT / "catalog/index.html").read_text(encoding="utf8"))
    page = template.substitute(title=escape(title), count=len(games), cards="\n".join(cards))
    (web / "index.html").write_text(page, encoding="utf8")
    for name in ("shelf.css", "shelf.js"):
        shutil.copyfile(ROOT / "catalog" / name, web / name)
    versions = {"html5": 1, "flash": 2, "dos": 3, **dict.fromkeys(retro_pack.CORES, 4), "ps1": 5}
    version = max(versions[game.kind] for game in games)
    data = {"format": f"solz-{version}", "title": title, "games": [asdict(g) for g in games]}
    (web / "manifest.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf8")


def verify(archive_path, web, mimes):
    from libzim.reader import Archive
    archive = Archive(str(archive_path))
    if not archive.check() or archive.main_entry.get_item().path != "index.html":
        raise ValueError("Invalid ZIM checksum or main page")
    for path in web.rglob("*"):
        if not path.is_file():
            continue
        name = path.relative_to(web).as_posix()
        item = archive.get_entry_by_path(name).get_item()
        expected = mimes.get(path.suffix.lower(), "application/octet-stream").split(";")[0]
        if item.mimetype.split(";")[0] != expected or item.size != path.stat().st_size:
            raise ValueError(f"Wrong MIME or size: {name}")
        if item.size:
            with path.open("rb") as src, item.content as data:
                for offset in range(0, item.size, CHUNK):
                    if bytes(data[offset:offset+CHUNK]) != src.read(CHUNK):
                        raise ValueError(f"Content mismatch: {name}")


def write_zim(zims, web, pending, title):
    if FROZEN:
        from luna.core import zim_builder as luna
    else:
        if not (zims / "luna/core/zim_builder.py").is_file():
            raise ValueError("Pass --zims /path/to/ZIMS (see README)")
        sys.path.insert(0, str(zims))
        try:
            from luna.core import zim_builder as luna
        finally:
            sys.path.pop(0)
    old = luna.MIMES
    try:
        luna.MIMES = {**old, **EXTRA}
        luna.package_workspace_to_zim(
            str(web), str(pending), title, pending.stem, language="ind", publisher="SolZ",
            creator_name="SolZ", description="Koleksi game offline.", enable_ftindex=False)
        verify(pending, web, luna.MIMES)
    finally:
        luna.MIMES = old


def run(args):
    sources = []
    for p in args.games:
        if p.is_symlink() or getattr(p, "is_junction", lambda: False)():
            raise ValueError(f"Links are unsupported: {p}")
        sources.append(p.resolve(strict=True))
    output = None
    if args.command == "pack":
        if args.output.suffix.lower() != ".zim" or args.output.is_symlink():
            raise ValueError("Output must be a regular .zim path")
        output = args.output.resolve()
        if any(p == output or p in output.parents for p in sources):
            raise ValueError("Write output outside game folders")
        if output.exists() and (not args.force or not output.is_file()):
            raise ValueError("Output exists. Use --force to replace a previous ZIM after verification.")
        output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent if output else None, prefix="solz-") as tmp:
        root = Path(tmp).resolve()
        if any(p in root.parents for p in sources):
            raise ValueError("Choose a temporary directory outside the inputs using TMPDIR")
        web = root / "web"
        web.mkdir()
        games = []
        for i, source in enumerate(sources, 1):
            game = prepare(source, root / str(i), web, i, args.strict)
            games.append(game)
            print(f"{i}. {game.title} | {game.files} files | {game.size:,} bytes | {game.entry}")
        if output:
            title = args.title.strip() or "Koleksi game"
            if any(game.kind == "flash" for game in games):
                flash_pack.install(web)
            if any(game.kind == "dos" for game in games):
                dos_pack.install(web)
            consoles = {game.kind for game in games} & retro_pack.CORES.keys()
            if consoles:
                retro_pack.install(web, consoles)
            catalog(web, title, games)
            pending = root / output.name
            write_zim(None if FROZEN else args.zims.resolve(), web, pending, title)
            if output.exists() and not args.force:
                raise FileExistsError(output)
            os.replace(pending, output)
            print(f"Verified {output} ({output.stat().st_size:,} bytes)")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=f"SolZ {VERSION}")
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("check", "pack"):
        sub = commands.add_parser(command)
        sub.add_argument("games", type=Path, nargs="+", help="One folder, ZIP, SWF, COM, EXE, .jsdos, NES, GB, GBC, GBA, PS1 CHD, ISO or CUE per game")
        sub.add_argument("--strict", action="store_true", help="Treat offline warnings as errors")
        if command == "pack":
            sub.add_argument("-o", "--output", type=Path, required=True)
            sub.add_argument("--title", default="Koleksi game")
            if not FROZEN:
                sub.add_argument("--zims", type=Path, default=ROOT.parent / "ZIMS")
            sub.add_argument("--force", action="store_true")
    try:
        run(parser.parse_args())
    except (ValueError, OSError, BadZipFile, RuntimeError, ImportError, KeyError) as exc:
        parser.exit(1, f"SolZ: {exc}\n")


if __name__ == "__main__":
    main()
