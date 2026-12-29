# SolZ · Sun Circuit

SolZ is an independent experiment in playable offline ZIM archives. Phase 0 packages **Sun Circuit**, an original three-level puzzle, using the Luna writer from [ZIMS](https://github.com/tukangcode/ZIMS/tree/7b79f393cd9835fae56d73765b0b0ea5fd6b6c55). The game runs in a browser. Kiwix Serve only needs the ZIM.

## Mainkan secara offline

1. Unduh paket dari [GitHub Actions](https://github.com/tukangcode/SolZ/actions/workflows/phase0.yml) dan ekstrak ZIP. Biarkan nama `solz-phase0.zim` tetap sama.
2. Dari folder hasil ekstraksi, jalankan `kiwix-serve --address=127.0.0.1 --port=8080 solz-phase0.zim`. Gunakan [Kiwix Tools](https://kiwix.org/en/applications/) yang terpasang di komputer.
3. Buka [Sun Circuit](http://127.0.0.1:8080/content/solz-phase0/) di browser modern atau pilih SolZ di katalog Kiwix. Koneksi internet sudah bisa dimatikan.
4. Nyalakan sembilan matahari. Satu ketukan membalik petak beserta tetangga atas, bawah, kiri, dan kanan. Gunakan **Petunjuk** bila perlu. Keyboard juga bisa dipakai dengan Tab dan Enter.

Progres dan rekor tersimpan di profil browser sesuai alamat server dan port. Gunakan kembali alamat yang sama. Menghapus data situs juga menghapus progres. Indikator audio baru aktif setelah interaksi pertama.

## What Phase 0 checks

| Capability | Evidence |
| --- | --- |
| Luna packaging | Verify the checksum, landing page, MIME types and bytes of all five assets before publishing. |
| JavaScript and input | Play three solvable boards with keyboard, pointer and simulated touch. |
| WebAssembly | Load a tiny XOR function using streaming compilation and serve it as `application/wasm`. A JS fallback keeps the game playable but fails the WASM check. |
| Web Worker | Find a shortest solution in a separate worker and highlight one move at a time. |
| Web Audio | Start a short synthesized effect on user input and observe completion. This does not verify speaker output. |
| Storage | Reload an unfinished board from localStorage and recover best scores from IndexedDB. The ZIM stays unchanged. |

CI runs the same ZIM tests on Kiwix Serve 3.8.2 and 4.0.0. It exercises the direct content URL and the Kiwix viewer iframe, blocks external browser requests and checks the ZIM digest after play. Each successful job provides an archive, checksum and screenshots.

## Reproduce from source

Use Python 3.12 and a trusted checkout of ZIMS alongside SolZ. Setup requires network access. Once dependencies are installed, the build and game use local files.

```sh
git clone https://github.com/tukangcode/ZIMS.git ../ZIMS-solz
git -C ../ZIMS-solz checkout --detach 7b79f393cd9835fae56d73765b0b0ea5fd6b6c55
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python build.py --zims ../ZIMS-solz
```

Run the integration tests with `kiwix-serve` on PATH.

```sh
python -m pip install playwright
python -m playwright install chromium
python tests/smoke.py
```

Use `--chrome /path/to/chrome` or `--kiwix /path/to/kiwix-serve` to select local binaries. The builder imports Luna from the given checkout and extends its MIME map only for the duration of the build. It copies a fixed set of assets and generates the WASM module in a temporary directory.

## Limits

This is a compatibility probe for a trusted, self-contained game. No general game importer, emulators, ROMs or BIOS files are bundled. A dedicated origin is recommended because browser storage is shared across pages of the same origin. Native Kiwix apps, physical phones, large assets, WASM threads, Unity WebGL and emulator compatibility need separate tests.
