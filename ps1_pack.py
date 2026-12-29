"""Single-disc PS1 inputs. Work only with staged files and explicit local tracks."""
import re
import shutil
from struct import pack, unpack_from
from zlib import crc32

DISCS = {".iso", ".cue", ".chd"}
MAX_DISC = 1024**3
PAGE_SIZE = 512 * 1024
PAGING_THRESHOLD = 16 * 1024**2


def hash_and_split(target, name, digest, paged):
    """Split only the disposable staging copy, leaving the logical disc hash intact."""
    path = target / name
    with path.open("rb") as stream:
        for index, block in enumerate(iter(lambda: stream.read(PAGE_SIZE), b"")):
            digest.update(block)
            if paged:
                # Independent ZIM articles avoid HTTP Range and whole-file decompression.
                # A zero page has only a header. Check all bytes on the reader, since
                # synchronous XHR on the main thread uses a single-byte text decoder.
                empty = block.count(0) == len(block)
                with (target / f"{name}.{index}.part").open("xb") as out:
                    out.write(pack("<BI", int(not empty), crc32(block)))
                    if not empty:
                        out.write(block)
    if paged:
        path.unlink()


def is_exe(path):
    with path.open("rb") as stream:
        return stream.read(8) == b"PS-X EXE"


def cue(path):
    """Whitelist directives, canonicalize names, and reject ambiguous file references."""
    if path.stat().st_size > 65536:
        raise ValueError("CUE exceeds 64 KiB")
    lines, tracks = [], []
    number = 0
    state = "start"
    for line in path.read_text("utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.upper().startswith("REM "):
            continue
        match = re.fullmatch(r'FILE\s+(?:"([^"]+)"|(\S+))\s+BINARY', line, re.I)
        if match:
            name = match[1] or match[2]
            if (not name.lower().endswith(".bin") or name.startswith(".") or
                    re.search(r'[\x00-\x1f/\\:*?"<>|]', name) or
                    any(t.name.casefold() == name.casefold() for t in tracks)):
                raise ValueError("Expected a unique sibling BIN filename in CUE")
            if len(tracks) >= 99 or state not in ("start", "indexed"):
                raise ValueError("Missing or excess tracks in CUE")
            tracks.append(path.with_name(name))
            lines.append(f'FILE "track{len(tracks):02d}.bin" BINARY')
            state = "file"
            continue
        match = re.fullmatch(r"TRACK\s+(\d{1,2})\s+(\S+)", line.upper())
        if match:
            if (state not in ("file", "indexed") or int(match[1]) != number + 1 or number >= 99 or
                    match[2] != ("AUDIO" if number else "MODE2/2352")):
                raise ValueError("Expected sequential MODE2/2352 then optional AUDIO tracks in CUE")
            number += 1
            state = "track"
            lines.append(f"  TRACK {number:02d} {match[2]}")
            continue
        match = re.fullmatch(r"(INDEX\s+0[01]|PREGAP|POSTGAP)\s+(\d{2}:[0-5]\d:[0-7]\d)", line.upper())
        if not match or state in ("start", "file") or int(match[2][-2:]) >= 75:
            raise ValueError("Unsupported CUE directive or timestamp")
        directive = " ".join(match[1].split())
        if directive == "INDEX 01":
            if state == "indexed" or (number == 1 and match[2] != "00:00:00"):
                raise ValueError("Invalid CUE INDEX 01")
            state = "indexed"
        elif (directive == "POSTGAP") != (state == "indexed"):
            raise ValueError("Invalid CUE directive order")
        lines.append(f"    {directive} {match[2]}")
    if state != "indexed":
        raise ValueError("Missing CUE track or INDEX 01")
    return tracks, "\n".join(lines) + "\n"


def validate_chd(stream, size):
    head = stream.read(124)
    if len(head) != 124 or head[:16] != b"MComprHD\0\0\0|\0\0\0\5":
        raise ValueError("Expected CHD v5 CD image")
    logical, table, metadata, hunk, unit = unpack_from(">QQQII", head, 32)
    if (not 17*2448 <= logical <= MAX_DISC or unit != 2448 or logical % unit or
            not 0 < hunk <= 1024**2 or hunk % unit or not 124 <= table < size or
            not 124 <= metadata <= size-16 or any(head[104:124])):
        raise ValueError("Invalid or parent-dependent CHD")
    stream.seek(metadata)
    header = stream.read(16)
    length = int.from_bytes(header[5:8], "big")
    if (header[:4] not in (b"CHT2", b"CHTR") or not 0 < length <= 1024 or
            metadata+16+length > size or
            not stream.read(length).startswith(b"TRACK:1 TYPE:MODE2_RAW ")):
        raise ValueError("Use a PS1 CHD with a MODE2_RAW first track")


def validate_data(path, raw):
    sector, offset = (2352, 24) if raw else (2048, 0)
    if path.stat().st_size % sector:
        raise ValueError("Incomplete PS1 CD sector")
    with path.open("rb") as stream:
        stream.seek(16*sector + offset)
        if stream.read(7) != b"\x01CD001\x01":
            raise ValueError("Missing ISO 9660 PS1 data track header")


def stage(path, target):
    ext = path.suffix.lower()
    size = path.stat().st_size
    if not 0 < size <= MAX_DISC:
        raise ValueError("PS1 image must be nonempty and at most 1 GiB")
    name = "game" + ext
    if ext == ".cue":
        tracks, text = cue(path)
        files = [name]
        for i, track in enumerate(tracks, 1):
            if track.is_symlink() or not track.is_file():
                raise ValueError(f"Missing or unsafe CUE track: {track.name}")
            length = track.stat().st_size
            size += length
            if not length or length % 2352 or size > MAX_DISC:
                raise ValueError("Invalid BIN length or disc over 1 GiB")
            if i == 1:
                validate_data(track, True)
            files.append(f"track{i:02d}.bin")
            shutil.copyfile(track, target / files[-1])
        (target/name).write_bytes(text.encode("ascii"))
        return files
    if ext == ".iso":
        validate_data(path, False)
    elif ext == ".chd":
        with path.open("rb") as stream:
            validate_chd(stream, size)
    elif ext == ".exe":
        with path.open("rb") as stream:
            head = stream.read(2048)
        if len(head) != 2048 or head[:8] != b"PS-X EXE":
            raise ValueError("Expected a PS-X EXE")
        pc, _, base, length = unpack_from("<IIII", head, 16)
        if (not length or size != 2048+length or pc % 4 or not base <= pc < base+length or
                (base & 0x1fffffff)+length > 2*1024**2):
            raise ValueError("Invalid PS-X EXE payload or entry point")
    else:
        raise ValueError("Expected PS1 CHD, CUE, ISO or PS-X EXE")
    shutil.copyfile(path, target/name)
    return [name]
