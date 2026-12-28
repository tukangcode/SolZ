from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile, ZipInfo
import os

from libzim.reader import Archive

ROOT = Path(__file__).resolve().parents[1]
ZIMS = Path(os.environ.get("SOLZ_ZIMS", ROOT.parent / "ZIMS")).resolve()


class Pack(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.game = self.root / "Game"
        self.game.mkdir()
        self.page = self.game / "index.html"
        self.page.write_text("<title>Sample</title>")
        self.zip = self.root / "source.zip"
        self.output = self.root / "test.zim"

    def cli(self, *args, fail=False):
        r = subprocess.run([sys.executable, ROOT / "solz.py", *args],
                           capture_output=True, encoding="utf8", timeout=45)
        self.assertEqual(r.returncode, int(fail), r.stderr + r.stdout)
        if fail:
            self.assertNotIn("Traceback", r.stderr)
        return r.stderr + r.stdout

    def pack(self, *args, **kwargs):
        return self.cli("pack", self.game, *args, "--zims", ZIMS, "-o", self.output, **kwargs)

    def test_multiple_inputs_with_escaped_names(self):
        (self.game / "bytes.bin").write_bytes(bytes(range(256)) * 5000)
        self.page.write_text('<title>&lt;Example&gt;</title>')
        with ZipFile(self.zip, "w") as z:
            z.writestr("Export/solz.json", json.dumps({"title": "X <b>", "entry": "遊 戲.htm"}))
            z.writestr("Export/遊 戲.htm", 'hello')
        original = self.zip.read_bytes()
        self.pack(self.zip, "--strict")
        a = Archive(str(self.output))
        self.assertTrue(a.check())
        def read(name):
            return bytes(a.get_entry_by_path(name).get_item().content)
        page = read("index.html").decode()
        self.assertIn("X &lt;b&gt;", page)
        self.assertIn("&lt;Example&gt;", page)
        self.assertIn("games/g002/%E9%81%8A%20%E6%88%B2.htm", page)
        self.assertEqual(read("games/g002/遊 戲.htm"), b"hello")
        self.assertEqual(len(json.loads(read("manifest.json"))["games"]), 2)
        self.assertEqual(original, self.zip.read_bytes())
        self.assertEqual((self.game / "bytes.bin").read_bytes(), read("games/g001/bytes.bin"))
        del a

    def test_flash_validation(self):
        movie = self.root / "bad.swf"
        for payload in (b"truncated", b"HTML" + bytes(80), b"FWS" + bytes([7, 255, 0, 0, 0]) + bytes(10)):
            movie.write_bytes(payload)
            self.assertIn("SWF header", self.cli("check", movie, fail=True))
        with ZipFile(self.zip, "w") as z:
            z.writestr("one.swf", b"one")
            z.writestr("two.swf", b"two")
        self.assertIn("Multiple SWFs", self.cli("check", self.zip, fail=True))

    @unittest.skipUnless((ROOT / "node_modules/@ruffle-rs/ruffle").is_dir(), "Run npm ci first")
    def test_mixed_flash_collection(self):
        sys.path.insert(0, str(ROOT))
        from examples.orbit import game
        swf = game()
        raw = self.root / "Planets & Stars.SWF"
        raw.write_bytes(swf)
        with ZipFile(self.zip, "w") as z:
            z.writestr("wrapped/solz.json", '{"entry":"sub/game.swf","title":"A & B"}')
            z.writestr("wrapped/sub/game.swf", swf)
            z.writestr("wrapped/sub/extra.swf", swf)
        self.pack(raw, self.zip, "--strict")
        self.assertEqual(raw.read_bytes(), swf)
        a = Archive(str(self.output))
        def item(path):
            return a.get_entry_by_path(path).get_item()
        def read(path):
            return bytes(item(path).content)
        games = json.loads(read("manifest.json"))["games"]
        self.assertEqual([g["kind"] for g in games], ["html5", "flash", "flash"])
        self.assertIn(b"Planets%20%26%20Stars.SWF", read(games[1]["entry"]))
        self.assertIn(b"sub/game.swf", read(games[2]["entry"]))
        self.assertIn(b"A &amp; B", read(games[2]["entry"]))
        self.assertEqual(read("games/g003/sub/game.swf"), swf)
        self.assertEqual(item("games/g003/sub/game.swf").mimetype, "application/x-shockwave-flash")
        self.assertTrue(item("ruffle/ruffle.js").size)
        self.assertFalse(a.has_entry_by_path("games/g002/ruffle/ruffle.js"))
        self.assertIn(b"Ruffle", read("ruffle/LICENSE_MIT.txt"))
        del a

    def test_cartridge_validation(self):
        sys.path.insert(0, str(ROOT))
        from examples.cartridges import gb, nes
        raw = self.root / "sample.NES"
        raw.write_bytes(b"broken")
        self.assertIn("iNES", self.cli("check", raw, fail=True))
        raw.write_bytes(nes()[:-1])
        self.assertIn("size mismatch", self.cli("check", raw, fail=True))
        dmg = self.root / "test.gb"
        corrupted = bytearray(gb())
        corrupted[0x134] ^= 1
        dmg.write_bytes(corrupted)
        self.assertIn("checksum", self.cli("check", dmg, fail=True))
        with ZipFile(self.zip, "w") as z:
            z.writestr("cartridges/test.nes", nes())
            z.writestr("cartridges/test.gb", gb())
        self.assertIn("Multiple launchers", self.cli("check", self.zip, fail=True))

    def test_ps1_rejects_invalid_images_and_unsafe_tracks(self):
        for ext, data in [("chd", b"MComprHD"), ("iso", bytes(2048)),
                          ("exe", b"PS-X EXE" + bytes(2040)), ("ps1", b"")]:
            path = self.root / ("bad." + ext)
            path.write_bytes(data)
            self.cli("check", path, fail=True)
        path = self.game / "disc.cue"
        (self.root / "private.bin").write_bytes(bytes(2352))
        for filename in ("../private.bin", r"..\private.bin", "/private.bin",
                         "C:outside.bin", "track.exe", "absent.bin", ".hidden.bin"):
            path.write_text(f'FILE "{filename}" BINARY\n TRACK 01 MODE2/2352\n INDEX 01 00:00:00\n')
            self.cli("check", path, fail=True)
        path.write_text('FILE "track.bin" BINARY\n TRACK 01 MODE2/2352\n INDEX 01 00:00:00\n')
        track = self.game / "track.bin"
        track.write_bytes(bytes(2352))
        self.assertIn("ISO 9660", self.cli("check", path, fail=True))
        if os.name != "nt":
            track.unlink()
            track.symlink_to(self.root / "private.bin")
            self.assertIn("unsafe", self.cli("check", path, fail=True))

    @unittest.skipUnless((ROOT / "node_modules/.solz").is_dir(), "Run python retro_pack.py first")
    def test_ps1_disc_and_exe(self):
        sys.path.insert(0, str(ROOT))
        from examples.ps1 import disc, raw_track
        from struct import pack_into
        exe = bytearray(4096)
        exe[:8] = b"PS-X EXE"
        pack_into("<IIII", exe, 16, 0x80010000, 0, 0x80010000, 2048)
        program = self.root / "demo.EXE"
        program.write_bytes(exe)
        iso = self.root / "game.iso"
        iso.write_bytes(disc(exe))
        cue = self.game / "my disc.cue"
        cue.write_text('FILE "Track A.bin" BINARY\n TRACK 01 MODE2/2352\n INDEX 01 00:00:00\n'
                       'FILE "sound.bin" BINARY\n TRACK 02 AUDIO\n INDEX 01 00:00:00\n')
        data = raw_track(iso.read_bytes())
        track = self.game / "Track A.bin"
        track.write_bytes(data)
        (self.game / "sound.bin").write_bytes(bytes(2352))
        (self.game / "unused.bin").write_bytes(b"not part of this game")
        with ZipFile(self.zip, "w") as z:
            z.writestr("disc/solz.json", '{"entry":"my disc.cue"}')
            for p in self.game.glob("*"):
                if p != self.page:
                    z.write(p, "disc/" + p.name)
            z.writestr("disc/some.exe", exe)
        self.cli("pack", cue, self.zip, iso, program, "--zims", ZIMS, "-o", self.output)
        a = Archive(str(self.output))

        def read(path):
            return bytes(a.get_entry_by_path(path).get_item().content)

        manifest = json.loads(read("manifest.json"))
        self.assertEqual(manifest["format"], "solz-5")
        self.assertEqual([g["kind"] for g in manifest["games"]], ["ps1"] * 4)
        for folder in ["games/g001/", "games/g002/"]:
            self.assertIn(b'FILE "track01.bin"', read(folder + "game.cue"))
            self.assertEqual(read(folder + "track01.bin"), data)
            self.assertEqual(read(folder + "track02.bin"), bytes(2352))
            self.assertFalse(a.has_entry_by_path(folder + "unused.bin"))
            self.assertFalse(a.has_entry_by_path(folder + "some.exe"))
        self.assertEqual(read("games/g003/game.iso"), iso.read_bytes())
        self.assertEqual(read("games/g004/game.exe"), exe)
        self.assertTrue(read("retro/cores/pcsx_rearmed-legacy-wasm.data"))
        self.assertTrue(read("retro/fflate.js"))
        self.assertFalse(a.has_entry_by_path("retro/cores/mgba-legacy-wasm.data"))
        self.assertEqual(track.read_bytes(), data)
        self.assertIn("Track A.bin", cue.read_text())

    def test_mgba_validation(self):
        sys.path.insert(0, str(ROOT))
        from examples.lagoon import gbc
        color = self.root / "Reef.GBC"
        raw = bytearray(gbc())
        color.write_bytes(raw)
        self.cli("check", color, "--strict")
        raw[0x143] = 0x80  # Also accept dual-mode cartridges with a .gbc extension.
        raw[0x14d] = (-sum(raw[0x134:0x14d]) - 25) & 255
        color.write_bytes(raw)
        self.cli("check", color, "--strict")
        for offset, error in [(0x104, "signature"), (0x143, "Color"), (0x14d, "checksum")]:
            broken = raw.copy()
            broken[offset] ^= 1
            color.write_bytes(broken)
            self.assertIn(error, self.cli("check", color, fail=True))
        color.write_bytes(raw[:-1])
        self.assertIn("size mismatch", self.cli("check", color, fail=True))
        advance = self.root / "Sky.GBA"
        for bad in (raw, bytes(0xc0), b"short"):
            advance.write_bytes(bad)
            self.assertIn("Advance", self.cli("check", advance, fail=True))
        header = bytearray(512)
        header[3], header[0xb2] = 0xea, 0x96
        advance.write_bytes(header)
        self.assertIn("checksum", self.cli("check", advance, fail=True))
        header[0xbd] = (-sum(header[0xa0:0xbd]) - 25) & 255
        advance.write_bytes(header)
        self.cli("check", advance, "--strict")

    @unittest.skipUnless((ROOT / "node_modules/.solz").is_dir() and shutil.which("arm-none-eabi-as"),
                         "Install the pinned cores and binutils-arm-none-eabi for this test")
    def test_shared_mgba_core(self):
        sys.path.insert(0, str(ROOT))
        from examples.flight import gba
        from examples.lagoon import gbc
        a, c = gba(), gbc()
        raw = self.root / "Plane.GBA"
        raw.write_bytes(a)
        with ZipFile(self.zip, "w") as z:
            z.writestr("demo/solz.json", '{"title":"Diver","entry":"color.GBC"}')
            z.writestr("demo/color.GBC", c)
            z.writestr("demo/unused.gba", a)
        self.pack(self.zip, raw, "--strict")
        archive = Archive(str(self.output))

        def read(path):
            return bytes(archive.get_entry_by_path(path).get_item().content)

        manifest = json.loads(read("manifest.json"))
        self.assertEqual([g["kind"] for g in manifest["games"]], ["html5", "gbc", "gba"])
        for folder, suffix, data in [("g002", "gbc", c), ("g003", "gba", a)]:
            self.assertEqual(read(f"games/{folder}/game.{suffix}"), data)
            html = read(f"games/{folder}/index.html")
            self.assertIn(b'data-core="mgba"', html)
            self.assertIn(f'data-digest="{sha256(data).hexdigest()}"'.encode(), html)
            self.assertFalse(archive.has_entry_by_path(f"games/{folder}/retro/cores/mgba-legacy-wasm.data"))
        self.assertTrue(read("retro/cores/mgba-legacy-wasm.data"))
        self.assertIn(b"Mozilla Public License", read("retro/MPL-2.0.txt"))
        self.assertEqual(raw.read_bytes(), a)
        for core in ("fceumm", "gambatte", "mgba-thread"):
            self.assertFalse(archive.has_entry_by_path(f"retro/cores/{core}-legacy-wasm.data"))

    @unittest.skipUnless((ROOT / "node_modules/.solz").is_dir(), "Run python retro_pack.py first")
    def test_cartridge_collection(self):
        sys.path.insert(0, str(ROOT))
        from examples.cartridges import gb, nes
        raw = self.root / "Ship.NES"
        raw.write_bytes(nes())
        with ZipFile(self.zip, "w") as z:
            z.writestr("folder/solz.json", '{"title":"<Ship>","entry":"games/title.nes"}')
            z.writestr("folder/games/title.nes", nes())
            z.writestr("folder/unused.gb", gb())
        self.pack(raw, self.zip, "--strict")
        a = Archive(str(self.output))

        def read(path):
            return bytes(a.get_entry_by_path(path).get_item().content)

        data = json.loads(read("manifest.json"))
        self.assertEqual(data["format"], "solz-4")
        self.assertEqual([g["kind"] for g in data["games"]], ["html5", "nes", "nes"])
        self.assertEqual(read("games/g002/game.nes"), nes())
        self.assertEqual(read("games/g003/game.nes"), nes())
        self.assertIn(b"&lt;Ship&gt;", read("games/g003/index.html"))
        # Retitling, moving and repacking a game must preserve its save identity.
        for folder in ("g002", "g003"):
            wrapper = read(f"games/{folder}/index.html")
            self.assertIn(f'data-digest="{sha256(nes()).hexdigest()}"'.encode(), wrapper)
            self.assertIn(b'data-engine="4.2.3"', wrapper)
            for script in ("saves.js", "player.js", "library.js"):
                self.assertIn(f'../../retro/{script}'.encode(), wrapper)
                self.assertEqual(read("retro/" + script), (ROOT / "retro" / script).read_bytes())
        self.assertEqual(raw.read_bytes(), nes())
        self.assertTrue(a.has_entry_by_path("retro/cores/fceumm-legacy-wasm.data"))
        for path in ("gambatte-legacy-wasm.data", "fceumm-thread-wasm.data", "mgba-legacy-wasm.data"):
            self.assertFalse(a.has_entry_by_path("retro/cores/" + path))
        self.assertFalse(a.has_entry_by_path("games/g002/retro/src/emulator.js"))
        self.assertFalse(a.has_entry_by_path("dos/wdosbox.wasm"))
        self.assertFalse(a.has_entry_by_path("ruffle/ruffle.js"))
        del a

    def test_dos_validation(self):
        bundle = self.root / "test.jsdos"
        for name in ("../bad", "C:/bad", "sub/../file", "a\\b"):
            with ZipFile(bundle, "w") as z:
                z.writestr(".jsdos/dosbox.conf", "[autoexec]")
                z.writestr(name, "x")
            self.assertIn("Unsupported DOS", self.cli("check", bundle, fail=True))
        with ZipFile(bundle, "w") as z:
            z.writestr("demo.com", b"abc")
        self.assertIn("dosbox.conf", self.cli("check", bundle, fail=True))
        exe = self.root / "bad.exe"
        exe.write_bytes(b"MZ" + bytes(58) + bytes([64, 0, 0, 0]) + b"PE")
        self.assertIn("real-mode", self.cli("check", exe, fail=True))
        com = self.root / "bad&cmd.com"
        com.write_bytes(b"abc")
        self.assertIn("8.3", self.cli("check", com, fail=True))

    @unittest.skipUnless((ROOT / "node_modules/emulators").is_dir(), "Run npm ci first")
    def test_dos_pack(self):
        raw = self.root / "TEST.COM"
        raw.write_bytes(bytes.fromhex("b8004ccd21"))
        bundle = self.root / "Example.jsdos"
        with ZipFile(bundle, "w") as z:
            z.writestr(".jsdos/dosbox.conf", "[autoexec]\nmount c .\nc:\ntest.com\n")
            z.writestr("TEST.COM", raw.read_bytes())
        original = bundle.read_bytes()
        with ZipFile(self.zip, "w") as z:
            z.writestr("solz.json", '{"entry":"BIN/START.BAT"}')
            z.writestr("BIN/START.BAT", "test.com")
            z.writestr("BIN/TEST.COM", raw.read_bytes())
        self.pack(raw, bundle, self.zip, "--strict")
        a = Archive(str(self.output))
        self.assertTrue(a.check())

        def read(path):
            return bytes(a.get_entry_by_path(path).get_item().content)

        manifest = json.loads(read("manifest.json"))
        self.assertEqual(manifest["format"], "solz-3")
        self.assertEqual([g["kind"] for g in manifest["games"]], ["html5", "dos", "dos", "dos"])
        with ZipFile(BytesIO(read("games/g002/game.jsdos"))) as z:
            self.assertEqual(z.read("TEST.COM"), raw.read_bytes())
            self.assertIn(b"TEST.COM", z.read(".jsdos/dosbox.conf"))
        self.assertEqual(read("games/g003/game.jsdos"), original)
        with ZipFile(BytesIO(read("games/g004/game.jsdos"))) as z:
            self.assertIn(b"cd BIN\nSTART.BAT", z.read(".jsdos/dosbox.conf"))
        self.assertTrue(read("dos/wdosbox.wasm").startswith(b"\0asm"))
        self.assertIn(b"GNU GENERAL PUBLIC LICENSE", read("dos/LICENSE.txt"))
        self.assertFalse(a.has_entry_by_path("games/g002/dos/wdosbox.wasm"))
        self.assertFalse(a.has_entry_by_path("ruffle/ruffle.js"))
        del a

    def test_offline_audit(self):
        self.page.write_text('<img src="logo.png?x"><script src="https://cdn.invalid/a.js"></script>')
        (self.game / "style.css").write_text('body{background:url(/images/a.png)}')
        self.assertIn("missing asset", self.cli("check", self.game))
        self.assertIn("3 warning", self.cli("check", self.game, "--strict", fail=True))

    def test_safe_output(self):
        self.output.write_bytes(b"previous")
        self.assertIn("exists", self.pack(fail=True))
        self.assertIn("outside", self.cli("pack", self.game, "-o", self.game / "test.zim", fail=True))
        self.page.unlink()
        (self.game / "sprite.png").write_bytes(b"png")
        self.assertIn("Missing HTML", self.pack("--force", fail=True))
        self.assertEqual(self.output.read_bytes(), b"previous")
        self.assertFalse(list(self.root.glob("solz-*")))

    def test_zip_rejections(self):
        for path in ("../escape", "/bad", "D:/evil", "a\\b", ".env", "NUL.txt"):
            with self.subTest(path=path), ZipFile(self.zip, "w") as z:
                z.writestr(path, "data")
            self.assertIn("Unsafe", self.cli("check", self.zip, fail=True))
        self.assertFalse((self.root / "escape").exists())
        with ZipFile(self.zip, "w") as z:
            z.writestr("index.html", "first")
            z.writestr("INDEX.HTML", "second")
        self.assertIn("Duplicate", self.cli("check", self.zip, fail=True))
        with ZipFile(self.zip, "w") as z:
            item = ZipInfo("index.html")
            item.external_attr = 0o120777 << 16
            z.writestr(item, "../secret")
        self.assertIn("Unsupported", self.cli("check", self.zip, fail=True))

    def test_metadata_and_luna_exclusions(self):
        config = self.game / "solz.json"
        config.write_text('{"entry":"../outside.html"}')
        self.assertIn("Unsafe", self.cli("check", self.game, fail=True))
        self.assertTrue(config.exists())
        config.write_text('{"cover":"absent.png"}')
        self.assertIn("Invalid cover", self.cli("check", self.game, fail=True))
        config.unlink()
        (self.game / "_runtime.js").write_text("void 0")
        self.assertIn("omit", self.cli("check", self.game, fail=True))

    def test_folder_link(self):
        try:
            (self.game / "link.html").symlink_to(self.page)
        except OSError:
            self.skipTest("symlinks unavailable")
        self.assertIn("Links", self.cli("check", self.game, fail=True))


if __name__ == "__main__":
    unittest.main()
