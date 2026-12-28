"""Read a static game export. Never execute its code or download dependencies."""
from dataclasses import dataclass
from html.parser import HTMLParser
import json
import os
from pathlib import Path, PureWindowsPath
import posixpath
import re
import stat
from urllib.parse import unquote, urlsplit
from zipfile import ZipFile

import flash_pack
import dos_pack
import retro_pack
import ps1_pack

MAX_FILES = 20000
MAX_BYTES = 2 * 1024**3
SCAN_LIMIT = 4 * 1024**2
CHUNK = 1024**2


def clean(path):
    parts = path.split("/")
    if ("\\" in path or any(not s or s.startswith(".") or s.endswith((" ", "."))
                            or re.search(r'[\x00-\x1f<>:"|?*]', s)
                            or PureWindowsPath(s).is_reserved() for s in parts)):
        raise ValueError(f"Unsafe or nonportable game path: {path!r}")
    return path


def write_file(src, dest, size):
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open("xb") as out:
        while size:
            block = src.read(min(CHUNK, size))
            if not block:
                raise ValueError(f"Short read: {dest.name}")
            out.write(block)
            size -= len(block)
        if src.read(1):
            raise ValueError(f"Size changed: {dest.name}")


def walk_error(exc):
    raise exc


def copy_export(source, dest):
    names, total = set(), 0

    def reserve(name, size):
        nonlocal total
        name = clean(name)
        if name.casefold() in names:
            raise ValueError(f"Duplicate filename: {name}")
        names.add(name.casefold())
        total += size
        if total > MAX_BYTES or len(names) > MAX_FILES:
            raise ValueError("Game exceeds 2 GiB or 20,000 files")
        return dest / name

    suffix = source.suffix.lower()
    if source.is_file() and (suffix in (".swf", ".jsdos", ".com", ".exe") or
                             suffix in retro_pack.CARTRIDGES or suffix in ps1_pack.DISCS):
        files = [source]
        if suffix == ".cue":
            files.extend(ps1_pack.cue(source)[0])
        for path in files:
            clean(path.name)
            if path.is_symlink() or not path.is_file():
                raise ValueError(f"Missing or unsafe game file: {path.name}")
            size = path.stat().st_size
            target = reserve(path.name, size)
            with path.open("rb") as src:
                write_file(src, target, size)
    elif source.is_dir():
        for root, dirs, files in os.walk(source, onerror=walk_error):
            for basename in dirs + files:
                p = Path(root) / basename
                if p.is_symlink() or getattr(p, "is_junction", lambda: False)():
                    raise ValueError(f"Links are unsupported: {p}")
                if p.is_dir():
                    continue
                if not p.is_file():
                    raise ValueError(f"Expected a regular file: {p}")
                name = p.relative_to(source).as_posix()
                size = p.stat().st_size
                target = reserve(name, size)
                with p.open("rb") as src:
                    write_file(src, target, size)
    elif source.is_file() and source.suffix.lower() == ".zip":
        with ZipFile(source) as archive:
            for item in archive.infolist():
                name = clean(item.orig_filename.removesuffix("/") if item.is_dir() else item.orig_filename)
                kind = stat.S_IFMT(item.external_attr >> 16)
                if kind not in (0, stat.S_IFDIR if item.is_dir() else stat.S_IFREG) or item.flag_bits & 1:
                    raise ValueError(f"Unsupported or encrypted ZIP entry: {name}")
                if item.is_dir():
                    continue
                target = reserve(name, item.file_size)
                with archive.open(item) as src:
                    write_file(src, target, item.file_size)
    else:
        raise ValueError(f"Expected a game folder, ZIP, SWF, COM, EXE, jsdos, NES, GB, GBC, GBA, PS1 CHD, ISO or CUE with BIN: {source}")
    if not names:
        raise ValueError("Empty game")
    # Strip a single enclosing export directory, never an arbitrary common prefix.
    while True:
        entries = list(dest.iterdir())
        if len(entries) != 1 or not entries[0].is_dir():
            return dest
        dest = entries[0]


class HTML(HTMLParser):
    def __init__(self):
        super().__init__()
        self.refs = []
        self.title = ""
        self.in_title = False

    def handle_starttag(self, tag, attrs):
        if tag == "title":
            self.in_title = True
        for key, value in attrs:
            if value and (key in ("src", "poster") or
                          (key == "href" and tag in ("base", "link", "use", "image"))):
                self.refs.append(value)

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False

    def handle_data(self, data):
        if self.in_title:
            self.title += data


def audit(root, entry, paths):
    warnings = set()
    title = ""
    for path in sorted(paths):
        p = root / path
        ext = p.suffix.lower()
        if ext not in (".htm", ".html", ".css", ".js", ".mjs"):
            continue
        if p.stat().st_size > SCAN_LIMIT:
            warnings.add(f"{path}: not scanned (over 4 MiB)")
            continue
        text = p.read_text("utf-8-sig", errors="replace")
        if ext in (".htm", ".html"):
            doc = HTML()
            doc.feed(text)
            doc.close()
            if path == entry:
                title = " ".join(doc.title.split())[:120]
            refs = doc.refs
        elif ext == ".css":
            refs = re.findall(r'''(?:url\(\s*|@import\s+)['"]?([^'")\s]+)''', text, re.I)
        else:
            refs = re.findall(r'''(?:\bfetch\s*\(|\bnew\s+Worker\s*\(|\bimport\s*\(|\bfrom\s+|\bimport\s+)\s*['"]([^'"]+)['"]''', text)
        for ref in refs:
            ref = ref.strip()
            if not ref or ref.startswith(("#", "data:", "blob:")):
                continue
            url = urlsplit(ref)
            if url.scheme or url.netloc or ref.startswith("/"):
                warnings.add(f"{path}: external or root-relative URL {ref[:140]}")
            elif url.path:
                local = posixpath.normpath(posixpath.join(posixpath.dirname(path), unquote(url.path)))
                if local not in paths:
                    warnings.add(f"{path}: missing asset {local[:140]}")
    return title, sorted(warnings)


@dataclass
class Game:
    title: str
    entry: str
    cover: str
    description: str
    files: int
    size: int
    kind: str


def prepare(source, staging, web, number, strict):
    root = copy_export(source, staging)
    config = root / "solz.json"
    metadata = {}
    if config.is_file():
        if config.stat().st_size > 65536:
            raise ValueError("solz.json exceeds 64 KiB")
        metadata = json.loads(config.read_text("utf-8-sig"))
        if not isinstance(metadata, dict) or not all(isinstance(v, str) for v in metadata.values()):
            raise ValueError("solz.json must be an object of strings")
        config.unlink()  # This is the temporary copy.
    paths = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
    for path in sorted(paths):
        parts = path.split("/")
        if (any(x.startswith("_") for x in parts) or "raw" in parts[:-1]
                or path.endswith((".sqlite", ".db", ".tmp"))):
            raise ValueError(f"Luna would omit this path: {path}")
    movies = [name for name in paths if name.lower().endswith(".swf")]
    carts = {}
    for name in paths:
        ext = Path(name).suffix.lower()
        if ext in retro_pack.CARTRIDGES:
            carts[name] = ext[1:]
        elif ext in ps1_pack.DISCS or (ext == ".exe" and ps1_pack.is_exe(root / name)):
            carts[name] = "ps1"
    dos_files = [name for name in paths if name not in carts and name.lower().endswith(dos_pack.EXTENSIONS)]
    default = "index.html"
    if default not in paths and carts and not metadata.get("entry"):
        if len(carts) > 1 or movies or dos_files:
            raise ValueError("Multiple launchers. Choose the main entry in solz.json.")
        default = next(iter(carts))
    if default not in paths and dos_files and not metadata.get("entry"):
        if len(dos_files) != 1 or movies:
            raise ValueError("Multiple launchers. Choose the main entry in solz.json.")
        default = dos_files[0]
    if default not in paths and movies:
        if len(movies) > 1 and not metadata.get("entry"):
            raise ValueError("Multiple SWFs. Choose the main entry in solz.json.")
        default = movies[0]
    entry = clean(metadata.get("entry", default))
    flash = entry.lower().endswith(".swf")
    dos = entry in dos_files
    cart = carts.get(entry)
    if entry not in paths or not (flash or dos or cart or entry.lower().endswith((".html", ".htm"))):
        raise ValueError(f"Missing HTML, DOS, console or Flash entry {entry!r}. Set entry in solz.json.")
    cover = metadata.get("cover", "")
    if cover and (clean(cover) not in paths or Path(cover).suffix.lower() not in
                  (".svg", ".png", ".jpg", ".jpeg", ".webp", ".gif", ".avif")):
        raise ValueError(f"Invalid cover image: {cover}")
    folder = f"games/g{number:03d}"
    target = web / folder
    target.parent.mkdir(exist_ok=True)
    if dos or cart:
        title = metadata.get("title", "").strip() or source.stem
        description = metadata.get("description", "")
        if cart:
            cover = retro_pack.prepare(root, entry, title, description, cover, target, cart)
        else:
            cover = dos_pack.prepare(root, paths, entry, title, description, cover, target)
        files = list(target.iterdir())
        return Game(title, f"{folder}/index.html", f"{folder}/{cover}" if cover else "",
                    description, len(files), sum(p.stat().st_size for p in files), cart or "dos")
    if flash:
        flash_pack.validate(root / entry)
    detected, warnings = audit(root, entry, paths)
    title = metadata.get("title", "").strip() or detected or source.stem
    for warning in warnings[:25]:
        print(f"Warning [{number}] {warning}")
    if strict and warnings:
        raise ValueError(f"Offline check failed with {len(warnings)} warning(s)")
    if flash:
        entry = flash_pack.wrapper(root, entry, title)
        paths.add(entry)
    size = sum((root / name).stat().st_size for name in paths)
    root.rename(target)
    return Game(title, f"{folder}/{entry}", f"{folder}/{cover}" if cover else "",
                metadata.get("description", ""), len(paths), size, "flash" if flash else "html5")
