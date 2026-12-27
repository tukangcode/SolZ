# SolZ · HTML5 Game Packager

SolZ turns one or more **trusted, self-contained HTML5 exports** into a playable offline ZIM. The searchable Indonesian catalog links to each game's own HTML entry point. Each game has its own path under `games/`. The packager uses [Luna from ZIMS](https://github.com/tukangcode/ZIMS/tree/7b79f393cd9835fae56d73765b0b0ea5fd6b6c55) without changing that checkout.

## Mainkan demo

Unduh paket dari [GitHub Actions](https://github.com/tukangcode/SolZ/actions/workflows/phase0.yml), ekstrak ZIP dan gunakan **solz-phase1.zim**. Orbit Arcade berisi dua game orisinal. Sun Circuit menguji WebAssembly, audio, worker dan penyimpanan lokal. Pasang Surut memakai modul JavaScript dari ZIP dengan folder pembungkus.

Jalankan [Kiwix Serve](https://kiwix.org/en/applications/) dari folder berisi ZIM.

```sh
kiwix-serve --address=127.0.0.1 --port=8080 solz-phase1.zim
```

Buka [Orbit Arcade](http://127.0.0.1:8080/content/solz-phase1/) di browser, cari judul, lalu pilih sampul. Gunakan tombol kembali untuk kembali ke koleksi. Tidak perlu internet saat bermain. Simpanan game bergantung pada profil browser, alamat server dan port. File ZIM tidak diubah.

## Package your games

Use Python 3.12. Run these commands from the SolZ checkout. Setup needs a connection. The packager does not download or execute game code.

```sh
git clone https://github.com/tukangcode/ZIMS.git ../ZIMS-solz
git -C ../ZIMS-solz checkout --detach 7b79f393cd9835fae56d73765b0b0ea5fd6b6c55
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python solz.py check examples/tide --strict
python solz.py pack examples/tide --zims ../ZIMS-solz -o dist/tide.zim
python examples/demo.py --zims ../ZIMS-solz
```

On Windows activate with `.venv\Scripts\activate.bat` in CMD. An existing trusted ZIMS checkout can be supplied using `--zims`. The default is `../ZIMS`. The standalone `check` command uses only the Python standard library.

For a collection, give one folder or ZIP per game in catalog order. Use a clean export directory because **all its files** except the root configuration are packaged. Use only content you have permission to distribute.

```sh
python solz.py check "My Game" Another.zip --strict
python solz.py pack "My Game" Another.zip --title "My Arcade" --zims ../ZIMS-solz -o arcade.zim
```

Each export needs an `index.html` or an optional UTF-8 `solz.json` in its root. One or more enclosing folders are unwrapped when they are the sole entry. Keep the config alongside the outermost files of the export. Use forward slashes for paths. Example from [Pasang Surut](examples/tide/solz.json)

```json
{
  "title": "Pasang Surut",
  "description": "Cocokkan empat pasang simbol laut.",
  "entry": "play/start.html",
  "cover": "cover.svg"
}
```

The title falls back to the HTML title, then the source name. Without cover art the catalog generates a numbered tile. The archive includes a `manifest.json` inventory with title, entry path, optional cover, description, file count and byte size per game.

### Checks and limits

- `check` stages temporary copies, validates input paths and checks common relative HTML, CSS and literal JavaScript references. `--strict` rejects warnings about missing assets, external or root-relative paths and text files over 4 MiB skipped by the scanner. It is a heuristic. Dynamic loads, inline styles and scripts, base URLs and server APIs still need browser testing. SolZ never rewrites dependencies.
- Keep the output outside source folders. Budget space for expanded exports and the full new ZIM. The default refuses to overwrite an existing archive. `--force` replaces it after verifying its checksum, landing page, MIME types, sizes and content in 1 MiB chunks. The demo command regenerates its own fixed output.
- Limits per game are 20,000 files and 2 GiB uncompressed. Links, encrypted ZIPs, hidden files, nonportable paths and case-insensitive file collisions are rejected. The pinned Luna writer skips names starting with `_`, folders named `raw`, and files ending in `.sqlite`, `.db` or `.tmp`. SolZ rejects those exports instead of silently dropping assets.
- Run only trusted games. Kiwix serves scripts under a shared browser origin. Path separation prevents filename clashes but does not isolate scripts or browser storage. Use distinct storage keys and a dedicated browser profile. A game can still make network requests if allowed by the browser.
- This phase covers static web builds. It does not convert native executables, emulate consoles, supply game servers or configure special headers for threaded WASM and compressed Unity builds.

## Verification

With Kiwix Serve on PATH, run the following to repeat the automated checks.

```sh
SOLZ_ZIMS=../ZIMS-solz python tests/test_pack.py -v
python -m pip install playwright
python -m playwright install chromium
python tests/smoke.py --collection
```

The [workflow](.github/workflows/phase0.yml) checks both the [Phase 0 probe](PHASE0.md) and Phase 1 on Kiwix Serve 3.8.2 and 4.0.0. It tests the direct content URL, viewer navigation, desktop and simulated touch, search, both games, saved progress and an unchanged archive digest. External browser requests are blocked and fail the test. An intermittent Kiwix toolbar scroll read between iframe loads is logged separately. Native Kiwix apps and physical mobile hardware need separate validation.
