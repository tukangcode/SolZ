"""Build Orbit Kembar, an original SWF 7 game. No Flash IDE or external art."""
from pathlib import Path
from random import Random
from struct import pack
from zlib import compress

from PIL import Image, ImageDraw, ImageFont

SIZE = 480
CHOICES = (1, 0, 2, 2, 0)
WIN, RETRY = len(CHOICES), len(CHOICES) + 1
PALETTE = [("#ff925f", "#ffcf7a", "#e54a61"),
           ("#8c87ff", "#e8afff", "#6545be"),
           ("#32d8bb", "#c0fff1", "#1888ad")]


def sky(width, height, seed):
    image = Image.new("RGB", (width, height))
    draw = ImageDraw.Draw(image)
    rand = Random(seed)
    for y in range(height):
        v = y / height
        draw.line((0, y, width, y), (25 + int(33*v), 25 + int(8*v), 61 + int(43*v)))
    for _ in range(width * height // 1250):
        x, y = rand.randrange(width), rand.randrange(height)
        color = rand.choice(["#a0a5db", "#f2bfff", "#7c72b7"])
        draw.rectangle((x, y, x+1, y+1), color)
        if rand.random() < .12:
            draw.line((x-3, y, x+3, y), fill=color)
            draw.line((x, y-3, x, y+3), fill=color)
    return image


def planet(image, x, y, r, kind):
    main, light, shade = PALETTE[kind]
    disc = Image.new("RGB", (r*2, r*2), shade)
    draw = ImageDraw.Draw(disc)
    draw.ellipse((-r//4, -r//4, int(1.85*r), int(1.85*r)), fill=main)
    if kind == 0:
        for a, b, width in ((.6, .7, .26), (1.1, 1.32, .16), (1.25, .42, .12)):
            draw.ellipse(tuple(int(t*r) for t in (a-width,b-width,a+width,b+width)), fill=shade)
            draw.arc(tuple(int(t*r) for t in (a-width,b-width,a+width,b+width)), 30, 140, light, max(1,r//22))
    else:
        for n in (3, 6, 11):
            draw.line((0, n*r//7, 2*r, (n+3)*r//7), light, max(2, r//6))
    mask = Image.new("L", disc.size)
    ImageDraw.Draw(mask).ellipse((0, 0, 2*r-1, 2*r-1), fill=255)
    image.paste(disc, (x-r, y-r), mask)
    if kind == 1:
        # Tilted orbit in front of the planet.
        ring = Image.new("RGBA", (4*r, 4*r))
        ImageDraw.Draw(ring).arc((r//2, 17*r//10, 7*r//2, 23*r//10), -42, 222,
                                "#ffe197", max(3,r//9))
        ring = ring.rotate(20)
        image.paste(ring, (x-2*r, y-2*r), ring)


def scene(frame):
    page = sky(SIZE, SIZE, 17)
    draw = ImageDraw.Draw(page)

    def label(y, text, size, color="#fff6ea"):
        draw.text((240, y), text, fill=color, anchor="mm", font=ImageFont.load_default(size=size))

    for i in range(5):
        x = 143 + i*40
        color = "#67f1bf" if i < frame and frame != RETRY else "#665889"
        draw.rounded_rectangle((x, 25, x+32, 31), 3, color)
    if frame < WIN:
        label(67, "Cari planet kembar", 28)
        target = (frame * 2 + 1) % 3
        planet(page, 240, 183, 76, target)
        for i, x in enumerate((90, 240, 390)):
            draw.rounded_rectangle((x-67, 300, x+67, 440), 22, "#171a38", "#8474c0", 3)
            planet(page, x, 370, 39, (target + i - CHOICES[frame]) % 3)
        label(461, f"ORBIT   {frame+1}   /   5", 14, "#cdbff1")
    else:
        label(82, "Orbit lengkap!" if frame == WIN else "Orbit terlewat", 38)
        planet(page, 240, 211, 83, 2 if frame == WIN else 0)
        draw.rounded_rectangle((90, 341, 390, 415), 36, "#ffcd70")
        label(377, "Main lagi" if frame == WIN else "Coba lagi", 25, "#201c3d")
    return page


def ui16(n):
    return pack("<H", n)


def tag(code, payload=b""):
    n = len(payload)
    return ui16(code << 6 | min(n, 63)) + (pack("<I", n) if n >= 63 else b"") + payload


def bits(*fields):
    data = "".join(format(value & ((1 << width)-1), f"0{width}b") for value, width in fields)
    return bytes(int(data[i:i+8].ljust(8, "0"), 2) for i in range(0, len(data), 8))


def rect(w, h):
    return bits((15,5), (0,15), (w*20,15), (0,15), (h*20,15))


def matrix(x=0, y=0, scale=False):
    zoom = [(1,1), (22,5), (20 << 16,22), (20 << 16,22)] if scale else [(0,1)]
    return bits(*zoom, (0,1), (15,5), (x*20,15), (y*20,15))


def shape(ident, w, h, fill):
    # DefineShape3 with one fill and four straight edges in twips.
    edges = [(5,6), (1,5), (0,1), (0,1), (1,1)]
    for vertical, delta in enumerate((w,h,-w,-h)):
        edges.extend([(3,2), (13,4), (0,1), (vertical % 2,1), (delta*20,15)])
    return tag(32, ui16(ident) + rect(w,h) + b"\x01" + fill + b"\x00\x10" + bits(*edges, (0,6)))


def place(ident, depth, x=0, y=0):
    return tag(26, b"\x06" + ui16(depth) + ui16(ident) + matrix(x, y))


def button(ident, hit, destination):
    # AVM1 GoToFrame on release. The scene already contains the button artwork.
    record = b"\x08" + ui16(hit) + ui16(1) + matrix() + b"\0"
    return tag(7, ui16(ident) + record + b"\x81\x02\x00" + ui16(destination) + b"\0")


def game():
    definitions = shape(1, 134, 140, bytes(5)) + shape(2, 300, 74, bytes(5))
    timeline = b""
    previous = 0
    for frame in range(RETRY+1):
        bitmap = 10 + frame*10
        r, g, b, a = scene(frame).convert("RGBA").split()
        argb = Image.merge("RGBA", (a, r, g, b)).tobytes()
        definitions += tag(36, ui16(bitmap) + b"\x05" + ui16(SIZE)*2 + compress(argb))
        definitions += shape(bitmap+1, SIZE, SIZE, b"\x41" + ui16(bitmap) + matrix(scale=True))
        for depth in range(1, previous+1):
            timeline += tag(28, ui16(depth))
        timeline += place(bitmap+1, 1)
        if frame < WIN:
            for i in range(3):
                dest = frame+1 if i == CHOICES[frame] else RETRY
                definitions += button(bitmap+2+i, 1, dest)
                timeline += place(bitmap+2+i, 2+i, 23+i*150, 300)
            previous = 4
        else:
            definitions += button(bitmap+2, 2, 0)
            timeline += place(bitmap+2, 2, 90, 341)
            previous = 2
        timeline += tag(12, b"\x07\x00") + tag(1)  # ActionStop, ShowFrame
    body = rect(SIZE, SIZE) + ui16(24 << 8) + ui16(RETRY+1)
    body += tag(9, b"\x19\x19\x3d") + definitions + timeline + tag(0)
    return b"FWS\x07" + pack("<I", len(body)+8) + body


def export(folder: Path):
    folder.mkdir()
    (folder / "orbit.swf").write_bytes(game())
    cover = sky(640, 320, 3)
    for x, y, r, kind in [(97, 210, 52, 0), (525, 76, 45, 2), (320, 164, 118, 1)]:
        planet(cover, x, y, r, kind)
    cover.save(folder / "orbit.png")
    (folder / "solz.json").write_text(
        '{"title":"Orbit Kembar","description":"Pilih planet yang sama di lima orbit.",'
        '"entry":"orbit.swf","cover":"orbit.png"}', encoding="utf8")
