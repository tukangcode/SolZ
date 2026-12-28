"use strict";
const canvas = document.querySelector("canvas");
const ctx = canvas.getContext("2d", {alpha: false});
const start = document.querySelector("#start");
const pause = document.querySelector("#pause");
const statusText = document.querySelector("[role=status]");
const runtime = new URL("../../dos/", document.baseURI);
const buttons = [...document.querySelectorAll("[data-key]")];
const pressed = new Map();
let ci, frame, audio, nextSound = 0, paused = false;

function resize(width, height) {
  if (!width || !height) return;
  canvas.width = width;
  canvas.height = height;
  frame = ctx.createImageData(width, height);
}

function render(rgb, rgba) {
  if (!frame || !(rgb || rgba)) return;
  const pixels = frame.data;
  if (rgba) pixels.set(rgba);
  else for (let i = 0, j = 0; i < rgb.length; i += 3, j += 4) {
    pixels[j] = rgb[i];
    pixels[j+1] = rgb[i+1];
    pixels[j+2] = rgb[i+2];
    pixels[j+3] = 255;
  }
  ctx.putImageData(frame, 0, 0);
}

function sound(samples) {
  if (!audio || audio.state !== "running" || paused || !samples.length || !ci.soundFrequency()) return;
  const now = audio.currentTime;
  if (nextSound - now > 0.25) return;
  const buffer = audio.createBuffer(1, samples.length, ci.soundFrequency());
  buffer.copyToChannel(samples, 0);
  const node = audio.createBufferSource();
  node.buffer = buffer;
  node.connect(audio.destination);
  nextSound = Math.max(now + 0.012, nextSound);
  node.start(nextSound);
  nextSound += buffer.duration;
}

function key(id, code, down) {
  if (!ci || paused) return;
  if (down) {
    if (pressed.has(id)) return;
    if (![...pressed.values()].includes(code)) ci.sendKeyEvent(code, true);
    pressed.set(id, code);
  } else {
    code = pressed.get(id);
    if (!pressed.delete(id) || [...pressed.values()].includes(code)) return;
    ci.sendKeyEvent(code, false);
  }
  for (const button of buttons)
    if (Number(button.dataset.key) === code) button.classList.toggle("down", down);
}

function release() {
  for (const id of [...pressed.keys()]) key(id, 0, false);
}

for (const button of buttons) {
  button.onpointerdown = event => {
    event.preventDefault();
    button.setPointerCapture(event.pointerId);
    key(event.pointerId, Number(button.dataset.key), true);
  };
  button.onpointerup = button.onpointercancel = button.onlostpointercapture =
    event => key(event.pointerId, 0, false);
  button.oncontextmenu = event => event.preventDefault();
}
const codes = {ArrowUp:265, ArrowDown:264, ArrowLeft:263, ArrowRight:262,
  Space:32, Escape:256, Enter:257, Backspace:259, ControlLeft:341, AltLeft:342, ShiftLeft:340};
for (const type of ["keydown","keyup"]) window.addEventListener(type, event => {
  if (!ci || paused || event.metaKey) return;
  const code = codes[event.code] || (/^(Digit[0-9]|Key[A-Z])$/.test(event.code)
    ? event.code.slice(-1).charCodeAt(0) : 0);
  if (code) {
    event.preventDefault();
    key(event.code, code, type === "keydown");
  }
});
window.addEventListener("blur", release);
pause.onclick = () => {
  release();
  paused = !paused;
  if (paused) {
    ci.pause();
    audio?.suspend().catch(() => {});
  } else {
    ci.resume();
    audio?.resume().catch(() => {});
  }
  statusText.textContent = paused ? "Permainan dijeda" : "DOSBox aktif";
  pause.textContent = paused ? "Lanjut" : "Jeda";
};
document.addEventListener("visibilitychange", () => {
  if (document.hidden && ci && !paused) pause.click();
});
document.querySelector("#reset").onclick = () => location.reload();
window.addEventListener("pagehide", event => {
  release();
  if (event.persisted) return;
  ci?.exit();
  audio?.close();
});

start.onclick = async () => {
  start.disabled = true;
  start.textContent = "Memuat…";
  statusText.textContent = "Menyiapkan DOSBox dari ZIM.";
  try {
    if (window.AudioContext) {
      audio = new AudioContext();
      audio.resume().catch(() => {});
    }
    await new Promise((resolve, reject) => {
      const script = document.createElement("script");
      script.src = new URL("emulators.js", runtime);
      script.onload = resolve;
      script.onerror = reject;
      document.head.append(script);
    });
    emulators.pathPrefix = runtime.href;
    const response = await fetch("./game.jsdos");
    if (!response.ok) throw Error("Bundle missing");
    ci = await emulators.dosboxWorker(new Uint8Array(await response.arrayBuffer()));
    resize(ci.width(), ci.height());
    const events = ci.events();
    events.onFrameSize(resize);
    events.onFrame(render);
    events.onSoundPush(sound);
    events.onExit(() => {
      release();
      ci = null;
      audio?.close();
      audio = null;
      pause.disabled = true;
      statusText.textContent = "DOSBox berhenti. Tekan Muat ulang untuk kembali.";
    });
    start.hidden = true;
    pause.disabled = false;
    statusText.textContent = "DOSBox aktif";
    if (document.hidden) pause.click();
  } catch (error) {
    audio?.close();
    start.hidden = true;
    statusText.textContent = "Gagal memuat DOS. Coba Kiwix Serve di Chrome.";
    console.error(error);
  }
};
