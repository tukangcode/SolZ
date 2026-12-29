SolZ mengemas game ke arsip ZIM yang bisa dimainkan offline lewat Kiwix. Versi stabil pertama ini mencakup pengembangan hingga Phase 5.1.

## Pilih unduhan

| Tujuan | File |
| --- | --- |
| Membuat ZIM di Windows x64 | `SolZ-v1.0.0-windows-x64.zip` |
| Membuat ZIM di Linux x64 | `SolZ-v1.0.0-linux-x64.tar.gz` |
| Mencoba PS1 di Android | `solz-phase5-1.zim` |
| Mencoba NES, GB, GBC dan GBA | `solz-phase4-2.zim` |
| Mencoba DOS, Flash atau HTML5 | `solz-phase3-input.zim`, `solz-phase2.zim`, `solz-phase1.zim` |
| Memeriksa integritas unduhan | `SHA256SUMS.txt` |

**Android** — buka berkas ZIM langsung di Kiwix. Untuk PS1 pilih Puncak Neon versi ISO atau CHD. Tombol △ menyimpan ke kartu dan □ memuatnya kembali. Setiap versi memiliki kartu terpisah.

**Desktop** — ekstrak seluruh arsip, lalu ikuti `QUICKSTART.txt`. Paket CLI menyertakan Python, Luna dari ZIMS, libzim dan runtime game. Contoh Pasang Surut sudah tersedia di folder `example`. Gunakan hanya konten tepercaya yang boleh Anda kemas.

## Pengujian dan batasan

- Kedua paket CLI diuji setelah diekstrak dengan membuat dan memeriksa ZIM baru.
- Demo diuji melalui Kiwix Serve 3.8.2 dan 4.0.0 dengan Chromium, keyboard dan simulasi layar sentuh, termasuk suara, penyimpanan dan pemulihan progres.
- Kompatibilitas aplikasi Kiwix dan WebView Android dapat berbeda. Cadangkan simpanan sebelum mengganti perangkat atau pembaca.
- PS1 mendukung satu disc dan kontrol digital. Cache bertahap memakai hingga 8 MiB untuk data disc. Penggunaan RAM total lebih besar. BIOS konsol tidak disertakan. Mode BIOS pribadi menggunakan memory card tanpa snapshot. BIOS asli dan game komersial belum diuji.

[Panduan, format input dan kode sumber](https://github.com/tukangcode/SolZ/tree/v1.0.0)
