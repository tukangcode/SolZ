"use strict";
const start = document.querySelector("#start");
const pause = document.querySelector("#pause");
const statusText = document.querySelector("[role=status]");
const data = new URL("../../retro/", document.baseURI);
const active = new Map();
const timers = new Map();
const buttons = [...document.querySelectorAll("[data-id]")];
const keys = {KeyZ:0, KeyX:8, ShiftLeft:2, ShiftRight:2, Enter:3,
  ArrowUp:4, ArrowDown:5, ArrowLeft:6, ArrowRight:7};
let player, ready = false;

function signal(id, down) {
  player.gameManager.simulateInput(0, id, down ? 1 : 0);
  buttons.find(b => Number(b.dataset.id) === id).classList.toggle("down", down);
}
function begin(source, id) {
  if (!ready || player.paused || active.has(source)) return;
  if (timers.has(id)) {
    clearTimeout(timers.get(id));
    timers.delete(id);
    signal(id, false);
  }
  if (![...active.values()].some(v => v.id === id)) signal(id, true);
  active.set(source, {id, time:performance.now()});
}
function end(source) {
  const info = active.get(source);
  if (!info) return;
  active.delete(source);
  if ([...active.values()].some(v => v.id === info.id)) return;
  // Keep quick taps visible for at least a couple of emulated frames.
  const delay = Math.max(0, 80 - (performance.now() - info.time));
  timers.set(info.id, setTimeout(() => {
    signal(info.id, false);
    timers.delete(info.id);
  }, delay));
}
function release() {
  for (const timer of timers.values()) clearTimeout(timer);
  timers.clear();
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
for (const type of ["pointerup","pointercancel"]) window.addEventListener(type, e => end(e.pointerId));
for (const type of ["keydown","keyup"]) window.addEventListener(type, e => {
  if (!ready || !(e.code in keys)) return;
  if (type === "keydown" && (e.metaKey || e.ctrlKey || e.altKey)) return;
  e.preventDefault();
  e.stopImmediatePropagation();
  if (type === "keydown") begin(e.code, keys[e.code]); else end(e.code);
}, true);
window.addEventListener("blur", release);
pause.onclick = () => {
  release();
  if (player.paused) player.play(); else player.pause();
  pause.textContent = player.paused ? "Lanjut" : "Jeda";
  statusText.textContent = player.paused ? "Permainan dijeda" : "Siap";
};
document.addEventListener("visibilitychange", () => {
  if (ready && document.hidden && !player.paused) pause.click();
});
document.querySelector("#reset").onclick = () => location.reload();

function fail() {
  statusText.textContent = "Gagal memuat. Coba Kiwix Serve di Chrome dengan WebGL aktif.";
  start.hidden = true;
}
start.onclick = async () => {
  start.disabled = true;
  start.textContent = "Memuat…";
  statusText.textContent = "Membaca kartrid dari ZIM";
  const timeout = setTimeout(fail, 30000);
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
    // Respect the device screen timeout, including inside the Kiwix viewer.
    window.EJS_GameManager = class extends window.EJS_GameManager {
      getRetroArchCfg() {
        return super.getRetroArchCfg() + 'suspend_screensaver_enable = "false"\n';
      }
    };
    // Prevent the upstream localhost update check and CDN fallback.
    class Offline extends window.EmulatorJS {
      checkForUpdates() {}
      downloadFile(path, ...args) {
        if (typeof path === "string" && new URL(path, data).origin !== location.origin)
          return Promise.resolve(-1);
        return super.downloadFile(path, ...args);
      }
    }
    const {core, rom} = document.body.dataset;
    player = new Offline("#game", {
      dataPath:data.href, system:core, gameUrl:new URL(rom, document.baseURI).href,
      gameName:document.querySelector("h1").textContent, startOnLoad:true,
      forceLegacyCores:true, threads:false, disableDatabases:true, disableLocalStorage:true,
      shaders:{}, defaultControllers:{0:{},1:{},2:{},3:{}}
    });
    player.on("start", () => {
      clearTimeout(timeout);
      ready = true;
      start.hidden = true;
      pause.disabled = false;
      statusText.textContent = "Siap";
      if (document.hidden) pause.click();
    });
  } catch (error) {
    clearTimeout(timeout);
    fail();
    console.error(error);
  }
};
