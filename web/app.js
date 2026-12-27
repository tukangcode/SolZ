(() => {
  "use strict";
  const el = id => document.getElementById(id);
  const key = "solz.sun-circuit.v1";
  const masks = [11, 23, 38, 89, 186, 308, 200, 464, 416];
  const levels = [[0, 4, 8], [1, 2, 3, 7, 8], [0, 1, 3, 4, 5, 7, 8]];
  const initial = level => levels[level].reduce((b, i) => b ^ masks[i], 511);
  const pad = n => String(n).padStart(2, "0");
  let level = 0, state = initial(0), moves = 0, flip = (a, b) => a ^ b;
  let db, worker, audio, hint, timer;
  const errors = new Map();
  function mark(id, error) {
    const label = error ? "gagal" : "lulus";
    el(id).dataset.status = label;
    el(id).setAttribute("aria-label", el(id).textContent + " " + label);
    if (error) errors.set(id, el(id).textContent + " · " + error.message);
    else errors.delete(id);
    if (errors.size) el("detail").textContent = [...errors.values()].join(" / ");
    else if (document.querySelectorAll('[data-status="lulus"]').length === 6)
      el("detail").textContent = "Semua uji browser lulus. Progres tersimpan di browser ini.";
  }
  mark("js");

  function save() {
    try {
      const data = JSON.stringify({level, state, moves});
      localStorage.setItem(key, data);
      if (localStorage.getItem(key) !== data) throw Error("Gagal membaca progres");
      mark("storage");
    } catch (e) { mark("storage", e); }
  }
  try {
    const s = JSON.parse(localStorage.getItem(key));
    if (s && Number.isInteger(s.level) && levels[s.level] &&
        Number.isInteger(s.state) && s.state >= 0 && s.state <= 511 &&
        Number.isSafeInteger(s.moves) && s.moves >= 0)
      ({level, state, moves} = s);
  } catch (e) { mark("storage", e); }

  function score() {
    if (!db) return;
    const n = level, result = state === 511 ? moves : null;
    try {
      const tx = db.transaction("scores", "readwrite");
      const store = tx.objectStore("scores");
      const request = store.get(n);
      let best;
      request.onsuccess = () => {
        best = request.result ?? null;
        if (result !== null && (best === null || result < best)) best = result;
        store.put(best, n);
      };
      tx.oncomplete = () => {
        if (n === level) el("best").textContent = best === null ? "–" : pad(best);
        mark("db");
      };
      tx.onabort = () => mark("db", tx.error || Error("Transaksi gagal"));
    } catch (e) { mark("db", e); }
  }
  try {
    const open = indexedDB.open(key, 1);
    open.onupgradeneeded = () => open.result.createObjectStore("scores");
    open.onerror = () => mark("db", open.error);
    open.onsuccess = () => { db = open.result; score(); };
  } catch (e) { mark("db", e); }

  async function sound() {
    try {
      audio ??= new AudioContext();
      await audio.resume();
      if (audio.state !== "running") throw Error("Audio ditangguhkan");
      const osc = audio.createOscillator(), gain = audio.createGain();
      const t = audio.currentTime;
      osc.frequency.value = state === 511 ? 760 : 410;
      gain.gain.setValueAtTime(0.055, t);
      gain.gain.exponentialRampToValueAtTime(0.0001, t + 0.12);
      osc.connect(gain).connect(audio.destination);
      osc.onended = () => { osc.disconnect(); gain.disconnect(); mark("audio"); };
      osc.start(t);
      osc.stop(t + 0.13);
    } catch (e) { mark("audio", e); }
  }
  const cells = masks.map((mask, i) => {
    const button = document.createElement("button");
    button.setAttribute("aria-label", "Petak " + (i + 1));
    button.onclick = () => {
      state = flip(state, mask);
      moves++;
      sound();
      render();
    };
    el("board").appendChild(button);
    return button;
  });
  function render() {
    const won = state === 511;
    el("moves").textContent = pad(moves);
    el("stage").textContent = "ORBIT " + pad(level + 1) + " / 03";
    cells.forEach((button, i) => {
      button.setAttribute("aria-pressed", !!(state & (1 << i)));
      button.classList.remove("hint");
      button.disabled = won;
    });
    el("message").textContent = won ? "Semua matahari menyala!" : "";
    el("hint").hidden = won;
    el("hint").disabled = true;
    el("next").hidden = !won;
    el("next").textContent = level === 2 ? "Main lagi ↻" : "Orbit berikutnya →";
    if (won) score();
    else if (worker) {
      worker.postMessage({state, masks});
      clearTimeout(timer);
      timer = setTimeout(() => mark("worker", Error("Waktu habis")), 5000);
    }
    save();
  }
  function restart(next) {
    if (next) level = (level + 1) % levels.length;
    moves = 0;
    state = initial(level);
    el("best").textContent = "–";
    score();
    render();
  }
  el("reset").onclick = () => restart(false);
  el("next").onclick = () => restart(true);
  el("hint").onclick = () => {
    cells[hint].classList.add("hint");
    el("message").textContent = "Coba petak " + (hint + 1) + ".";
  };
  try {
    worker = new Worker("./hints.js");
    worker.onmessage = ({data}) => {
      if (data.state !== state) return;
      clearTimeout(timer);
      hint = data.first;
      el("hint").disabled = !Number.isInteger(hint);
      mark("worker");
    };
    worker.onerror = () => {
      clearTimeout(timer);
      mark("worker", Error("Tidak dapat menjalankan petunjuk"));
      el("hint").disabled = true;
      worker.terminate();
      worker = null;
    };
  } catch (e) { mark("worker", e); }
  async function boot() {
    try {
      const {instance} = await WebAssembly.instantiateStreaming(fetch("./flip.wasm"));
      if (instance.exports.flip(3, 5) !== 6) throw Error("Hasil XOR tidak sesuai");
      flip = instance.exports.flip;
      mark("wasm");
    } catch (e) { mark("wasm", e); }
    el("reset").disabled = false;
    render();
  }
  boot();
})();
