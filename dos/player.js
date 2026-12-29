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

// The DOS mouse uses normalized coordinates and left, right, middle buttons.
// Track the owner so another finger on the pad cannot release a drag.
let mouseOwner = null, mouseButtons = 0;
function setMouseButtons(mask) {
  for (let i = 0; i < 3; i++) {
    const bit = 1 << i;
    if ((mouseButtons ^ mask) & bit) ci.sendMouseButton(i, !!(mask & bit));
  }
  mouseButtons = mask;
}

function releaseMouse() {
  setMouseButtons(0);
  mouseOwner = null;
}

function mouse(event) {
  if (!ci || paused || (mouseOwner !== null && mouseOwner !== event.pointerId)) return;
  if (event.type === "pointerdown") {
    if (!(event.buttons & 7)) return;
    event.preventDefault();
    canvas.setPointerCapture(event.pointerId);
    mouseOwner = event.pointerId;
  }
  if (mouseOwner === null && (event.buttons || event.pointerType === "touch")) return;
  const rect = canvas.getBoundingClientRect();
  const clamp = value => Math.max(0, Math.min(1, value));
  ci.sendMouseMotion(clamp((event.clientX - rect.left) / rect.width),
                     clamp((event.clientY - rect.top) / rect.height));
  setMouseButtons(event.buttons & 7);
  if (event.type === "pointerup") mouseOwner = null;
}
canvas.onpointerdown = canvas.onpointermove = canvas.onpointerup = mouse;
canvas.onpointercancel = canvas.onlostpointercapture = event => {
  if (mouseOwner === event.pointerId) releaseMouse();
};
canvas.oncontextmenu = event => event.preventDefault();

function release() {
  releaseMouse();
  for (const id of [...pressed.keys()]) key(id, 0, false);
}

for (const button of buttons) {
  button.onpointerdown = event => {
    event.preventDefault();
    // A WebView can reuse a pointer ID after an interrupted gesture.
    key(event.pointerId, 0, false);
    button.setPointerCapture(event.pointerId);
    key(event.pointerId, Number(button.dataset.key), true);
  };
  button.onlostpointercapture = event => key(event.pointerId, 0, false);
  button.oncontextmenu = event => event.preventDefault();
}
for (const type of ["pointerup", "pointercancel"]) window.addEventListener(type, event => {
  key(event.pointerId, 0, false);
  if (mouseOwner === event.pointerId) releaseMouse();
});
const codes = {ArrowUp:265, ArrowDown:264, ArrowLeft:263, ArrowRight:262,
  Space:32, Escape:256, Enter:257, Backspace:259, ControlLeft:341, AltLeft:342, ShiftLeft:340,
  ControlRight:345, AltRight:346, ShiftRight:344, Insert:260, Delete:261,
  PageUp:266, PageDown:267, Home:268, End:269};
for (let i = 1; i <= 12; i++) codes["F" + i] = 289 + i;
for (const type of ["keydown","keyup"]) window.addEventListener(type, event => {
  if (!ci || paused || (event.metaKey && type === "keydown")) return;
  // Recover from a lost physical modifier keyup on focus changes.
  if (type === "keydown") {
    for (const mod of ["Alt", "Control", "Shift"]) {
      if (event.getModifierState(mod)) continue;
      for (const side of ["Left", "Right"]) {
        if (pressed.has(mod + side)) key(mod + side, 0, false);
      }
    }
  }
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
