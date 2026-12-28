"""Two original homebrew cartridges with native, short sound effects. No BIOS or external ROM assets."""
import json
from struct import pack


class Code:
    """Tiny label resolver for the two little-endian machine code listings."""

    def __init__(self, origin):
        self.origin = origin
        self.data = bytearray()
        self.labels = {}
        self.patches = []

    def emit(self, *values):
        self.data.extend(values)

    def label(self, name):
        self.labels[name] = self.origin + len(self.data)

    def jump(self, opcode, name, relative=False):
        self.emit(opcode)
        self.patches.append((len(self.data), name, relative))
        self.data.extend(bytes(1 if relative else 2))

    def finish(self):
        for offset, name, relative in self.patches:
            address = self.labels[name]
            if relative:
                self.data[offset:offset+1] = pack("b", address - self.origin - offset - 1)
            else:
                self.data[offset:offset+2] = pack("<H", address)
        return bytes(self.data)


def tile(rows, gb=False):
    planes = [bytes(sum(((int(p) >> bit) & 1) << (7-x) for x, p in enumerate(line))
                    for line in rows.split()) for bit in (0, 1)]
    assert len(planes[0]) == 8
    if gb:
        return bytes(v for pair in zip(*planes) for v in pair)
    return b"".join(planes)


def square(rows, gb=False):
    return b"".join(tile(" ".join(row[x:x+8] for row in rows.split()[y:y+8]), gb)
                    for y in (0, 8) for x in (0, 8))


SHIP = """
0000000330000000 0000003333000000 0000033113300000 0000031111300000
0000331111330000 0000333113330000 0003333333333000 0031333333331300
0031133333311300 0311133333311130 0311033333301130 0310033333300130
0300002222000030 0000000220000000 0000000220000000 0000000000000000"""
STAR = """
0000000000000000 0000000220000000 0000002332000000 0000002332000000
0000023333200000 0002233333322000 0023333333333200 0233333113333320
0023333113333200 0002233333322000 0000023333200000 0000002332000000
0000002332000000 0000000220000000 0000000000000000 0000000000000000"""


def won(gb):
    for letter in ("30000 30000 30000 30000 30000 30000 33333",
                   "30003 30003 30003 30003 30003 30003 03330",
                   "03333 30000 30000 03330 00003 00003 33330"):
        yield tile(" ".join("0"+row+"00" for row in letter.split())+" 00000000", gb)


def nes():
    # NROM-128. Background in CHR bank 0, sprite quads in bank 1.
    bg = bytes(16) + b"".join(tile(t) for t in [
        "00000000 00000000 00000000 00011000 00011000 00000000 00000000 00000000",
        "00000000 00000000 00030000 00333000 00030000 00000000 00000000 00000000",
        "00000001 00000011 00000111 00001111 00011111 00111111 01111111 11111111",
        "10000000 11000000 11100000 11110000 11111000 11111100 11111110 11111111",
        "11111111 11111111 11111111 11111111 11111111 11111111 11111111 11111111",
        "11111111 11111111 11111111 11111111 12211111 12211111 11111111 11111111",
        "00000000 00000000 22222222 22222222 00000000 00000000 00000000 00000000",
    ])
    chars = square(SHIP) + square(STAR) + tile(
        "00111100 01100110 11000011 10000001 10000001 11000011 01100110 00111100") + tile(
        "00033000 00333300 03333330 33333333 33333333 03333330 00333300 00033000")
    chars += b"".join(won(False))
    sky = bytearray(1024)
    for y in range(2, 22):
        for x in range(32):
            if y != 6 and (x*23 + y*y + 5*y) % 41 == 1:
                sky[y*32+x] = 2
            if 6 <= x <= 24 and 8 <= y <= 18 and not (x%2 or y%2):
                sky[y*32+x] = 1
    for x in range(32):
        height = 21 + (x//2*7 % 5)
        sky[height*32+x] = 3 + x%2
        for y in range(height+1, 30):
            sky[y*32+x] = 6 if (x+y*3)%5 == 1 else 5
    sky[5*32+5:5*32+27] = bytes([7])*22
    sky[20*32+5:20*32+27] = bytes([7])*22
    colors = bytes([1, 18, 38, 48]*4 + [1, 17, 38, 48, 1, 40, 23, 40]*2)
    c = Code(0xc000)
    e, j, label = c.emit, c.jump, c.label
    # Disable rendering, wait for the PPU, hide unused sprites.
    e(0x78,0xd8,0xa2,0xff,0x9a,0xe8,0x8e,0,0x20,0x8e,1,0x20,0x2c,2,0x20)
    wait = (0x2c,2,0x20,0x10,0xfb)
    e(*wait, *wait, 0xa9,0xff,0x9d,0,2,0xe8,0xd0,0xfa)
    for addr, data, size in [(0x3f00,0xd000,32), (0x2000,0xd100,1024)]:
        e(0xa9,addr>>8,0x8d,6,0x20,0xa9,0,0x8d,6,0x20)
        for page in range((size+255)//256):
            e(0xa2,0,0xbd,0,(data>>8)+page,0x8d,7,0x20,0xe8,0xe0,size%256,0xd0,0xf5)
    # Zero-page 0/1 ship, 2 progress, 3/4 controller, 5 new presses.
    label("reset")
    e(0xa9,0,0x85,8,0x8d,0x15,0x40)  # initialize remaining sound frames
    e(0xa9,64,0x85,0,0xa9,112,0x85,1,0xa9,0,0x85,2,0x85,3)
    label("frame")
    # Silence pulse 1 after 14 frames, even if the length counter is halted.
    e(0xa5,8,0xf0,9,0xc6,8,0xd0,5,0xa9,0,0x8d,0x15,0x40)
    e(0xa5,3,0x85,4,0xa9,1,0x8d,0x16,0x40,0xa9,0,0x8d,0x16,0x40)
    e(0xa2,8,0xad,0x16,0x40,0x4a,0x26,3,0xca,0xd0,0xf7)
    e(0xa5,4,0x49,255,0x25,3,0x85,5,0x29,0x10)
    j(0xd0,"reset",True)
    e(0xa5,2,0xc9,5)
    j(0xf0,"draw",True)
    for mask, axis, bound, delta in [(1,0,192,16),(2,0,48,240),(4,1,144,16),(8,1,64,240)]:
        e(0xa5,5,0x29,mask,0xf0,11,0xa5,axis,0xc9,bound,0xf0,5,0x18,0x69,delta,0x85,axis)
    # One active beacon at a time.
    e(0xa6,2,0xbd,0x20,0xd0,0xc5,0,0xd0,12,0xbd,0x26,0xd0,0xc5,1,0xd0,5,0xe6,2)
    j(0x20,"star_sound")
    label("draw")
    e(0xa6,2,0xbd,0x20,0xd0,0x85,6,0xbd,0x26,0xd0,0x85,7)
    for i in range(8):
        src = 6 if i >= 4 else 0
        for field, axis, offset in [(0,1,(i//2%2)*8-1),(3,0,i%2*8)]:
            e(0xa5,src+axis,0x18,0x69,offset%256,0x8d,4*i+field,2)
        e(0xa9,i,0x8d,4*i+1,2,0xa9,i//4,0x8d,4*i+2,2)
    for i in range(5):
        start = 32+i*4
        e(0xa9,23,0x8d,start,2,0xa9,92+i*16,0x8d,start+3,2,0xa9,1,0x8d,start+2,2)
        e(0xe0,i+1,0xa9,8,0x69,0,0x8d,start+1,2)
    # Five sprite tiles spell LULUS when all beacons are lit.
    for i, letter in enumerate([10,11,10,11,12]):
        start = 52+4*i
        e(0xa9,letter,0x8d,start+1,2,0xa9,108+i*8,0x8d,start+3,2,0xa9,0,0x8d,start+2,2)
        e(0xe0,5,0xa9,255,0x90,2,0xa9,51,0x8d,start,2)
    e(*wait,0xa9,0,0x8d,3,0x20,0xa9,2,0x8d,0x14,0x40)
    e(0xa9,8,0x8d,0,0x20,0xa9,0,0x8d,5,0x20,0x8d,5,0x20,0xa9,0x1e,0x8d,1,0x20)
    j(0x4c,"frame")
    # Short pulse on collecting a beacon, produced by the NES APU.
    label("star_sound")
    e(0xa9,14,0x85,8)
    for register, value in [(0x15,1),(0,0xb7),(1,0),(2,0x91),(3,0x20)]:
        e(0xa9,value,0x8d,register,0x40)
    e(0x60)
    prg = bytearray(16384)
    code = c.finish()
    prg[:len(code)] = code
    prg[0x1000:0x1020] = colors
    prg[0x1020:0x102c] = bytes([112,112,176,176,128,0,112,80,80,128,128,240])
    prg[0x1100:0x1500] = sky
    prg[-6:] = pack("<HHH", *([0xc000]*3))
    return b"NES\x1a\x01\x01" + bytes(10) + prg + bg.ljust(4096,b"\0") + chars.ljust(4096,b"\0")


BUD = """
0000000000000000 0000000000000000 0000000000000000 0000000000000000
0000000000000000 0000000000000000 0000000000000000 0000000012222000
0002221023320000 0000233233200000 0000023330000000 0000000330000000
0000012332100000 0000000000000000 0000000000000000 0000000000000000"""
BLOOM = """
0000000000000000 0000000330000000 0000333223330000 0000322222230000
0000032002300000 0000322222230000 0000323223230000 0000033333300000
0000000330000000 0000220330220000 0000032332300000 0000002332000000
0000012332100000 0000000000000000 0000000000000000 0000000000000000"""


def selected(sprite):
    rows = sprite.split()
    for i in (0, 15):
        rows[i] = "3333" + rows[i][4:12] + "3333"
    for i in (1, 2, 3, 12, 13, 14):
        rows[i] = "3" + rows[i][1:15] + "3"
    return " ".join(rows)


def gb():
    # ROM-only LR35902 program. HRAM: 80 cursor, 81 last input, 82 edges,
    # 83 win, 90..98 flower states. No boot ROM or logo required by Gambatte.
    rom = bytearray(32768)
    rom[0x100:0x104] = bytes([0, 0xc3, 0x50, 1])
    rom[0x134:0x13e] = b"SOLZ TAMAN"
    rom[0x14d] = (-sum(rom[0x134:0x14d]) - 25) & 255
    tiles = bytes(16) + b"".join(square(s, True) for s in (BUD, BLOOM, selected(BUD), selected(BLOOM)))
    tiles += tile("00000000 00000000 00000000 00011000 00011000 00000000 00000000 00000000", True)
    tiles += tile("00000000 03333330 03000030 03000030 03000030 03000030 03333330 00000000", True)
    tiles += tile("00000000 03333330 03222230 03233230 03233230 03222230 03333330 00000000", True)
    tiles += tile("00000000 00000000 00300300 00033000 00033000 00300300 00000000 00000000", True)
    tiles += tile("00000000 00000000 00000003 00000033 00300330 00033300 00003000 00000000", True)
    tiles += b"".join(won(True))
    rom[0x2000:0x2000+len(tiles)] = tiles
    board = bytearray(1024)
    for y in range(18):
        for x in range(20):
            if (x in (1,18) and 2 <= y <= 15) or (y in (2,15) and 1 < x < 18):
                board[32*y+x] = 20 if (x+y)%4 == 0 else 17
    rom[0x2400:0x2800] = board
    c = Code(0x150)
    j, e, label = c.jump, c.emit, c.label
    e(0xf3,0x31,0xfe,0xff,0xaf,0xe0,0x81)  # DI, SP, previous input
    j(0xcd,"off")
    for src, dst, length in [(0x2000,0x8000,len(tiles)), (0x2400,0x9800,1024)]:
        e(0x21,*pack("<H",src),0x11,*pack("<H",dst),0x01,*pack("<H",length))
        e(0x2a,0x12,0x13,0x0b,0x78,0xb1,0x20,0xf8)  # copy BC bytes
    e(0xaf,0xe0,0x42,0xe0,0x43,0x3e,0xe4,0xe0,0x47)
    label("reset")
    e(0x3e,4,0xe0,0x80,0xaf,0xe0,0x83)
    for i in range(9):
        e(0xe0,0x90+i)
    j(0xc3,"draw")
    label("off")
    e(0xf0,0x40,0xcb,0x7f,0xc8)  # already off
    e(0xf0,0x44,0xfe,144,0x38,0xfa,0xaf,0xe0,0x40,0xc9)
    label("poll")
    # Read both halves of the joypad once per frame.
    e(0xf0,0x44,0xfe,144,0x30,0xfa,0xf0,0x44,0xfe,144,0x38,0xfa)
    for select in (0x10,0x20):
        e(0x3e,select,0xe0,0,0xf0,0,0xf0,0,0xf0,0,0x2f,0xe6,15)
        if select == 0x10:
            e(0xcb,0x37,0x47)
    e(0xb0,0x47,0x3e,0x30,0xe0,0,0xf0,0x81,0x2f,0xa0,0xe0,0x82)
    e(0x78,0xe0,0x81,0xf0,0x82,0xb7)
    j(0xca,"poll")
    e(0xe6,0xa0)  # B or Start
    j(0xc2,"reset")
    e(0xf0,0x83,0xb7)
    j(0xc2,"poll")
    for mask, boundary, step in [(1,(2,5,8),1),(2,(0,3,6),-1),(4,(0,1,2),-3),(8,(6,7,8),3)]:
        e(0xf0,0x82,0xe6,mask)
        j(0x28, f"skip{mask}", True)
        e(0xf0,0x80)
        for edge in boundary:
            e(0xfe,edge)
            j(0xca,"poll")
        e(0xc6,step%256,0xe0,0x80)
        j(0xc3,"draw")
        label(f"skip{mask}")
    e(0xf0,0x82,0xe6,16)
    j(0xca,"poll")
    # A short click via the cartridge's actual Game Boy pulse channel.
    for reg,val in [(0x26,0x80),(0x24,0x77),(0x25,0x22),(0x16,0x98),
                    (0x17,0xa1),(0x18,0x25),(0x19,0xc7)]:
        e(0x3e,val,0xe0,reg)
    # A toggles the selected plot and orthogonal neighbours.
    for i in range(9):
        e(0xf0,0x80,0xfe,i)
        j(0x20,f"next{i}",True)
        for k in range(9):
            if abs(i//3-k//3) + abs(i%3-k%3) <= 1:
                e(0xf0,0x90+k,0xee,1,0xe0,0x90+k)
        j(0xc3,"draw")
        label(f"next{i}")
    label("draw")
    j(0xcd,"off")
    e(0x06,1)  # B = all plots in bloom
    for i in range(9):
        addr = 0x9800 + 32*(4+4*(i//3)) + 5+4*(i%3)
        e(0xf0,0x90+i,0xa0,0x47,0xf0,0x90+i,0xc6,18,0xea,37+i,0x98)
        e(0xf0,0x90+i,0x87,0x87,0x3c,0x4f,0xf0,0x80,0xfe,i,0x79,0x20,2,0xc6,8)
        for offset in (0,1,32,33):
            e(0xea,*pack("<H",addr+offset),0x3c)
    e(0x78,0xe0,0x83,0xb7,0x3e,0,0x28,2,0x3e,21,0xea,47,0x98)
    for x, letter in enumerate([22,23,22,23,24]):
        e(0x78,0xb7,0x28,2,0x3e,letter,0xea,7+x,0x9a)
    e(0x3e,0x91,0xe0,0x40)
    j(0xc3,"poll")
    code = c.finish()
    rom[0x150:0x150+len(code)] = code
    rom[0x14e:0x150] = pack(">H", sum(rom) & 65535)
    return bytes(rom)


def cover(kind):
    # Use the cartridge's own pixels for inline catalog art.
    if kind == "nes":
        palette = ("#231e76", "#69ceff", "#ff715e", "#fffbe3")
        layers = [(SHIP,24,7,2), (STAR,62,6,1)]
        scene = '<path fill="#5656cb" d="M0 33h8v-8h9v5h7v5h25v-4h10v-6h9v6h12v9H0z"/>'
        scene += '<path fill="#fda356" d="M8 35h2v2H8zM56 36h2v2h-2zM63 29h2v2h-2z"/>'
    else:
        palette = ("#d8edb2", "#a1d674", "#448662", "#1d4844")
        layers = [(BUD,4,15,1), (BLOOM,24,2,2), (BLOOM,61,15,1)]
        scene = '<path fill="#a1d674" d="M0 28h22v3h10v-2h16v2h10v-3h22v12H0z"/>'
    for art, x, y, scale in layers:
        for color in "123":
            path = "".join(f"M{i} {j}h1v1h-1z" for j, row in enumerate(art.split())
                           for i, pixel in enumerate(row) if pixel == color)
            scene += f'<path fill="{palette[int(color)]}" transform="translate({x} {y}) scale({scale})" d="{path}"/>'
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="640" height="320" viewBox="0 0 80 40" '
            f'shape-rendering="crispEdges"><rect width="80" height="40" fill="{palette[0]}"/>'
            f'<path fill="{palette[2]}" d="M15 13h1v3h-1zM14 14h3v1h-3zM60 5h1v3h-1zM59 6h3v1h-3z"/>'
            f'{scene}</svg>')


def export(directory):
    result = []
    for title, kind, data, description in [
        ("Rute Senja", "nes", nes(), "Arahkan kapal ke lima bintang. Tekan Start untuk mengulang."),
        ("Kebun Pagi", "gb", gb(), "Mekarkan sembilan bunga. Pilih petak dengan panah. A membalik petak dan tetangganya. B mengulang."),
    ]:
        folder = directory / title
        folder.mkdir()
        (folder / f"demo.{kind}").write_bytes(data)
        (folder / "cover.svg").write_text(cover(kind), encoding="utf8")
        (folder / "solz.json").write_text(json.dumps({
            "title": title, "description": description, "cover": "cover.svg"
        }), encoding="utf8")
        result.append(folder)
    return result
