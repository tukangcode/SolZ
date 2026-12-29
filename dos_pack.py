"""Convert trusted DOS exports into offline js-dos bundles."""
from html import escape
import json
from pathlib import Path
import re
import shutil
import stat
from string import Template
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED

ROOT = Path(__file__).resolve().parent
PACKAGE = ROOT / "node_modules/emulators"
VERSION = "8.5.3"
LIMIT = 128 * 1024**2
PROGRAMS = (".com", ".exe", ".bat")
EXTENSIONS = PROGRAMS + (".jsdos",)


def validate_bundle(path):
    if path.stat().st_size > LIMIT:
        raise ValueError("DOS bundle exceeds 128 MiB")
    with ZipFile(path) as archive:
        names = set()
        total = 0
        for info in archive.infolist():
            name = info.orig_filename.removesuffix("/")
            kind = stat.S_IFMT(info.external_attr >> 16)
            if (any(part in ("", ".", "..") for part in name.split("/"))
                    or any(c in name for c in ("\\", ":", "\0"))
                    or name.casefold() in names or info.flag_bits & 1
                    or kind not in (0, stat.S_IFDIR if info.is_dir() else stat.S_IFREG)
                    or info.compress_type not in (ZIP_STORED, ZIP_DEFLATED)):
                raise ValueError(f"Unsupported DOS bundle path or type: {name!r}")
            names.add(name.casefold())
            total += info.file_size
            if total > LIMIT or len(names) > 20000:
                raise ValueError("DOS contents exceed 128 MiB or 20,000 entries")
        config = ".jsdos/dosbox.conf"
        if config not in archive.namelist() or archive.getinfo(config).file_size > 65536:
            raise ValueError("Missing or oversized .jsdos/dosbox.conf")
        if b"[autoexec]" not in archive.read(config).lower():
            raise ValueError("Missing [autoexec] section in DOS configuration")
        if archive.testzip() is not None:
            raise ValueError("Corrupt DOS bundle")


def make_bundle(src, paths, entry, dest):
    if entry.lower().endswith(".jsdos"):
        validate_bundle(src / entry)
        shutil.copyfile(src / entry, dest)
        return
    # Only insert simple DOS 8.3 names in generated commands.
    parts = entry.split("/")
    if not all(re.fullmatch(r"[a-zA-Z0-9_-]{1,8}(\.[a-zA-Z0-9_-]{1,3})?", p) for p in parts):
        raise ValueError("Use DOS 8.3 names for the launch path")
    if sum((src / p).stat().st_size for p in paths) > LIMIT:
        raise ValueError("DOS export exceeds 128 MiB")
    program = src / entry
    if not program.stat().st_size:
        raise ValueError("DOS program is empty")
    if program.suffix.lower() == ".com" and program.stat().st_size > 65280:
        raise ValueError("Oversized DOS COM")
    if program.suffix.lower() == ".exe":
        with program.open("rb") as f:
            header = f.read(64)
            if len(header) < 28 or header[:2] != b"MZ":
                raise ValueError("Expected a DOS MZ executable")
            if len(header) == 64:
                f.seek(int.from_bytes(header[60:], "little"))
                if f.read(2) in (b"PE", b"NE", b"LE", b"LX"):
                    raise ValueError("Use a real-mode DOS executable or a configured .jsdos bundle")
    commands = ["@echo off", "mount c .", "c:"] + ["cd " + p for p in parts[:-1]] + [parts[-1], "exit"]
    config = "[dosbox]\nmemsize=16\n[cpu]\ncycles=auto\n[autoexec]\n" + "\n".join(commands) + "\n"
    with ZipFile(dest, "w", compression=ZIP_DEFLATED) as z:
        z.writestr(".jsdos/dosbox.conf", config)
        z.writestr(".jsdos/jsdos.json", '{"version":"8"}')
        for name in sorted(paths):
            z.write(src / name, name)
    validate_bundle(dest)


def prepare(root, paths, entry, title, description, cover, target):
    target.mkdir()
    bundle = target / "game.jsdos"
    make_bundle(root, paths - {cover}, entry, bundle)
    if cover:
        name = "cover" + Path(cover).suffix.lower()
        shutil.copyfile(root / cover, target / name)
        cover = name
    template = Template((ROOT / "dos/player.html").read_text("utf8"))
    page = template.substitute(title=escape(title), description=escape(description))
    (target / "index.html").write_text(page, encoding="utf8")
    return cover


def install(web):
    meta = PACKAGE / "package.json"
    if not meta.is_file() or json.loads(meta.read_text("utf8")).get("version") != VERSION:
        raise ValueError(f"js-dos emulators {VERSION} required. Run npm ci --ignore-scripts.")
    dest = web / "dos"
    dest.mkdir()
    for name in ("emulators.js", "wdosbox.js", "wdosbox.wasm"):
        shutil.copyfile(PACKAGE / "dist" / name, dest / name)
    shutil.copyfile(PACKAGE / "LICENSE", dest / "LICENSE.txt")
    for name in ("player.js", "SOURCES.txt"):
        shutil.copyfile(ROOT / "dos" / name, dest / name)
