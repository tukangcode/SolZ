"""Offline cartridge import and pinned EmulatorJS runtime selection."""
from hashlib import sha256
from html import escape
from pathlib import Path
import shutil
from string import Template
import subprocess
import tarfile
import json
import ps1_pack

ROOT = Path(__file__).resolve().parent
CACHE = ROOT / "node_modules/.solz"
CORES = {"nes": "fceumm", "gb": "gambatte", "gbc": "mgba", "gba": "mgba", "ps1": "pcsx_rearmed"}
CARTRIDGES = {"." + kind for kind in CORES if kind != "ps1"}
LABELS = {"nes": "NES", "gb": "GAME BOY", "gbc": "GAME BOY COLOR", "gba": "GAME BOY ADVANCE", "ps1": "PS1"}
VERSION = "4.2.3"
PACKAGES = {
    "emulatorjs": "8033a18a3398cae5efd7a4c12a633b10672435977290959633d671365b589639",
    "core-fceumm": "72d7ec8a1cace14448b9f2e177e64a37120543e117d274072b02b67576d54025",
    "core-gambatte": "2edc2ed30fb18da28f67e95209a25f18307913a7eaba693d0d8481986c2fdd32",
    "core-mgba": "9ea664b4f998f6304a49c31a427206e2c12a3c1aa3652765ec5aa6db42cad529",
    "core-pcsx_rearmed": "d641b90c4d4bea0a29e55803a5bc7bd02eb9980e7b4684be6e64618ff165d923",
}


def package(name):
    path = CACHE / f"emulatorjs-{name}-{VERSION}.tgz"
    if not path.is_file() or sha256(path.read_bytes()).hexdigest() != PACKAGES[name]:
        raise ValueError(f"Missing or invalid {name}. Run python retro_pack.py after npm ci.")
    return path


def validate(path, kind):
    size = path.stat().st_size
    with path.open("rb") as stream:
        header = stream.read(0x150)
    if kind == "nes":
        if size < 16 or header[:4] != b"NES\x1a" or not header[4]:
            raise ValueError("Invalid iNES cartridge header")
        if header[7] & 12 == 8:
            raise ValueError("NES 2.0 is not supported yet. Use iNES.")
        expected = 16 + (512 if header[6] & 4 else 0) + header[4]*16384 + header[5]*8192
    elif kind == "gba":
        # GBA headers have no ROM size field. A trimmed dump need not be a power of two.
        if not 0xc0 < size <= 32 * 1024**2 or header[3] != 0xea or header[0xb2] != 0x96:
            raise ValueError("Expected a Game Boy Advance ROM up to 32 MiB")
        if (-sum(header[0xa0:0xbd]) - 0x19) & 255 != header[0xbd]:
            raise ValueError("Invalid Game Boy Advance header checksum")
        return
    elif kind in ("gb", "gbc"):
        if size < 0x150 or header[0x148] > 8:
            raise ValueError("Invalid Game Boy cartridge size")
        if kind == "gb" and header[0x143] == 0xc0:
            raise ValueError("Expected a monochrome-compatible Game Boy ROM")
        if kind == "gbc" and (header[0x143] not in (0x80, 0xc0) or
                              header[0x104:0x108] != b"\xce\xed\x66\x66"):
            raise ValueError("Expected a Game Boy Color ROM with a valid mGBA signature")
        if (-sum(header[0x134:0x14d]) - 25) & 255 != header[0x14d]:
            raise ValueError("Invalid Game Boy header checksum")
        expected = 32768 << header[0x148]
    else:
        raise ValueError(f"Unknown cartridge type: {kind}")
    if size != expected:
        raise ValueError(f"Cartridge size mismatch. Expected {expected} bytes")


def prepare(root, entry, title, description, cover, target, kind):
    target.mkdir()
    if kind == "ps1":
        files = ps1_pack.stage(root / entry, target)
    else:
        validate(root / entry, kind)
        files = [f"game.{kind}"]
        shutil.copyfile(root / entry, target / files[0])
    digest = sha256()
    sizes = {name: (target / name).stat().st_size for name in files}
    paged = kind == "ps1" and sum(sizes.values()) >= ps1_pack.PAGING_THRESHOLD
    for name in files:
        if len(files) > 1:
            digest.update(sizes[name].to_bytes(8, "big"))
        ps1_pack.hash_and_split(target, name, digest, paged and not name.endswith(".cue"))
    if cover:
        image = "cover" + Path(cover).suffix.lower()
        shutil.copyfile(root / cover, target / image)
        cover = image
    page = Template((ROOT / "retro/player.html").read_text("utf8")).substitute(
        title=escape(title), description=escape(description), kind=kind.upper(),
        core=CORES[kind], rom=files[0], digest=digest.hexdigest(), engine=VERSION,
        files=escape(json.dumps(sizes)), page_size=ps1_pack.PAGE_SIZE if paged else 0,
        codec=('<script defer src="../../retro/fflate.js"></script>\n'
               '<script defer src="../../retro/ps1.js"></script>') if kind == "ps1" else "")
    (target / "index.html").write_text(page, encoding="utf8")
    return cover


def copy_members(name, mapping, dest):
    # Only copy known regular files to fixed paths. Never run package scripts.
    with tarfile.open(package(name), "r:gz") as archive:
        for source, target in mapping.items():
            info = archive.getmember("package/" + source)
            if not info.isfile():
                raise ValueError(f"Bad runtime member {source}")
            with archive.extractfile(info) as src, (dest / target).open("wb") as out:
                shutil.copyfileobj(src, out)


def install(web, kinds):
    dest = web / "retro"
    (dest / "cores/reports").mkdir(parents=True)
    (dest / "compression").mkdir()
    (dest / "src").mkdir()
    for name in ("player.js", "saves.js", "library.js", "player.css", "SOURCES.txt"):
        shutil.copyfile(ROOT / "retro" / name, dest / name)
    files = ["emulator.css", "compression/extract7z.js"] + [
        f"src/{name}.js" for name in ("emulator", "nipplejs", "shaders", "storage",
                                      "gamepad", "GameManager", "compression")]
    mapping = {"data/" + path: path for path in files}
    mapping["LICENSE"] = "GPL-3.txt"
    copy_members("emulatorjs", mapping, dest)
    # Reuse the standard GPL v2 text already installed by npm ci.
    shutil.copyfile(ROOT / "node_modules/emulators/LICENSE", dest / "GPL-2.txt")
    cores = {CORES[kind] for kind in kinds}
    if "pcsx_rearmed" in cores:
        shutil.copyfile(ROOT / "retro/ps1.js", dest / "ps1.js")
        lib = ROOT / "node_modules/fflate"
        shutil.copyfile(lib / "umd/index.js", dest / "fflate.js")
        shutil.copyfile(lib / "LICENSE", dest / "fflate-LICENSE.txt")
    if "mgba" in cores:
        shutil.copyfile(ROOT / "retro/MPL-2.0.txt", dest / "MPL-2.0.txt")
    for core in sorted(cores):
        data = core + "-legacy-wasm.data"
        report = "reports/" + core + ".json"
        copy_members("core-" + core, {data: "cores/" + data, report: "cores/" + report}, dest)


if __name__ == "__main__":
    # Installing the frontend normally also fetches every unrelated console.
    CACHE.mkdir(parents=True, exist_ok=True)
    subprocess.run([shutil.which("npm") or "npm", "pack", "--ignore-scripts", "--silent",
                    *(f"@emulatorjs/{name}@{VERSION}" for name in PACKAGES)], cwd=CACHE, check=True)
    for name in PACKAGES:
        print("Verified", package(name).name)
