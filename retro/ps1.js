"use strict";

// PCSX's synchronous file reads need actual bytes before returning to WASM.
// The archive holds fixed-size pages, so a reader cannot silently turn a range
// request into a full-disc download. All tracks share one LRU cache.
class DiscCache {
  constructor(pageSize, onError) {
    this.size = pageSize;
    this.limit = Math.floor(8 * 1024 * 1024 / pageSize);
    this.cache = new Map();
    this.onError = onError;
    this.fault = false;
  }

  decode(raw, length) {
    const invalid = () => Error("Halaman disc rusak atau tidak lengkap.");
    if (raw.length < 5 || raw[0] > 1 || raw.length !== 5 + raw[0] * length) throw invalid();
    const data = raw[0] ? raw.slice(5) : new Uint8Array(length);
    const crc = new DataView(raw.buffer, raw.byteOffset).getUint32(1, true);
    let sum = -1;
    for (let i = 0; i < data.length; i++)
      sum = (sum >>> 8) ^ SolZStore.crcTable[(sum ^ data[i]) & 255];
    if ((~sum >>> 0) !== crc) throw invalid();
    return data;
  }

  get(name, index, size) {
    const key = name + "." + index + ".part";
    let data = this.cache.get(key);
    if (data) this.cache.delete(key);
    else {
      const request = new XMLHttpRequest();
      request.open("GET", new URL(key, document.baseURI), false);
      request.overrideMimeType("text/plain; charset=x-user-defined");
      request.send();
      if (request.status !== 200) throw Error("Halaman disc tidak tersedia.");
      const text = request.responseText;
      if (text.length > this.size + 5) throw Error("Ukuran halaman disc salah.");
      const raw = new Uint8Array(text.length);
      for (let i = 0; i < raw.length; i++) raw[i] = text.charCodeAt(i) & 255;
      data = this.decode(raw, Math.min(this.size, size - index * this.size));
      if (this.cache.size >= this.limit) this.cache.delete(this.cache.keys().next().value);
    }
    this.cache.set(key, data);
    return data;
  }

  mount(fs, path, name, size) {
    const stream = fs.open(path, "w");
    const node = stream.node;
    fs.close(stream);
    // MEMFS uses usedBytes for stat and SEEK_END. Replace this node's
    // operations only, keeping the shared MEMFS tables intact.
    node.usedBytes = size;
    node.mode &= ~0o222;
    node.stream_ops = {...node.stream_ops,
      read: (stream, output, offset, length, position) => {
        if (this.fault) return 0;
        const count = Math.max(0, Math.min(length, size - position));
        try {
          for (let done = 0; done < count;) {
            const index = Math.floor((position + done) / this.size);
            const within = (position + done) % this.size;
            const bytes = this.get(name, index, size);
            const n = Math.min(count - done, bytes.length - within);
            output.set(bytes.subarray(within, within + n), offset + done);
            done += n;
          }
          return count;
        } catch (error) {
          this.fault = true;
          this.onError(error);
          return 0;
        }
      }
    };
  }
}

async function mountDisc(emulator, progress, onError) {
  const fs = emulator.gameManager.FS;
  const {rom, files, pageSize} = document.body.dataset;
  const parts = Object.entries(JSON.parse(files));
  const total = parts.reduce((n, [, size]) => n + size, 0);
  const page = Number(pageSize);
  const cache = page ? new DiscCache(page, onError) : null;
  let loaded = 0;
  emulator.fileName = emulator.getBaseFileName(true);
  for (const [name, size] of parts) {
    const path = "/" + (name === rom ? emulator.fileName : name);
    const split = cache && !name.endsWith(".cue");
    if (split && !byId("full").checked) {
      cache.mount(fs, path, name, size);
      continue;
    }
    const stream = fs.open(path, "w");
    let offset = 0;
    function write(chunk) {
      if (offset + chunk.length > size || fs.write(stream, chunk, 0, chunk.length, offset) !== chunk.length)
        throw Error("Invalid PS1 file size");
      offset += chunk.length;
      loaded += chunk.length;
      progress(Math.floor(loaded * 100 / total));
    }
    try {
      fs.truncate(path, size);
      if (split) {
        for (let i = 0; i * page < size; i++) {
          const url = new URL(name + "." + i + ".part", document.baseURI);
          const response = await fetch(url, {redirect:"error"});
          if (!response.ok) throw Error("Missing PS1 page");
          write(cache.decode(new Uint8Array(await response.arrayBuffer()), Math.min(page, size - offset)));
        }
      } else {
        const response = await fetch(new URL(name, document.baseURI), {redirect:"error"});
        if (!response.ok) throw Error("Missing PS1 file " + name);
        if (response.body?.getReader) {
          const reader = response.body.getReader();
          for (;;) {
            const {value, done} = await reader.read();
            if (done) break;
            write(value);
          }
        } else write(new Uint8Array(await response.arrayBuffer()));
      }
      if (offset !== size) throw Error("Incomplete PS1 file " + name);
    } finally { fs.close(stream); }
  }
}


function setupHardware() {
  const paged = Number(document.body.dataset.pageSize) > 0;
  const bios = byId("bios");
  byId("paging").hidden = !paged;
  function label() {
    const mode = privateBios ? "BIOS pribadi" : "BIOS internal";
    const loading = byId("full").checked ? "Muat penuh" : "Cache disc 8 MiB";
    byId("mode").textContent = "PS1 · " + mode + (paged ? " · " + loading : "");
    byId("hle").hidden = !privateBios;
  }
  label();
  byId("full").onchange = label;
  byId("hle").onclick = () => {
    bios.value = "";
    bios.onchange();
  };
  bios.onchange = () => {
    if (start.disabled && byId("hardware").hidden) return;
    const file = bios.files[0];
    privateBios = null;
    if (file && (!/\.bin$/i.test(file.name) || file.size !== 524288)) {
      bios.value = "";
      note("Pilih file BIOS .bin berukuran 512 KiB.");
    } else {
      privateBios = file || null;
      note(file ? "BIOS dipilih untuk sesi ini. Snapshot nonaktif." : "BIOS internal aktif.");
    }
    label();
    renderSlots();
  };
}

// Standard 15-block raw memory card. Check the header and allocation directory
// only. Other games own the data area, including any internal save checksums.
function checkCard(bytes) {
  if (!bytes || bytes.length !== 131072 || bytes[0] !== 77 || bytes[1] !== 67)
    throw Error("Gunakan kartu PS1 mentah 128 KiB (.mcr, .mcd, .srm).");
  for (let i = 0; i < 16; i++) {
    let xor = 0;
    for (let j = 0; j < 128; j++) xor ^= bytes[128*i+j];
    if (xor !== 0) throw Error("Direktori memory card rusak.");
  }
  return bytes;
}

// Isolate the card from RetroArch's exit handler, which can write a freshly
// reset machine back to the native save path. Share SolZ's durable slot and
// synchronous pagehide fallback, but never include card data in a snapshot.
class PS1Card extends SolZStore {
  constructor() {
    super(document.body.dataset);
    this.prefix = "solz:ps1card:v1:" + this.rom + ":";
    this.slots = [null];
  }

  encode(bytes, time) {
    const data = SolZStore.base64(checkCard(bytes));
    return JSON.stringify({time, data, crc:SolZStore.checksum(this.prefix + time + ":" + data)});
  }

  decode(text) {
    if (typeof text !== "string" || text.length > 175000) throw Error("Ukuran kartu salah.");
    const {time, data, crc} = JSON.parse(text);
    if (!Number.isSafeInteger(time) || time < 0 || typeof data !== "string" ||
        SolZStore.checksum(this.prefix + time + ":" + data) !== crc)
      throw Error("Salinan kartu rusak.");
    return {time, state:checkCard(SolZStore.bytes(data))};
  }

  async mount(fs) {
    await this.open();
    if (this.damaged && !this.slots[0]) {
      this.locked = true;
      note("Kartu tidak terbaca. Impor cadangan untuk memulihkan kartu.");
    }
    if (this.slots[0]) {
      const bytes = this.decode(this.slots[0].text).state;
      fs.mkdir("/data/saves/PCSX-ReARMed");
      fs.writeFile("/data/saves/PCSX-ReARMed/" + this.rom + ".srm", bytes);
      this.last = bytes;
    }
  }

  async store(bytes, urgent, replacing = false) {
    if (this.locked && !replacing) return false;
    if (sameCard(bytes, this.last))
      return this.storage !== "session";
    const durable = await this.write(0, bytes, urgent);
    if (durable) {
      this.last = bytes;
      this.locked = false;
    }
    return durable;
  }
}

const cardStore = new PS1Card();

async function flushCard(urgent = false) {
  try {
    if (await cardStore.store(player.gameManager.getSaveFile(), urgent)) return true;
  } catch { /* Keep the in-memory copy available for export. */ }
  note("Kartu hanya tersedia selama sesi ini. Ekspor sebelum keluar.");
  return false;
}

function sameCard(a, b) {
  return a && b && a.length === b.length && a.every((byte, i) => byte === b[i]);
}

function loadCard(gm, card) {
  gm.FS.writeFile(gm.getSaveFilePath(), card);
  gm.loadSaveFiles();
  if (!sameCard(gm.getSaveFile(), card)) throw Error("Emulator gagal memuat kartu.");
}

async function installCard(bytes) {
  const gm = player.gameManager;
  const before = gm.getSaveFile();
  let durable;
  try {
    loadCard(gm, checkCard(bytes));
    durable = await cardStore.store(bytes, true, true);
  } catch (error) {
    if (before) loadCard(gm, before);
    throw error;
  }
  showList();
  message(durable ? "Kartu dimuat. Buka menu muat di dalam game." : "Kartu dimuat untuk sesi ini.");
}

function setupCard() {
  const file = byId("cardFile");
  byId("cardOut").onclick = () => runAction(() => {
    const bytes = checkCard(player.gameManager.getSaveFile());
    clearTransfer();
    panel("transfer", "Ekspor kartu");
    for (const name of ["receive","apply","copy","alternate"]) byId(name).hidden = true;
    byId("help").textContent = "Kartu 1 berisi semua simpanan di dalam game ini. Gunakan Impor kartu untuk memulihkannya.";
    downloadURL = URL.createObjectURL(new Blob([bytes], {type:"application/octet-stream"}));
    const link = byId("download");
    link.href = downloadURL;
    link.download = "SolZ-" + saves.rom.slice(0,10) + "-" + Date.now() + ".mcr";
    link.textContent = "Unduh .mcr";
    link.hidden = false;
  });
  byId("cardIn").onclick = () => {
    file.value = "";
    file.click();
  };
  file.onchange = () => runAction(async () => {
    const selected = file.files[0];
    if (!selected) return;
    if (selected.size !== 131072 || !/\.(mcr|mcd|srm)$/i.test(selected.name))
      throw Error("Pilih .mcr, .mcd atau .srm berukuran 128 KiB.");
    const bytes = checkCard(new Uint8Array(await selected.arrayBuffer()));
    confirmAction("Ganti seluruh kartu game ini? Isi kartu lama akan ditimpa. Batalkan untuk mengekspor kartu lama.",
      "Ganti kartu", () => runAction(() => installCard(bytes)));
  });
}
