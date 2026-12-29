# SolZ · PS1, NES, Game Boy, GBC, GBA, DOS, Flash & HTML5

## SolZ v1.0.0 · Stable

[Unduh rilis stabil dan checksum](https://github.com/tukangcode/SolZ/releases/tag/v1.0.0) · [Catatan rilis](release/NOTES.md) · [Panduan singkat](release/QUICKSTART.txt)

SolZ mengemas game tepercaya menjadi ZIM offline untuk Kiwix. Nomor fase di bawah menunjukkan urutan pengembangan. Rilis pertama ini mencakup fitur hingga Phase 5.1.

| Untuk | Unduh | Cara mulai |
| --- | --- | --- |
| Android dan pembaca Kiwix | [Demo PS1](https://github.com/tukangcode/SolZ/releases/download/v1.0.0/solz-phase5-1.zim) atau [demo NES dan Game Boy](https://github.com/tukangcode/SolZ/releases/download/v1.0.0/solz-phase4-2.zim) | Buka berkas ZIM di Kiwix dan pilih game. |
| Windows x64 | [CLI Windows](https://github.com/tukangcode/SolZ/releases/download/v1.0.0/SolZ-v1.0.0-windows-x64.zip) | Ekstrak semua, buka PowerShell di folder SolZ dan jalankan `.\solz.exe pack .\example -o .\koleksi.zim`. |
| Linux x64 | [CLI Linux](https://github.com/tukangcode/SolZ/releases/download/v1.0.0/SolZ-v1.0.0-linux-x64.tar.gz) | Ekstrak semua, buka terminal di folder SolZ dan jalankan `./solz pack ./example -o ./koleksi.zim`. |

Program CLI menyertakan Python, Luna, libzim, dan runtime game. Biarkan folder `_internal` di samping program. Gunakan `--version` untuk mengecek versi dan `pack --help` untuk melihat opsi. Contoh `python solz.py` dan `--zims` di bawah ditujukan bagi pengguna kode sumber. Ganti `python solz.py` dengan program CLI dan hilangkan `--zims` beserta lokasinya jika memakai paket rilis.

## Phase 5.1 · PS1, memory card dan disc besar

[Unduh solz-phase5-1.zim](https://raw.githubusercontent.com/tukangcode/SolZ/downloads/solz-phase5-1.zim) · [SHA-256](https://raw.githubusercontent.com/tukangcode/SolZ/downloads/solz-phase5-1.zim.sha256) · [Demo 5.0](https://raw.githubusercontent.com/tukangcode/SolZ/downloads/solz-phase5.zim) · [Kode game](examples/neon.c) · [Pembuat CD](examples/ps1.py)

Buka **Orbit Arcade 5.1 → Puncak Neon · ISO 64 MiB → Mainkan** di Kiwix. PCSX ReARMed menjalankan program MIPS dari disc virtual. Gambar, gerakan, efek suara dan akses kartu berasal dari program PS1. Mainkan langsung dengan BIOS internal. Sun Circuit dan Pasang Surut ikut disertakan sebagai pembanding HTML5.

- Lewati tiap petak paling banyak sekali. Nyalakan keempat sudut dengan **×**. Tekan **○** untuk membatalkan langkah terakhir atau **Start** untuk mengulang.
- Papan berbentuk belah ketupat. Panah atas mengarah serong kanan atas, kanan menuju kanan bawah, bawah menuju kiri bawah dan kiri menuju kiri atas.
- Pada keyboard gunakan tombol panah, **Z / X** untuk × / ○, **A / S** untuk □ / △, **Q / E** untuk L1 / R1, **W / R** untuk L2 / R2, Shift untuk Select dan Enter untuk Start.

### Uji penyimpanan di Android

1. Nyalakan satu sudut, lalu tekan **△** untuk menulis ke memory card. Panah hijau di kanan atas berarti transfer berhasil. Silang merah berarti gagal. Demo hanya menggunakan blok pertama jika kosong atau sudah milik Puncak Neon.
2. Kembali ke koleksi lewat **← Koleksi**, buka versi yang sama, pilih **Permainan baru**, lalu tekan **□**. Lampu dan posisi robot seharusnya kembali. Tombol △ dan □ khusus untuk demo ini. Game lain menggunakan menu simpan dan muat masing-masing.
3. Buka **Simpanan → Ekspor .mcr** untuk mencadangkan seluruh kartu. Gunakan **Impor kartu** untuk mengganti kartu setelah konfirmasi. Format yang diterima berupa kartu mentah 128 KiB dengan ekstensi `.mcr`, `.mcd` atau `.srm`. SolZ memeriksa tanda pengenal dan checksum direktori. Pakai cadangan tepercaya.
4. **Lanjutkan** dan slot manual memakai snapshot emulator yang terpisah dari kartu. Versi ISO dan CHD mempunyai kartu dan snapshot terpisah. Untuk memindahkan progres ke CHD, ekspor kartu ISO, buka game CHD, impor kartu, lalu tekan □. Game demo berubah sejak 5.0 sehingga simpanan demo lama tetap milik versi lama.

Kartu dicadangkan saat jeda, saat meninggalkan game, saat halaman disembunyikan dan tiap 30 detik selama bermain. Tunggu sampai aksi simpan di dalam game selesai. Gunakan tombol kembali di dalam SolZ sebelum menutup aplikasi. Ekspor sebelum berpindah pembaca atau membersihkan data.

### Disc besar dan BIOS pribadi

- Mulai 16 MiB, SolZ memecah data disc menjadi bagian 512 KiB di ZIM. Semua trek berbagi cache 8 MiB. Ukuran ini hanya batas cache data disc. Emulator, buffer saat membaca dan WebView memakai RAM tambahan. Setiap bagian memiliki CRC32. Bagian yang seluruhnya nol hanya memerlukan header sehingga ISO uji 64 MiB muat dalam ZIM kecil.
- Demo ISO memiliki program di dekat ujung disc, melintasi dua bagian. Tes membuka game melalui Kiwix Serve, memeriksa permintaan awal dan akhir, menyelesaikan permainan serta memulihkan kartu. Ini simulasi disc besar, dengan sedikit data permainan. Kecepatan game dengan banyak akses CD atau video perlu diuji terpisah.
- Pembacaan bertahap memakai permintaan sinkron ke ZIM lokal. Beberapa pembaca bisa menolak atau tersendat. Jika gagal, muat ulang dan buka menu **PS1** sebelum bermain. Coba **Muat seluruh disc** jika RAM cukup, atau pilih **Puncak Neon · CHD**. File kecil tetap dimuat penuh.
- Opsi **BIOS pribadi** menerima satu file `.bin` 512 KiB yang Anda pilih sebelum bermain. Gunakan salinan tepercaya milik sendiri. SolZ hanya memeriksa ekstensi dan ukuran. File dibaca langsung untuk sesi tersebut dan tidak dikemas dalam ZIM. Snapshot PCSX dapat berisi data BIOS, jadi mode ini hanya menyediakan memory card. Pilih BIOS lagi pada sesi berikutnya. Jalur ini diuji dengan program boot buatan sendiri. Kompatibilitas dengan BIOS konsol asli dan game komersial belum terverifikasi.

### Mengemas game PS1 sendiri

Ikuti instalasi Python, ZIMS, npm dan `python retro_pack.py` pada bagian berikut. Gunakan hanya file tepercaya yang boleh Anda kemas. Contoh satu game per input berikut memakai nama file ilustrasi.

```sh
python solz.py check "Disc 1.cue" homebrew.exe --strict
python solz.py pack "Disc 1.cue" demo.chd --zims ../ZIMS-solz -o ps1.zim
```

| Input | Ketentuan fase ini |
| --- | --- |
| CHD | v5 mandiri, CD dengan trek pertama MODE2_RAW. Demo memakai kompresi cdzl. |
| CUE + BIN | Pilih CUE. Semua BIN harus ada di folder yang sama dengan nama persis seperti di CUE. Trek pertama MODE2/2352 dengan INDEX 01 pada 00:00:00. Trek berikutnya boleh AUDIO biner. |
| ISO | Data ISO 9660 dengan sektor 2048 byte. ISO tidak membawa trek audio terpisah. |
| EXE | Program dengan header PS-X EXE. EXE DOS tetap menggunakan jalur DOS. |

Folder atau ZIP dengan beberapa game perlu `solz.json`, misalnya `{"entry":"game.cue","title":"Demo"}`. Pemeriksaan struktur file tidak menjamin kompatibilitas. Dukungan saat ini mencakup satu CD per game dan kontrol digital. Penggantian disc dan kontrol analog belum tersedia. Belum diuji dengan trek CD audio asli atau disc besar di perangkat Android. Batas input disc 1 GiB.

Simpanan PS1 menggunakan snapshot terkompresi DEFLATE dalam `.solzsave` v2. Satu snapshot PCSX berukuran 4.25 MiB sebelum kompresi. Isi CUE yang dinormalisasi beserta ukuran dan isi semua trek menentukan identitas simpanan. Beralih dari CUE ke CHD atau mengompresi ulang CHD dapat mengubah identitas. Ekspor cadangan sebelum mengganti ZIM. Ukuran simpanan bergantung pada game dan kuota perangkat.

### Membangun demo PS1

Untuk membuat ulang Puncak Neon dari source setelah instalasi dependensi SolZ, gunakan Linux dengan GCC MIPS little-endian, GNU binutils dan chdman. Alat ini hanya diperlukan saat membangun demo. Pengujian browser juga memerlukan Playwright, Chrome dan Kiwix Serve.

```sh
sudo apt-get install gcc-mipsel-linux-gnu binutils-mipsel-linux-gnu mame-tools
python examples/demo.py --ps1 --zims ../ZIMS-solz
python tests/smoke.py --ps1 --chrome "$(command -v google-chrome)"
```

## Phase 4.2 · Game Boy Color dan Game Boy Advance

[Unduh solz-phase4-2.zim](https://raw.githubusercontent.com/tukangcode/SolZ/downloads/solz-phase4-2.zim) · [SHA-256](https://raw.githubusercontent.com/tukangcode/SolZ/downloads/solz-phase4-2.zim.sha256) · [Demo 4.1](https://raw.githubusercontent.com/tukangcode/SolZ/downloads/solz-phase4-1.zim) · [Sumber emulator](retro/SOURCES.txt)

Buka **Orbit Arcade 4.2** di Kiwix, pilih game dan ketuk **Mainkan**. Teluk Mutiara dan Lintas Awan menggunakan mGBA tanpa BIOS eksternal. Keempat kartrid buatan SolZ memiliki efek suara pendek. Saat tidak ada aksi, game memang hening. Ketuk **Tes audio** untuk mendengar bunyi uji, lalu coba aksi berikut.

| Game | Coba suara | Tujuan | Ulang |
| --- | --- | --- | --- |
| Teluk Mutiara · GBC | Ketuk kanan sekali untuk mengambil mutiara pertama | Gunakan panah untuk mencapai lima mutiara di sela karang | B atau Start |
| Lintas Awan · GBA | Ketuk A untuk melintasi cincin pertama | Atur ketinggian dengan atas/bawah atau L/R, lalu tekan A saat sejajar dengan cincin emas. B untuk mundur | Start |
| Rute Senja · NES | Dari awal, ketuk kanan tiga kali untuk mengambil bintang pertama | Kumpulkan lima bintang | Start |
| Kebun Pagi · Game Boy | Tekan A untuk membalik petak dan tetangganya | Mekarkan kesembilan bunga | B |

Keyboard memakai panah, **X** untuk A, **Z** untuk B, **Enter** untuk Start dan **Shift** untuk Select. Di GBA, **Q** dan **E** mengaktifkan L dan R. Saat menang, tulisan **LULUS** muncul di layar. Tombol speaker dan penggeser volume mengatur suara emulator. Periksa juga volume media perangkat.

### Menyimpan dan memindahkan progres

Untuk mengecek peningkatan dari versi 4.1, simpan posisi di Rute Senja atau Kebun Pagi, ekspor sebagai cadangan, lalu buka game yang sama di 4.2. Core, ROM, dan format simpanan kedua game ini tetap sama. Bila pembaca memberi alamat berbeda ke setiap ZIM, gunakan **Impor**.

1. Bergeraklah dulu, lalu ketuk **Jeda**. Buka **Simpanan** dan periksa waktu di baris **Otomatis**. Sesudah input pertama, SolZ menyimpan tiap 30 detik selama bermain, saat dijeda lewat tombol, saat kembali ke koleksi dan saat pembaca memberi tahu halaman akan ditinggalkan.
2. Untuk menyimpan posisi pilihan, ketuk **Simpan** di Slot 1, 2 atau 3. **Muat** mengembalikan posisi itu. SolZ meminta konfirmasi sebelum menimpa slot manual.
3. Tutup dan buka kembali game dalam pembaca yang sama. **Lanjutkan** memuat simpanan terbaru. **Permainan baru** memulai dari awal dan mempertahankan slot manual. Mulai bermain lagi untuk memperbarui slot otomatis.
4. Ketuk **Ekspor** di baris slot atau **Ekspor posisi kini**. Simpan file `.solzsave`. Jika pembaca memblokir unduhan, buka **Pakai teks cadangan** dan salin seluruh teks ke tempat aman.
5. Pada perangkat tujuan buka game yang sama, lalu **Simpanan → Impor**. Pilih file atau tempel teks cadangan, pilih slot, ketuk **Impor ke slot**, lalu **Muat**. Gunakan hanya cadangan tepercaya.

Simpanan konsol berada di penyimpanan lokal pembaca. ZIM tetap utuh. Nama, gambar dan urutan game boleh berubah saat ZIM dikemas ulang. Isi ROM, core dan versi emulator harus sama. Mengganti pembaca, profil, alamat atau port server dapat membuat simpanan lokal tidak terlihat. Ekspor sebelum berpindah perangkat, membersihkan data atau mengganti koleksi. Jika muncul peringatan **Hanya sesi ini**, ekspor sebelum menutup halaman. Android bisa menghentikan aplikasi tanpa memberikan waktu untuk menyimpan.

Sun Circuit dan Pasang Surut tetap tersedia untuk menguji HTML5. Demo DOS dan Flash ada di bawah. Pengujian otomatis memakai Kiwix Serve dan Chromium dengan keyboard dan simulasi sentuhan. Aplikasi Android perlu diuji terpisah. Jika ada masalah, catat judul game, versi Android dan Kiwix, hasil **Tes audio** serta pesan pada menu **Simpanan**.

Untuk membandingkan di Chrome, jalankan `kiwix-serve --address=127.0.0.1 --port=8080 solz-phase4-2.zim` pada perangkat yang sama, lalu buka [Orbit Arcade 4.2](http://127.0.0.1:8080/content/solz-phase4-2/).

### Console packaging

Follow the Python and ZIMS setup below. Install the pinned dependencies once before building. Run the cartridge setup again after each clean npm install.

```sh
npm ci --ignore-scripts --no-audit --no-fund
python retro_pack.py
python solz.py check reef.gbc flight.gba --strict
python solz.py pack reef.gbc flight.gba --zims ../ZIMS-solz -o handhelds.zim
```

Use your own filenames in the two example commands. The standalone `check` command works without downloading emulators. Use only trusted cartridges you have permission to distribute. Supply one ROM per input. For a folder or ZIP with multiple launchers, set `{"entry":"games/demo.gba","cover":"cover.png"}` in `solz.json`. SolZ includes only the selected cartridge and optional cover.

| File | Offline core | Input checks |
| --- | --- | --- |
| `.nes` | FCEUmm | iNES 1.0 and declared size |
| `.gb` | Gambatte | Monochrome-compatible Game Boy, declared size, header checksum |
| `.gbc` | mGBA | Dual-mode or Color-only flag, four-byte detection signature, declared size, header checksum |
| `.gba` | mGBA | GBA entry branch, fixed byte, header checksum, up to 32 MiB |

A dual-mode cartridge keeps its existing Gambatte saves under `.gb`. Using `.gbc` selects mGBA with separate saves. The header checks cannot guarantee compatibility with every mapper or accessory.

- The offline player uses [EmulatorJS 4.2.3](https://github.com/EmulatorJS/EmulatorJS/tree/v4.2.3) with single-threaded legacy WebGL cores. Package archives are verified against pinned SHA-256 hashes. GBC and GBA share one mGBA runtime in the ZIM. Only the selected game's core loads on launch. Updates, remote fallback, netplay and emulator menus are disabled. Re-test all four cartridges when changing versions.
- SolZ stores a full emulator snapshot for each slot in IndexedDB, with a localStorage fallback and a synchronous autosave copy on exit. When neither is available, session slots can still be exported. The key includes the SHA-256 of the exact ROM bytes, core and EmulatorJS version. Same-origin copies of one ROM share slots. Native SRAM filenames also use the digest.
- A `.solzsave` v1 file contains JSON metadata, a base64 RetroArch state and a CRC32 for accidental damage. CRC32 does not authenticate a file. Only load trusted backups. The importer checks the ROM, core, engine, size limit (2 MiB decoded), header, block layout and checksum. Other emulators' save files and different cartridge revisions are outside this format.

### Building the original cartridge demos

The [GBC cartridge](examples/lagoon.py) uses an LR35902 program. The GBA demo combines [ARM7TDMI code](examples/flight.s) with [pixel art](examples/flight.py). The [NES and GB programs](examples/cartridges.py) are unchanged from 4.1. These target emulation without a boot ROM and omit the manufacturer artwork. Hardware boot is outside this test.

Building Lintas Awan requires GNU Arm binutils (`arm-none-eabi-as`, `arm-none-eabi-ld`, `arm-none-eabi-objcopy`). On Ubuntu or Debian install `binutils-arm-none-eabi`. Packing existing ROMs needs no assembler. After the setup above, build the six-game demo and test it with Kiwix Serve and Playwright.

```sh
python examples/demo.py --retro --zims ../ZIMS-solz
python tests/smoke.py --retro
```

`python examples/demo.py --retro --dos --flash --zims ../ZIMS-solz` builds all eight examples in `dist/solz-all.zim`. The DOS example also needs GNU binutils for x86 as described below.

## Phase 3 · Coba di Android

[Unduh solz-phase3-input.zim](https://raw.githubusercontent.com/tukangcode/SolZ/downloads/solz-phase3-input.zim) · [SHA-256](https://raw.githubusercontent.com/tukangcode/SolZ/downloads/solz-phase3-input.zim.sha256) · [Kode sumber js-dos](https://github.com/js-dos/emulators/tree/v8.5.3)

1. Buka arsip di Kiwix. Coba mode pesawat. Periksa apakah tiga sampul tampil tanpa refresh.
2. Pilih **Kargo Bulan** lalu ketuk **Mainkan**. Dorong peti kuning ke berlian hijau. Pakai tombol arah di layar atau keyboard fisik, atau klik kiri maupun ketuk petak di samping rover (atas, bawah, kiri, kanan).
3. **Esc** atau klik kanan membatalkan satu langkah dalam misi saat ini. **Spasi** mengulang misi. Setelah menang, tekan **Enter** atau ketuk papan untuk bermain lagi. **Jeda** menghentikan permainan sementara. **Muat ulang** menghapus sesi DOS.
4. Jika tombol terasa tertahan, ketuk **Jeda** lalu **Lanjut** untuk melepas input tanpa mengulang misi. Kembali ke **Koleksi** dan coba **Sun Circuit** serta **Pasang Surut**. Demo Flash tetap tersedia di Phase 2.

Kargo Bulan adalah [game DOS orisinal](examples/kargo.s) yang berjalan lewat DOSBox dari js-dos. Seluruh berkas untuk bermain tersedia di ZIM. Dukungan aplikasi Android masih perlu diuji di perangkat asli. Jika layar kosong atau pemuatan gagal, catat versi Kiwix, Android dan pesan yang muncul. Pembanding di Chrome dengan Kiwix Serve pada perangkat yang sama tersedia di [Orbit Arcade](http://127.0.0.1:8080/content/solz-phase3-input/) setelah menjalankan perintah berikut.

```sh
kiwix-serve --address=127.0.0.1 --port=8080 solz-phase3-input.zim
```

### DOS packaging

Follow the Python and ZIMS setup below. Install the locked runtimes once using npm. Building the demo also needs GNU binutils for x86 with the i386 linker. Packing existing games needs no assembler.

```sh
npm ci --ignore-scripts --no-audit --no-fund
python examples/demo.py --dos --zims ../ZIMS-solz
python tests/smoke.py --dos
python solz.py check GAME.COM puzzle.jsdos --strict
python solz.py pack GAME.COM puzzle.jsdos examples/tide --zims ../ZIMS-solz -o arcade.zim
```

- Use a standalone COM, real-mode MZ EXE, or a self-contained .jsdos ZIP with `.jsdos/dosbox.conf` and an [autoexec] section. For games with data files use a folder or ZIP. Set `{"entry":"BIN/START.BAT"}` in solz.json to choose a launcher. Generated launch commands require DOS 8.3 names with letters, digits, underscores or hyphens. For custom mounting and CPU settings use a preconfigured .jsdos. Only the contents of that bundle will be mounted.
- Each bundle is limited to 128 MiB compressed and expanded, and 20,000 entries including configuration. Use small games on phones. The browser loads the entire bundle and DOSBox uses additional memory. The packager never executes a DOS program on the build host. Validation checks structure only. Use trusted games. The DOS page permits JavaScript evaluation for the local js-dos loader.
- DOS changes are session-only. The player forwards physical arrows, letters, digits, Enter, Space, Backspace, Escape, function keys, navigation keys and modifiers. Browser or OS shortcuts can take priority. The on-screen pad sends DOS keystrokes. Games define their own bindings, so Escape can still exit another game.
- The canvas forwards absolute pointer coordinates and left, right and middle mouse buttons. A tap acts as a left click. A game must use the DOS mouse driver to respond. Games requiring relative mouse capture, other keys, networking, CD audio or persistent saves may be unsuitable.
- `python examples/demo.py --dos --flash` builds `dist/solz-mixed.zim` with all three formats. Each emulator is shared across games and loaded only on demand. The Phase 3 download omits Ruffle to keep it small.
- DOS collections contain the unmodified DOSBox backend from [js-dos emulators 8.5.3](https://github.com/js-dos/emulators/tree/v8.5.3) under GPL v2. See [source and build references](dos/SOURCES.txt) and the license in `dos/LICENSE.txt` inside the ZIM.

## Phase 2 · Flash & HTML5

Phase 2 packages **trusted Flash games and HTML5 exports** in a searchable offline ZIM. The [Luna writer](https://github.com/tukangcode/ZIMS/tree/7b79f393cd9835fae56d73765b0b0ea5fd6b6c55) builds the archive. Flash collections include one self-hosted [Ruffle](https://ruffle.rs/) runtime. Pure HTML5 builds have no Ruffle dependency.

## Coba di Android

[Unduh solz-phase2.zim](https://raw.githubusercontent.com/tukangcode/SolZ/downloads/solz-phase2.zim) · [SHA-256](https://raw.githubusercontent.com/tukangcode/SolZ/downloads/solz-phase2.zim.sha256)

1. Unduh file ZIM sekitar 30 MB lalu buka di Kiwix. Matikan internet untuk mencoba mode offline.
2. Pilih **Orbit Kembar** dan ketuk **Mainkan**. Tunggu Ruffle memuat modul dari arsip. Pilih planet yang sama dengan contoh di atas selama lima ronde.
3. Uji juga pilihan yang salah, **Coba lagi**, **Main lagi**, dan tombol **Koleksi**. Dua game HTML5 sebelumnya tetap tersedia.

Demo ini memakai SWF 7 orisinal dengan tombol dan logika AVM1 di dalam SWF. Sampul kecil tertanam langsung di halaman koleksi. Jika gambar gagal tampil, katalog mencoba memuat berkas asli dua kali lalu menampilkan nomor game.

Pengujian otomatis memakai Chromium dan Kiwix Serve, termasuk simulasi sentuhan. Dukungan JavaScript, WebAssembly dan grafis bergantung pada pembaca dan perangkat. Jika Ruffle gagal di aplikasi Android, coba lewat Kiwix Serve di Chrome. Jalankan perintah ini di perangkat yang sama dengan browser.

```sh
kiwix-serve --address=127.0.0.1 --port=8080 solz-phase2.zim
```

Buka [Orbit Arcade](http://127.0.0.1:8080/content/solz-phase2/). Jika ada masalah, catat versi Kiwix dan Android, nama game, tahap kegagalan serta pesan yang muncul.

## Flash packaging

Follow the Python and ZIMS setup below. For Flash or DOS builds, install the locked runtime using Node.js and npm once. No network connection is required to build or play after setup.

```sh
npm ci --ignore-scripts --no-audit --no-fund
python examples/demo.py --flash --zims ../ZIMS-solz
python tests/smoke.py --flash
```

Use a standalone SWF, folder or ZIP. This example combines Flash and HTML5.

```sh
python solz.py check game.swf examples/tide --strict
python solz.py pack game.swf examples/tide --zims ../ZIMS-solz --title "Arcade" -o arcade.zim
```

For supporting files keep the original directory layout. A folder or ZIP with one SWF and no index.html selects that SWF automatically. If there are multiple movies or an old HTML player, specify the main SWF in the export's `solz.json`.

```json
{"title":"Orbit Kembar","entry":"play/orbit.swf","cover":"cover.png"}
```

- SolZ reserves `solz-player.html` in the export root. Ruffle loads on demand after tapping Play. The base for relative assets is the SWF directory.
- The header check accepts FWS, CWS and ZWS with a declared size up to 256 MiB. It does not validate compressed bodies, scripts, saves, external dependencies or the compatibility of individual games. Use only trusted, distributable files. The player disables script access and URL opening and limits fetches to the local origin. This is not an isolation boundary.
- Ruffle 0.8.0 from `@ruffle-rs/ruffle` is distributed with its MIT and Apache license texts inside `ruffle/` in Flash ZIMs. The runtime includes two WASM variants for browser compatibility. No proprietary player is included.
- CI checks the playable SWF using pixels from the rendered game after mouse and touch input. It tests losing, restarting, solving all five rounds, replay, recovery from a broken thumbnail, return to HTML5 and blocking external requests.

## Phase 1 demo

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

Each HTML5 export needs an `index.html` or an optional UTF-8 `solz.json` in its root. One or more enclosing folders are unwrapped when they are the sole entry. Keep the config alongside the outermost files of the export. Use forward slashes for paths. Example from [Pasang Surut](examples/tide/solz.json)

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
- SolZ does not convert other native executables, supply game servers or configure special headers for threaded WASM and compressed Unity builds.

## Verification

With Kiwix Serve on PATH, run the following to repeat the automated checks.

```sh
SOLZ_ZIMS=../ZIMS-solz python tests/test_pack.py -v
node --test tests/test_saves.js
python -m pip install playwright
python -m playwright install chromium
python tests/smoke.py --collection
```

The [workflow](.github/workflows/phase0.yml) checks the [Phase 0 probe](PHASE0.md), Phases 1 through 5.1 on Kiwix Serve 3.8.2 and 4.0.0. It tests the direct content URL, viewer navigation, desktop and simulated touch, search, console wins and restarts, emulator audio buffers, mute, save restoration, backup export and import, three DOS missions, HTML5 saved progress and an unchanged archive digest. External browser requests are blocked and fail the test. Kiwix toolbar scroll reads during navigation and a first iframe load before viewer.js initializes are logged separately. The latter requires a working viewer callback and a loaded archive in the iframe by the end of the test. Native Kiwix apps and physical mobile hardware need separate validation.

### Rebuild the standalone CLI

Use a clean SolZ checkout on Windows x64 or Linux x64, the pinned ZIMS checkout above, and Python 3.12 in a virtual environment. The official Linux build uses Ubuntu 24.04. Keep the output for each operating system on its own runner.

```sh
npm ci --ignore-scripts --no-fund --no-audit
python retro_pack.py
python -m pip install -r requirements.txt pyinstaller==6.16.0
python release/build_cli.py --zims ../ZIMS-solz
```

The builder extracts the archive outside the source tree and runs the packaged executable to create and verify a mixed collection. Verified archives go to `packages/`. The release workflow checks both CLI builds and the Kiwix matrix before publishing. The workflow only publishes on an explicitly marked versioned merge to main.
