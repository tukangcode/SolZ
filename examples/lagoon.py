"""Teluk Mutiara. An original 32 KiB CGB cartridge, built without a boot ROM."""
from struct import pack

from examples.cartridges import Code, square, tile, won

REEF = (
    "....#...",
    ".##.o.#.",
    ".@o.#...",
    ".#..##o.",
    "o..#....",
    ".#...o#.",
)

SUB = """
0000000111000000 0000000120000000 0000000100000000 0000011111000000
0000122222100000 2001111111111000 2112222222333100 2122111223222310
2112133123232311 2112133123222311 2122111222333110 2002111111111100
0000222222221000 0000022222210000 0000000000000000 0000000000000000"""
PEARL = """
0000000000000000 0000000000030000 0000000000232000 0000001110030000
0000012221000000 0000123322100000 0000123222100000 0000122222100000
0010012221001000 0011001110011000 0022111111122000 0001221212210000
0000112121100000 0000011111000000 0000000000000000 0000000000000000"""
CORAL = """
0000000000000000 0000000021000000 0000000021000000 0000200021002100
0000210021012100 0000211121121000 0210022211210000 0211000211100000
0021110211000210 0002221111022100 0000022111221000 0001112111111000
0012332111223100 0122322222233210 0122111122111210 0011111111111100"""


def rgb(value):
    n = int(value[1:], 16)
    return pack("<H", ((n >> 19) & 31) | ((n >> 6) & 992) | ((n << 7) & 31744))


def gbc():
    # VRAM map bank 0 contains tiles. Bank 1 selects a palette for each cell.
    sea = "#103858"
    palettes = [
        [sea, "#205880", "#3888a0", "#68d0e8"],
        [sea, "#f06090", "#ffb0b0", "#fff8e0"],
        [sea, "#084050", "#10b898", "#90f098"],
        [sea, "#205070", "#f88868", "#ffe088"],
        [sea, "#f07040", "#ffe080", "#fff8d8"],
        [sea, "#f09830", "#fff8a8", "#202848"],  # OBJ 0
    ]
    tiles = bytearray(16)
    for art in (SUB, PEARL, CORAL):
        tiles.extend(square(art, True))
    for art in (
        "00000000 00000000 00011000 00100100 00011000 00000000 00000000 00000000",
        "00000000 00000000 00000000 00111100 00000000 00000000 00000000 00000000",
        "00000000 00022000 00200200 02000020 02000020 00200200 00022000 00000000",
        "00000000 00033000 00333200 03222210 02222210 00221100 00011000 00000000",
        "11111111 22211112 00322220 00000000 00000000 00000000 00000000 00000000",
        "00000000 00001000 00012100 00123210 00012100 00001000 00000000 00000000",
    ):
        tiles.extend(tile(art, True))
    tiles.extend(b"".join(won(True)))  # 19, 20, 21

    board, colors = bytearray(1024), bytearray(1024)
    for x in range(20):
        board[64+x] = 17
        for y in range(3, 15):
            if x in (0, 19) or (x*5+y*7) % 17 == 0:
                board[32*y+x] = 13 + (x+y) % 2
        if x in (2, 17):
            board[32+x] = 18
            colors[32+x] = 4
    for x in range(5):
        board[32+5+2*x] = 15
        colors[32+5+2*x] = 1
        colors[32*16+7+x] = 4
    layout = "".join(REEF)
    pearls = []
    for pos, cell in enumerate(layout):
        start = 32*(3+2*(pos//8)) + 2+2*(pos%8)
        if cell == "o":
            pearls.append((pos, start))
        if cell in "o#":
            for n, d in enumerate((0, 1, 32, 33)):
                board[start+d] = (5 if cell == "o" else 9)+n
                colors[start+d] = 1 if cell == "o" else 2+pos%2

    rom = bytearray(32768)
    rom[0x100:0x104] = bytes([0, 0xc3, 0x50, 1])
    rom[0x104:0x108] = b"\xce\xed\x66\x66"  # four-byte mGBA detection signature
    rom[0x134:0x13e] = b"SOLZ TELUK"
    rom[0x143] = 0xc0
    rom[0x14d] = (-sum(rom[0x134:0x14d]) - 25) & 255
    rom[0x2000:0x2000+len(tiles)] = tiles
    rom[0x2400:0x2800], rom[0x2800:0x2c00] = board, colors
    rom[0x2c00:0x2c30] = b"".join(rgb(color) for row in palettes for color in row)

    # Precompute legal moves. The CPU reads one table per direction.
    for direction, (dx, dy) in enumerate(((1,0), (-1,0), (0,-1), (0,1))):
        for i in range(48):
            x, y = i % 8 + dx, i // 8 + dy
            ok = 0 <= x < 8 and 0 <= y < 6 and REEF[y][x] != "#"
            rom[0x3000 + direction*256+i] = 8*y+x if ok else i

    # HRAM 80 = position, 81 = last input, 82 = new presses, 83 = count,
    # 90..94 = individual pearls. The four OBJ tiles move together.
    c = Code(0x150)
    e, j, label = c.emit, c.jump, c.label
    e(0xf3,0x31,0xfe,0xff,0xaf,0xe0,0x81)
    label("reset")
    e(0xf0,0x40,0xcb,0x7f,0x28,6,0xf0,0x44,0xfe,144,0x38,0xfa)
    e(0xaf,0xe0,0x40,0xe0,0x42,0xe0,0x43,0xe0,0x83)
    for i in range(5):
        e(0xe0,0x90+i)
    e(0x21,0,0xfe,0x06,160,0x22,0x05,0x20,0xfc)  # clear OAM
    for bank, src, dst, length in ((1,0x2800,0x9800,1024), (0,0x2400,0x9800,1024),
                                   (0,0x2000,0x8000,len(tiles))):
        e(0x3e,bank,0xe0,0x4f,0x21,*pack("<H",src),0x11,*pack("<H",dst),0x01,*pack("<H",length))
        e(0x2a,0x12,0x13,0x0b,0x78,0xb1,0x20,0xf8)
    e(0x21,0,0x2c)
    for port, length in ((0x68,40),(0x6a,8)):
        e(0x3e,0x80,0xe0,port,0x06,length,0x2a,0xe0,port+1,0x05,0x20,0xfa)
    e(0x3e,layout.index("@"),0xe0,0x80)
    j(0xcd,"ship")
    e(0x3e,0x93,0xe0,0x40)
    label("poll")
    # VBlank. Positive edges give one move even for a long tap.
    e(0xf0,0x44,0xfe,144,0x30,0xfa,0xf0,0x44,0xfe,144,0x38,0xfa)
    for select in (0x10,0x20):
        e(0x3e,select,0xe0,0,0xf0,0,0xf0,0,0xf0,0,0x2f,0xe6,15)
        if select == 0x10:
            e(0xcb,0x37,0x47)
    e(0xb0,0x47,0x3e,0x30,0xe0,0,0xf0,0x81,0x2f,0xa0,0xe0,0x82)
    e(0x78,0xe0,0x81,0xf0,0x82,0xe6,0xa0)
    j(0xc2,"reset")
    e(0xf0,0x83,0xfe,5)
    j(0xca,"poll")
    e(0xf0,0x80,0x6f,0xf0,0x82)
    for direction in range(4):
        e(0xcb,0x47+8*direction,0x26,0x30+direction)  # BIT n,A / LD H,page
        j(0xc2,"move")
    j(0xc3,"poll")
    label("move")
    e(0x7e,0xe0,0x80)
    j(0xcd,"ship")
    for i, (pos, start) in enumerate(pearls):
        e(0xf0,0x80,0xfe,pos)
        j(0x20,f"skip{i}",True)
        e(0xf0,0x90+i,0xb7)
        j(0xc2,"poll")
        e(0xaf)
        for d in (0,1,32,33):
            e(0xea,*pack("<H",0x9800+start+d))
        e(0x3c,0xe0,0x90+i,0x3e,16,0xea,37+i*2,0x98)
        j(0xc3,"pickup")
        label(f"skip{i}")
    j(0xc3,"poll")
    label("pickup")
    # A single short pulse, routed to both channels.
    for port, value in ((0x26,0x80),(0x24,0x77),(0x25,0x22),(0x16,0x9c),
                        (0x17,0xa1),(0x18,0x68),(0x19,0xc7)):
        e(0x3e,value,0xe0,port)
    e(0xf0,0x83,0x3c,0xe0,0x83,0xfe,5)
    j(0xc2,"poll")
    for i, glyph in enumerate((19,20,19,20,21)):
        e(0x3e,glyph,0xea,7+i,0x9a)
    j(0xc3,"poll")
    label("ship")
    e(0xf0,0x80,0xe6,0x38,0x87,0xc6,40,0x57)  # Y+16
    e(0xf0,0x80,0xe6,7,0xcb,0x37,0xc6,24,0x5f,0x21,0,0xfe)  # X+8
    for n in range(4):
        e(0x7a,0xc6,8*(n//2),0x22,0x7b,0xc6,8*(n%2),0x22)
        e(0x3e,n+1,0x22,0xaf,0x22)
    e(0xc9)
    code = c.finish()
    assert 0x150+len(code) <= 0x2000
    rom[0x150:0x150+len(code)] = code
    rom[0x14e:0x150] = pack(">H", sum(rom) & 65535)
    return bytes(rom)
