import json
from pathlib import Path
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
