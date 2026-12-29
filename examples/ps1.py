"""Build a small, reproducible PS1 homebrew disc without a proprietary SDK or BIOS."""
from pathlib import Path
import shutil
from struct import pack, pack_into, unpack_from
import subprocess

SOURCE = Path(__file__).with_name("neon.c")
SECTOR = 2048


def compile_exe(work):
    """Link a standalone MIPS I image in the PS1 main RAM window."""
    stem = "mipsel-linux-gnu-"
    gcc, objcopy = (shutil.which(stem + name) for name in ("gcc", "objcopy"))
    if not gcc or not objcopy:
        raise SystemExit("Install gcc-mipsel-linux-gnu and binutils-mipsel-linux-gnu to build the PS1 demo.")
    subprocess.run([gcc, "-march=mips1", "-mabi=32", "-mfp32", "-msoft-float",
                    "-G0", "-mno-abicalls", "-fno-pic", "-ffreestanding", "-nostdlib",
                    "-static", "-fno-stack-protector", "-Os", "-Wall", "-Wextra",
                    "-Wl,-e,boot,-Ttext,0x80010000,--build-id=none", SOURCE,
                    "-o", "neon.elf"], check=True, cwd=work)
    subprocess.run([objcopy, "-O", "binary", "-j", ".text", "-j", ".rodata", "-j", ".data",
                    "neon.elf", "neon.bin"], check=True, cwd=work)
    with (work / "neon.elf").open("rb") as f:
        entry, = unpack_from("<I", f.read(28), 24)
    code = (work/"neon.bin").read_bytes()
    if not 0x80010000 <= entry < 0x80010000 + len(code):
        raise ValueError("MIPS entry outside the PS1 executable")
    code += bytes(-len(code) % SECTOR)
    header = bytearray(SECTOR)
    header[:8] = b"PS-X EXE"
    pack_into("<IIII", header, 16, entry, 0, 0x80010000, len(code))
    pack_into("<I", header, 48, 0x801fff00)
    return header + code


def disc(exe, sectors=300):
    """One ISO 9660 data track. Fixed dates keep save IDs stable across rebuilds."""
    def both(fmt, n):
        return pack("<"+fmt, n) + pack(">"+fmt, n)

    def record(name, sector, size, directory=False):
        n = 33 + len(name)
        return (bytes([n+n%2, 0]) + both("I", sector) + both("I", size) +
                bytes([126,12,28,0,0,0,0, 2 if directory else 0,0,0]) +
                both("H",1) + bytes([len(name)]) + name + bytes(n%2))

    boot = b"BOOT = cdrom:\\SOLZ_005.00;1\r\nTCB = 4\r\nEVENT = 10\r\nSTACK = 801FFF00\r\n"
    count = max(sectors, 22+len(exe)//SECTOR)
    # The large test disc places the executable across its final two pages.
    start = count-257 if count >= 1024 else 22
    image = bytearray(count*SECTOR)

    def put(sector, data):
        image[sector*SECTOR:sector*SECTOR+len(data)] = data

    root = record(b"\0", 20, SECTOR, True)
    pvd = bytearray(SECTOR)
    pvd[:7] = b"\x01CD001\x01"
    pvd[8:40] = b"PLAYSTATION".ljust(32)
    pvd[40:72] = b"SOLZ_NEON".ljust(32)
    pvd[80:88] = both("I", count)
    pvd[120:140] = both("H",1)*2 + both("H",SECTOR) + both("I",10)
    pack_into("<I", pvd, 140, 18)
    pack_into(">I", pvd, 148, 19)
    pvd[156:190] = root
    pvd[190:813] = b" "*623
    pvd[813:881] = (b"2026122800000000\0"*2 + b"0000000000000000\0"*2)
    pvd[881] = 1
    put(16, pvd)
    put(17, b"\xffCD001\x01")
    for i, order in enumerate("<>"):
        put(18+i, pack(order+"BBIHBB", 1,0,20,1,0,0))
    put(20, root + record(b"\1",20,SECTOR,True) + record(b"SYSTEM.CNF;1",21,len(boot))
        + record(b"SOLZ_005.00;1",start,len(exe)))
    put(21, boot)
    put(start, exe)
    return image


def raw_track(image):
    """CD-ROM XA Mode 2 Form 1 sectors, with EDC and P/Q parity."""
    def bcd(n):
        return n // 10 * 16 + n % 10

    double, inverse, crc = [], [0]*256, []
    for i in range(256):
        double.append((i << 1) ^ (0x11d if i & 128 else 0))
        inverse[i ^ double[i]] = i
        v = i
        for _ in range(8):
            v = (v >> 1) ^ (0xd8018001 if v & 1 else 0)
        crc.append(v)

    def parity(data, columns, rows, step, stride):
        result = bytearray(columns*2)
        for i in range(columns):
            index = (i//2)*step + i%2
            a = b = 0
            for _ in range(rows):
                c = data[index]
                index = (index + stride) % len(data)
                a, b = double[a ^ c], b ^ c
            a = inverse[double[a] ^ b]
            result[i], result[i+columns] = a, a ^ b
        return result

    output = bytearray()
    cache = {}
    for sector in range(len(image)//SECTOR):
        payload = bytes(image[sector*SECTOR:(sector+1)*SECTOR])
        if payload not in cache:
            block = bytearray(b"\0\0\x08\0"*2 + payload)
            check = 0
            for value in block:
                check = (check >> 8) ^ crc[(check ^ value) & 255]
            block += pack("<I", check)
            block += parity(bytes(4)+block, 86, 24, 2, 86)
            block += parity(bytes(4)+block, 52, 43, 86, 88)
            cache[payload] = block
        seconds, frame = divmod(sector+150, 75)
        output += b"\0"+b"\xff"*10+b"\0"+bytes([bcd(seconds//60), bcd(seconds%60), bcd(frame), 2])
        output += cache[payload]
    return output


def build(work):
    exe = compile_exe(work)
    (work/"disc.iso").write_bytes(disc(exe, sectors=32768))
    (work/"neon.exe").write_bytes(exe)
    (work/"track.bin").write_bytes(raw_track(disc(exe)))
    (work/"disc.cue").write_text('FILE "track.bin" BINARY\n  TRACK 01 MODE2/2352\n    INDEX 01 00:00:00\n', encoding="ascii")
    if not shutil.which("chdman"):
        raise SystemExit("Install mame-tools to build the CHD demo.")
    subprocess.run(["chdman", "createcd", "-i", "disc.cue", "-o", "disc.chd",
                    "-c", "cdzl", "-np", "1"], check=True, cwd=work)
