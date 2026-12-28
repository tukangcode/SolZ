"use strict";
const byId = id => document.getElementById(id);
const start = byId("start");
const pause = byId("pause");
const statusText = byId("status");
const dialog = byId("saves");
const data = new URL("../../retro/", document.baseURI);
const saves = new SolZStore(document.body.dataset);
const active = new Map();
const transitions = new Map();
const advance = document.body.dataset.kind === "GBA";
const ps1 = document.body.dataset.kind === "PS1";
document.querySelectorAll(ps1 ? ".cart" : ".ps1").forEach(el => el.remove());
if (!advance && !ps1) document.querySelectorAll(".shoulder").forEach(el => el.remove());
if (ps1) {
  for (const [id, text] of [[0,"×"], [8,"○"], [10,"L1"], [11,"R1"]])
    document.querySelector('button[data-id="' + id + '"]').textContent = text;
}
const buttons = [...document.querySelectorAll("button[data-id]")];
const keys = {KeyZ:0, KeyX:8, ShiftLeft:2, ShiftRight:2, Enter:3,
  ArrowUp:4, ArrowDown:5, ArrowLeft:6, ArrowRight:7};
if (advance || ps1) Object.assign(keys, {KeyQ:10, KeyE:11});
if (ps1) Object.assign(keys, {KeyA:1, KeyS:9, KeyW:12, KeyR:13});
let player, ready = false, engaged = false, stateSize = 0, interval;

function note(text) {
  byId("note").textContent = text;
}

// Volume belongs to the reader, not the ROM or an imported snapshot.
const volume = byId("volume");
const mute = byId("mute");
let muted = false;
try {
  const prefs = JSON.parse(localStorage.getItem("solz:sound"));
  if (Number.isInteger(prefs?.volume) && prefs.volume > 0 && prefs.volume <= 100) {
    volume.value = prefs.volume;
    muted = prefs.muted === true;
  }
} catch { /* No persistent settings on this reader. */ }

function audioContext() {
  return player?.Module?.AL?.currentCtx?.audioCtx;
}

function unlockAudio() {
  const ctx = audioContext();
  if (ctx && ctx.state !== "running" && !muted)
    ctx.resume().catch(() => note("Audio tertunda. Ketuk Tes audio."));
}

function updateSound(remember = false) {
  const level = muted ? 0 : Number(volume.value);
  mute.setAttribute("aria-pressed", String(muted));
  mute.setAttribute("aria-label", muted ? "Aktifkan suara" : "Bisukan suara");
  byId("level").textContent = level + "%";
  if (ready) {
    player.volume = Number(volume.value) / 100;
    player.setVolume(level / 100);
    unlockAudio();
  }
  if (remember) {
    try {
      localStorage.setItem("solz:sound", JSON.stringify({volume:Number(volume.value) || 60, muted}));
    } catch { /* The control works for this session. */ }
  }
}

mute.onclick = () => {
  muted = !muted;
  if (!Number(volume.value)) volume.value = 60;
  updateSound(true);
};
volume.oninput = () => {
  muted = !Number(volume.value);
  updateSound(true);
};
byId("test").onclick = async () => {
  if (muted) return note("Suara dibisukan. Naikkan volume untuk tes.");
  let timer;
  try {
    const ctx = audioContext();
    if (!ctx) throw Error();
    await Promise.race([ctx.resume(), new Promise((_, reject) => {
      timer = setTimeout(reject, 2000);
    })]);
    if (ctx.state !== "running") throw Error();
    // A short diagnostic chirp through the emulator's own Web Audio context.
    const gain = ctx.createGain(), osc = ctx.createOscillator();
    const now = ctx.currentTime;
    gain.gain.setValueAtTime(0, now);
    gain.gain.linearRampToValueAtTime(Number(volume.value) * .001, now + .01);
    gain.gain.exponentialRampToValueAtTime(.00001, now + .16);
    osc.frequency.setValueAtTime(680, now);
    osc.frequency.linearRampToValueAtTime(880, now + .1);
    osc.connect(gain).connect(ctx.destination);
    osc.onended = () => { osc.disconnect(); gain.disconnect(); };
    osc.start(now);
    osc.stop(now + .17);
    note("Tes audio terkirim. Periksa volume media jika senyap.");
  } catch { note("Audio belum aktif. Coba lagi atau buka di Chrome lewat Kiwix Serve."); }
  finally { clearTimeout(timer); }
};
updateSound();

function signal(id, down) {
  player.gameManager.simulateInput(0, id, down ? 1 : 0);
  buttons.find(b => Number(b.dataset.id) === id).classList.toggle("down", down);
}

function sendButton(id, pressed) {
  // A quick tap or a second press can land between two emulator frames.
  // Queue edges separately for each button so chords still work.
  const pending = transitions.get(id);
  if (pending) {
    pending.edges.push(pressed);
    return;
  }
  const line = {edges:[pressed], target:0, deadline:0, raf:0};
  transitions.set(id, line);
  function step() {
    const frame = player.gameManager.functions.getFrameNum();
    const now = performance.now();
    if (frame >= line.target || now >= line.deadline) {
      if (!line.edges.length) {
        transitions.delete(id);
        return;
      }
      const down = line.edges.shift();
      signal(id, down);
      line.target = frame + (down ? 2 : 1);
      line.deadline = now + 250; // also release if a core stops counting
    }
    line.raf = requestAnimationFrame(step);
  }
  step();
}

function begin(source, id) {
  if (!ready || player.paused || dialog.open || active.has(source)) return;
  unlockAudio();
  engaged = true;
  if (![...active.values()].includes(id)) sendButton(id, true);
  active.set(source, id);
}
function end(source) {
  const id = active.get(source);
  if (id === undefined) return;
  active.delete(source);
  if (![...active.values()].includes(id)) sendButton(id, false);
}
function release() {
  for (const line of transitions.values()) cancelAnimationFrame(line.raf);
  transitions.clear();
  active.clear();
  if (ready) for (const b of buttons) signal(Number(b.dataset.id), false);
}
for (const b of buttons) {
  b.onpointerdown = e => {
    e.preventDefault();
    b.setPointerCapture(e.pointerId);
    begin(e.pointerId, Number(b.dataset.id));
  };
  b.onlostpointercapture = e => end(e.pointerId);
  b.oncontextmenu = e => e.preventDefault();
}
for (const type of ["pointerup","pointercancel"]) window.addEventListener(type, e => {
  // Touch browsers may only grant user activation on release.
  if (type === "pointerup" && active.has(e.pointerId)) unlockAudio();
  end(e.pointerId);
});
for (const type of ["keydown","keyup"]) window.addEventListener(type, e => {
  if (dialog.open || e.target === volume) {
    e.stopImmediatePropagation();
    return;
  }
  if (!ready || !(e.code in keys)) return;
  if (type === "keydown" && (e.metaKey || e.ctrlKey || e.altKey)) return;
  e.preventDefault();
  e.stopImmediatePropagation();
  if (type === "keydown") begin(e.code, keys[e.code]); else end(e.code);
}, true);
window.addEventListener("blur", release);

function setPaused(value) {
  if (!ready) return;
  release();
  if (value) player.pause();
  else {
    unlockAudio();
    player.play();
  }
  statusText.textContent = value ? "Dijeda" : "Siap";
  pause.textContent = value ? "Lanjut" : "Jeda";
  byId("resume").hidden = !value;
}

function snapshot() {
  if (!ready || !stateSize) throw Error("Snapshot belum tersedia.");
  const bytes = player.gameManager.getState();
  if (bytes.length !== stateSize) throw Error("Ukuran snapshot berubah.");
  return bytes;
}

function restore(bytes) {
  saves.validate(bytes);
  if (bytes.length !== stateSize) throw Error("Ukuran simpanan tidak cocok dengan game.");
  release();
  player.gameManager.loadState(bytes);
  engaged = false;
  setPaused(false);
  updateSound();
}

async function checkpoint(urgent = false) {
  // Opening the game to look around must not replace a previous autosave.
  if (!ready || !engaged || !stateSize) return true;
  try {
    const persisted = await saves.write(0, snapshot(), urgent);
    if (!persisted) note("Simpanan sementara. Ekspor sebelum keluar.");
    else if (!player.paused) statusText.textContent = "Tersimpan " + clock(saves.slots[0].time);
    return persisted;
  } catch (error) {
    note(error.message);
    return false;
  }
}

pause.onclick = () => {
  setPaused(!player.paused);
  if (player.paused) checkpoint();
};
byId("resume").onclick = () => setPaused(false);
function background() {
  if (!ready) return;
  setPaused(true);
  checkpoint(true);
}
document.addEventListener("visibilitychange", () => {
  if (document.hidden) background();
});
window.addEventListener("pagehide", background);

function fail(error) {
  clearInterval(interval);
  ready = false;
  byId("launch").hidden = true;
  byId("retry").hidden = false;
  pause.hidden = true;
  byId("library").disabled = false;
  statusText.textContent = "Gagal memuat";
  note(ps1 ? "Periksa format dan ukuran game PS1. Coba Kiwix Serve di Chrome dengan WebGL aktif." :
    "Coba Kiwix Serve di Chrome dengan WebGL aktif.");
  console.error(error);
}
byId("retry").onclick = () => location.reload();

// Preallocate one MEMFS file per disc component. Never build a second
// whole-disc buffer or pass a raw CD through the generic archive decoder.
async function mountDisc(emulator, progress) {
  const fs = emulator.gameManager.FS;
  const {rom, files} = document.body.dataset;
  const parts = Object.entries(JSON.parse(files));
  const total = parts.reduce((n, [, size]) => n + size, 0);
  let loaded = 0;
  emulator.fileName = emulator.getBaseFileName(true);
  for (const [name, size] of parts) {
    const url = new URL(name, document.baseURI);
    const response = await fetch(url, {redirect:"error"});
    if (!response.ok) throw Error("Missing PS1 file " + name);
    const path = "/" + (name === rom ? emulator.fileName : name);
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
      if (response.body?.getReader) {
        const reader = response.body.getReader();
        for (;;) {
          const {value, done} = await reader.read();
          if (done) break;
          write(value);
        }
      } else write(new Uint8Array(await response.arrayBuffer()));
      if (offset !== size) throw Error("Incomplete PS1 file " + name);
    } finally { fs.close(stream); }
  }
}

async function launch(bytes) {
  start.disabled = true;
  byId("new").hidden = true;
  byId("library").disabled = true;
  byId("last").textContent = ps1 ? "Membaca game PS1 dari ZIM" : "Membaca kartrid dari ZIM";
  start.textContent = "Memuat…";
  statusText.textContent = "Memuat…";
  let timeout, failed = false, lastPercent = -1;
  function abort(error) {
    failed = true;
    clearTimeout(timeout);
    fail(error);
  }
  function progress(percent) {
    clearTimeout(timeout);
    timeout = setTimeout(() => abort(Error("Emulator timeout")), ps1 ? 90000 : 30000);
    if (percent !== lastPercent) byId("last").textContent = "Memuat PS1 · " + percent + "%";
    lastPercent = percent;
  }
  progress(-1);
  try {
    for (const name of ["emulator","nipplejs","shaders","storage","gamepad","GameManager","compression"]) {
      await new Promise((resolve,reject) => {
        const script = document.createElement("script");
        script.src = new URL("src/" + name + ".js", data);
        script.onload = resolve;
        script.onerror = reject;
        document.head.append(script);
      });
    }
    // EmulatorJS 4.2.3 integration. Respect the screen timeout and give the
    // emulated mixer a little extra headroom on phones.
    window.EJS_GameManager = class extends window.EJS_GameManager {
      getRetroArchCfg() {
        return super.getRetroArchCfg().replace("audio_latency = 64", "audio_latency = 96")
          + 'suspend_screensaver_enable = "false"\n';
      }
      mountFileSystems() {
        if (saves.db) return super.mountFileSystems();
        this.mkdir("/data");
        this.mkdir("/data/saves");
        // GameManager unmounts this path on exit even without IndexedDB.
        this.FS.mount(this.FS.filesystems.MEMFS, {}, "/data/saves");
      }
    };
    const {core, rom, digest} = document.body.dataset;
    class Offline extends window.EmulatorJS {
      checkForUpdates() {}
      async downloadRom() {
        if (!ps1) return super.downloadRom();
        try { await mountDisc(this, progress); }
        catch (error) { abort(error); }
      }
      startGame() {
        if (!failed) super.startGame();
      }
      // Settings and snapshots are managed by SolZ, including on readers
      // where even accessing the localStorage property throws.
      preGetSetting() { return null; }
      getCoreSettings() { return ""; }
      saveSettings() {}
      loadSettings() {}
      saveInBrowserSupported() { return false; }
      getBaseFileName(force) {
        // RetroArch derives its native .srm filename from this basename.
        return force ? digest + rom.slice(rom.lastIndexOf(".")) : super.getBaseFileName(force);
      }
      downloadFile(path, ...args) {
        if (typeof path === "string" && new URL(path, data).origin !== location.origin)
          return Promise.resolve(-1);
        return super.downloadFile(path, ...args);
      }
    }
    player = new Offline("#game", {
      dataPath:data.href, system:core, gameUrl:new URL(rom, document.baseURI).href,
      gameName:document.querySelector("h1").textContent, startOnLoad:true,
      volume:muted ? 0 : Number(volume.value) / 100,
      forceLegacyCores:true, threads:false, disableDatabases:true, disableLocalStorage:true,
      shaders:{}, defaultControllers:{0:{},1:{},2:{},3:{}}
    });
    // GameManager registers its exit handler later and resets the cartridge
    // before pagehide. Save now and never snapshot the reset machine.
    player.on("exit", () => {
      background();
      ready = false;
      clearInterval(interval);
    });
    player.on("start", () => {
      if (failed) return;
      clearTimeout(timeout);
      byId("launch").hidden = true;
      byId("retry").hidden = true;
      ready = true;
      pause.hidden = false;
      pause.disabled = false;
      byId("library").disabled = false;
      byId("test").disabled = false;
      statusText.textContent = "Siap";
      updateSound();
      try {
        if (!player.gameManager.supportsStates()) throw Error();
        const sample = player.gameManager.getState();
        saves.validate(sample);
        stateSize = sample.length;
        if (bytes) restore(bytes);
        interval = setInterval(() => {
          if (!player.paused && !document.hidden) checkpoint();
        }, 30000);
      } catch (error) {
        if (ps1 && !stateSize) {
          player.pause();
          return abort(error);
        }
        note(bytes ? "Gagal memuat simpanan. File asli tetap ada." : "Snapshot tidak tersedia untuk game ini.");
      }
      if (document.hidden) background();
    });
  } catch (error) {
    clearTimeout(timeout);
    fail(error);
  }
}
