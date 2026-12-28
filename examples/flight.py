"""Generate the pixel art and assemble Lintas Awan for the GBA."""
from pathlib import Path
import shutil
from struct import pack
import subprocess
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw

from examples.lagoon import CORAL, PEARL, SUB

FONT = {
    "A": (14,17,17,31,17,17,17), "I": (31,4,4,4,4,4,31), "L": (16,16,16,16,16,16,31),
    "N": (17,25,25,21,19,19,17), "S": (15,16,16,14,1,1,30), "T": (31,4,4,4,4,4,4),
    "U": (17,17,17,17,17,17,14), "W": (17,17,17,21,21,21,10), " ": (0,)*7,
}


def text(image, phrase, x, y, scale=1):
    d = ImageDraw.Draw(image)
    for letter in phrase:
        for j, bits in enumerate(FONT[letter]):
            for i in range(5):
                if bits & (16 >> i):
                    u, v = x + i*scale, y + j*scale
                    d.rectangle((u, v, u+scale-1, v+scale-1), "#fff4d8")
        x += scale*6


def backdrop():
    image = Image.new("RGB", (240, 160), "#201f47")
    d = ImageDraw.Draw(image)
    for y, color in ((20,"#3a3679"), (30,"#544990"), (39,"#77569d"), (50,"#a9629a"),
                     (61,"#c97590"), (70,"#e88986"), (81,"#ffab84"), (93,"#ffd38f")):
        d.rectangle((0,y,239,130), color)
    d.ellipse((166,53,204,91), "#ffeaad")
    for x, y in ((7,41),(63,29),(118,37),(130,51),(218,28),(91,54),(36,33),(157,31)):
        d.line((x-1,y,x+1,y),"#fff1c5")
        d.line((x,y-1,x,y+1),"#fff1c5")
    for x, y, color in ((110,63,"#f99b93"), (3,57,"#e79098"), (186,75,"#ffbd92")):
        d.line((x,y,x+47,y), color, 2)
        d.line((x+15,y-4,x+39,y-4), color, 2)
    for y, color, peaks in (
            (115, "#a55679", [(0,84),(25,96),(49,79),(71,97),(112,80),(159,103),(216,84),(239,92)]),
            (129, "#653e75", [(0,92),(36,103),(84,92),(116,112),(141,105),(191,113),(239,91)]),
            (150, "#363165", [(0,110),(29,117),(52,109),(99,125),(177,119),(206,125),(239,104)])):
        d.polygon(peaks+[(239,y),(0,y)], color)
    for x, y in ((0,122),(20,134),(68,130),(189,130),(230,122)):
        for dx, dy, r in ((0,1,12),(12,1,7),(20,3,8),(-11,0,6)):
            d.ellipse((x+dx-r,y+dy-r,x+dx+r,y+dy+r), "#25234e")
    for x in range(0, 240, 13):
        d.line((x, 149, x+7,149), "#474278")
    for y in (45,79,113):
        for x in range(9,236,8):
            d.line((x,y,x+2,y), "#ffd7ad")
    text(image, "LINTAS AWAN", 11, 7)
    for x in range(162, 228, 11):
        d.rectangle((x, 8, x+5, 13), outline="#8883b8")
    return image


def sprites():
    plane = Image.new("RGB",(34,24))
    d = ImageDraw.Draw(plane)
    d.polygon([(10,12),(15,5),(21,5),(26,12)], "#28204c")
    d.polygon([(13,11),(16,6),(20,6),(23,11)], "#66dbdf")
    d.rectangle((17,6,19,8),"#fffbe2")
    d.line((31,5,31,18), "#fff4d8", 2)
    d.polygon([(1,5),(6,5),(11,10),(27,10),(31,12),(29,16),(22,18),(7,15),(3,12)], "#30224d")
    d.polygon([(2,6),(5,6),(10,11),(27,11),(29,12),(28,15),(20,16),(7,14)], "#ff493b")
    d.line((7,12,26,12), "#fff9dd", 2)
    d.polygon([(11,14),(22,14),(13,21),(5,21)], "#30224d")
    d.polygon([(12,14),(20,14),(12,20),(7,20)], "#ffb52e")
    d.line((4,8,6,8),"#fffbe2")
    d.rectangle((29,11,33,13), "#ffcb48")
    result = {"plane": plane}
    for name, rim, bright in (("ring", "#60deeb","#e4fff9"),("gold", "#ffb51e","#fffdd3")):
        im = Image.new("RGB", (16,21))
        d = ImageDraw.Draw(im)
        d.ellipse((1,0,14,20), outline="#532c5c", width=4)
        d.ellipse((2,1,13,19), outline=rim, width=2)
        d.arc((2,1,13,19), 190, 285, bright, 2)
        if name == "gold":
            d.polygon([(6,7),(10,10),(6,13)], bright)
        result[name] = im
    result["token"] = Image.new("RGB",(6,6),"#ffca45")
    result["banner"] = Image.new("RGB",(64,18),"#201f47")
    text(result["banner"], "LULUS", 3,2,2)
    return result


def covers(color, advance):
    """Use the same art for the two shelf thumbnails."""
    image = Image.new("RGB",(100,50),"#103858")
    d = ImageDraw.Draw(image)
    for x,y in ((8,17),(15,23),(23,10),(70,17),(79,14),(56,36),(88,6),(46,8)):
        d.ellipse((x,y,x+2,y+2),outline="#3b9fb9")
    d.polygon([(0,35),(24,42),(65,44),(99,37),(99,49),(0,49)],"#185473")
    for art, colors, x, y, scale in (
        (CORAL, ("#084050","#10b898","#90f098"), 1,29,1),
        (CORAL, ("#205070","#f88868","#ffe088"), 85,31,1),
        (SUB, ("#f09830","#fff8a8","#202848"), 18,0,3),
        (PEARL, ("#f06090","#ffb0b0","#fff8e0"), 61,10,2),
    ):
        for j, row in enumerate(art.split()):
            for i, value in enumerate(row):
                if value != "0":
                    u, v = x+i*scale, y+j*scale
                    d.rectangle((u,v,u+scale-1,v+scale-1), colors[int(value)-1])
    image.resize((600,300), Image.Resampling.NEAREST).save(color)
    image = backdrop().crop((0,20,240,140))
    for sprite, at, size in (("plane",(48,16),(102,72)),("gold",(170,29),(40,56))):
        part = sprites()[sprite].resize(size, Image.Resampling.NEAREST)
        image.paste(part, at, part.convert("L").point(lambda v: 255 if v else 0))
    image.resize((720,360), Image.Resampling.NEAREST).save(advance)


def bitmap(image):
    pixels = image.get_flattened_data() if hasattr(image, "get_flattened_data") else image.getdata()
    return b"".join(pack("<H", (r>>3) | ((g>>3)<<5) | ((b>>3)<<10)) for r,g,b in pixels)


def gba():
    assembler = shutil.which("arm-none-eabi-as")
    linker = shutil.which("arm-none-eabi-ld")
    objcopy = shutil.which("arm-none-eabi-objcopy")
    if not assembler or not linker or not objcopy:
        raise SystemExit("Install binutils-arm-none-eabi to build the GBA demo.")
    with TemporaryDirectory() as tmp:
        path = Path(tmp)
        (path/"sky.bin").write_bytes(bitmap(backdrop()))
        for name, image in sprites().items():
            (path/(name+".bin")).write_bytes(pack("<HH",*image.size) + bitmap(image))
        subprocess.run([assembler, "-mcpu=arm7tdmi", "-o", "flight.o",
                        Path(__file__).resolve().with_suffix(".s")], cwd=tmp, check=True)
        subprocess.run([linker, "-Ttext=0x08000000", "-o", "flight.elf",
                        "flight.o"], cwd=tmp, check=True)
        subprocess.run([objcopy, "-O", "binary", "-j", ".text", "flight.elf", "flight.gba"],
                       cwd=tmp, check=True)
        rom = bytearray((path/"flight.gba").read_bytes())
    rom[0xbd] = (-sum(rom[0xa0:0xbd]) - 25) & 255
    return bytes(rom).ljust(128*1024, b"\xff")
