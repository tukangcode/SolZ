"use strict";

// Slots belong to a cartridge, even when it moves within a collection.
// Reads and writes use the same portable representation as .solzsave files.
class SolZStore {
  static limit = 2 * 1024 * 1024;
  static ps1Size = 0x440018; // PCSX ReARMed 4.2.3, including RetroArch framing
  static fileLimit = 4 * Math.ceil(SolZStore.limit / 3) + 1024;
  static crcTable = Uint32Array.from({length:256}, (_, n) => {
    for (let i = 0; i < 8; i++) n = (n >>> 1) ^ (n & 1 ? 0xedb88320 : 0);
    return n;
  });

  constructor({digest, core, engine}) {
    this.rom = digest;
    this.core = core;
    this.engine = engine;
    this.ps1 = core === "pcsx_rearmed";
    this.fileLimit = this.ps1 ? 6 * 1024 * 1024 : SolZStore.fileLimit;
    this.prefix = "solz:v1:" + [engine, core, digest].join(":") + ":";
    this.slots = [null, null, null, null];
    this.db = null;
    this.lastWrite = 0;
    this.damaged = false;
    this.storage = "session";
  }

  // Detect accidental corruption, including when a text backup is truncated.
  // CRC32 does not authenticate files. Import only saves from trusted sources.
  static checksum(text) {
    let crc = -1;
    for (let i = 0; i < text.length; i++) {
      crc = (crc >>> 8) ^ SolZStore.crcTable[(crc ^ text.charCodeAt(i)) & 255];
    }
    return ((crc ^ -1) >>> 0).toString(16).padStart(8, "0");
  }

  // The pinned cores serialize RetroArch v1 with one aligned MEM block.
  validate(state) {
    if (!(state instanceof Uint8Array) || state.length < 32 ||
        (this.ps1 ? state.length !== SolZStore.ps1Size ||
          String.fromCharCode(...state.subarray(16,20)) !== "STv4" : state.length > SolZStore.limit) ||
        String.fromCharCode(...state.subarray(0, 12)) !== "RASTATE\x01MEM " ||
        String.fromCharCode(...state.subarray(-8)) !== "END \0\0\0\0") {
      throw Error("Format snapshot tidak didukung.");
    }
    const size = new DataView(state.buffer, state.byteOffset).getUint32(12, true);
    if (24 + Math.ceil(size / 8) * 8 !== state.length || (this.ps1 && size !== 0x440000))
      throw Error("Ukuran snapshot tidak cocok.");
  }

  static base64(state) {
    if (typeof state.toBase64 === "function") return state.toBase64();
    const parts = [];
    for (let i = 0; i < state.length; i += 8192)
      parts.push(String.fromCharCode(...state.subarray(i, i + 8192)));
    return btoa(parts.join(""));
  }

  static bytes(data) {
    if (typeof Uint8Array.fromBase64 === "function") return Uint8Array.fromBase64(data);
    // Avoid a temporary array of half a million items on older Android WebViews.
    const raw = atob(data);
    const result = new Uint8Array(raw.length);
    for (let i = 0; i < raw.length; i++) result[i] = raw.charCodeAt(i);
    return result;
  }

  encode(state, time = Date.now()) {
    this.validate(state);
    // Keep synchronous pagehide saves. The uncompressed PS1 state alone
    // exceeds common localStorage quotas after base64 encoding.
    const data = SolZStore.base64(this.ps1 ? fflate.deflateSync(state, {level:1}) : state);
    const crc = SolZStore.checksum(this.prefix + time + ":" + data);
    return JSON.stringify({format:"solzsave", version:this.ps1 ? 2 : 1, rom:this.rom, core:this.core,
      engine:this.engine, time, data, crc});
  }

  decode(text) {
    if (typeof text !== "string" || text.length > this.fileLimit)
      throw Error("Ukuran file tidak didukung.");
    let value;
    try { value = JSON.parse(text); } catch { throw Error("File simpanan tidak terbaca."); }
    if (!value || value.format !== "solzsave" || value.version !== (this.ps1 ? 2 : 1))
      throw Error("Versi file simpanan tidak didukung.");
    if (value.rom !== this.rom || value.core !== this.core)
      throw Error("Simpanan ini untuk kartrid lain.");
    if (value.engine !== this.engine) throw Error("Versi emulator berbeda.");
    const {time, data, crc} = value;
    if (!Number.isSafeInteger(time) || time < 0 || time > 8640000000000000 ||
        typeof data !== "string" || data.length % 4 || !/^[A-Za-z0-9+/]+={0,2}$/.test(data) ||
        SolZStore.checksum(this.prefix + time + ":" + data) !== crc)
      throw Error("Simpanan rusak atau tidak lengkap.");
    let state = SolZStore.bytes(data);
    if (this.ps1) {
      // Bound inflation and reserve a sentinel byte to detect excess output.
      try { state = fflate.inflateSync(state, {out:new Uint8Array(SolZStore.ps1Size+1)}); }
      catch { throw Error("Simpanan PS1 rusak."); }
    }
    this.validate(state);
    return {time, state};
  }

  async open() {
    // Some reader WebViews expose the API but reject or block opening a DB.
    this.db = await new Promise(resolve => {
      let request;
      try { request = indexedDB.open("solz-cartridges", 1); }
      catch { resolve(null); return; }
      let done = false;
      const timer = setTimeout(() => finish(null), 3000);
      function finish(db) {
        clearTimeout(timer);
        if (done) return db?.close();
        done = true;
        resolve(db);
      }
      request.onupgradeneeded = () => request.result.createObjectStore("slots");
      request.onsuccess = () => finish(request.result);
      request.onerror = request.onblocked = () => finish(null);
    });
    if (this.db) {
      this.db.onversionchange = () => { this.db.close(); this.db = null; };
      try {
        const tx = this.db.transaction("slots");
        const reads = this.slots.map((_, i) => tx.objectStore("slots").get(this.prefix + i));
        await SolZStore.committed(tx);
        reads.forEach((request, i) => this.consider(i, request.result));
        this.storage = "IndexedDB";
      } catch {
        this.db?.close();
        this.db = null;
      }
    }
    try {
      // Include the synchronous exit copy if the WebView closed mid-transaction.
      this.slots.forEach((_, i) => this.consider(i, localStorage.getItem(this.prefix + i)));
      if (!this.db) {
        localStorage.setItem("solz:probe", "1");
        localStorage.removeItem("solz:probe");
        this.storage = "localStorage";
      }
    } catch { /* Session slots and portable backups still work. */ }
  }

  static committed(tx) {
    return new Promise((resolve, reject) => {
      tx.oncomplete = () => resolve();
      tx.onabort = () => reject(tx.error || Error("Transaksi dibatalkan."));
    });
  }

  consider(slot, text) {
    if (text == null || text === this.slots[slot]?.text) return;
    try {
      const {time} = this.decode(text);
      if (time > (this.slots[slot]?.time ?? -1)) this.slots[slot] = {text, time};
    } catch { this.damaged = true; }
  }

  latest() {
    return this.slots.reduce((best, row, i) =>
      row && (best < 0 || row.time > this.slots[best].time) ? i : best, -1);
  }

  async write(slot, state, urgent = false) {
    if (!Number.isInteger(slot) || slot < 0 || slot > 3) throw Error("Slot tidak valid.");
    const key = this.prefix + slot;
    const time = Math.max(Date.now(), this.lastWrite + 1, ...this.slots.map(row => (row?.time || 0) + 1));
    const text = this.encode(state, time);
    this.lastWrite = time;
    const local = () => {
      try {
        localStorage.setItem(key, text);
        return localStorage.getItem(key) === text;
      } catch { return false; }
    };
    // Do not wait for another event loop turn before submitting a pagehide write.
    let stored = urgent && local();
    if (this.db) {
      try {
        const tx = this.db.transaction("slots", "readwrite");
        tx.objectStore("slots").put(text, key);
        await SolZStore.committed(tx);
        stored = true;
        this.storage = "IndexedDB";
      } catch { /* Try a smaller, per-slot localStorage write below. */ }
    }
    if (!stored && local()) {
      this.storage = "localStorage";
      stored = true;
    }
    if (!stored && this.storage !== "session")
      throw Error("Penyimpanan gagal. Ekspor posisi saat ini.");
    if (time >= (this.slots[slot]?.time || 0)) this.slots[slot] = {text, time};
    return stored;
  }
}
