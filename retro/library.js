"use strict";

// One modal pauses the game for saves, restores and portable backups.
const libraryButton = byId("library");
const slotNames = ["Otomatis", "Slot 1", "Slot 2", "Slot 3"];
const rows = [];
let resumeOnClose = false, busy = false, downloadURL = null;

function clock(time) {
  return new Date(time).toLocaleTimeString("id-ID", {hour:"2-digit", minute:"2-digit"});
}
function dateLabel(time) {
  const date = new Date(time).toLocaleDateString("id-ID", {day:"numeric", month:"short"});
  return date + " · " + clock(time);
}
function message(text) {
  byId("message").textContent = text;
}
function renderSlots() {
  const latest = privateBios ? -1 : saves.latest();
  if (!ready) {
    start.textContent = latest < 0 ? "▶ Mainkan" : "▶ Lanjutkan";
    byId("new").hidden = latest < 0;
    byId("last").textContent = latest < 0 ? "SolZ · " + document.body.dataset.rom.split(".").pop().toUpperCase()
      : slotNames[latest] + " · " + dateLabel(saves.slots[latest].time);
  }
  const session = saves.storage === "session";
  byId("policy").textContent = session
    ? "Hanya sesi ini. Ekspor simpanan sebelum keluar."
    : "Otomatis tiap 30 detik saat bermain, saat jeda dan saat pindah aplikasi.";
  rows.forEach((row, slot) => {
    const save = saves.slots[slot];
    row.querySelector("small").textContent = save ? dateLabel(save.time) : "Kosong";
    row.querySelector(".write").hidden = !slot || !stateSize;
    row.querySelector(".read").disabled = !save || (ready && !stateSize) || !byId("retry").hidden;
    row.querySelector(".send").disabled = !save;
  });
  byId("export").hidden = !stateSize;
  byId("rows").hidden = !!privateBios;
  byId("import").hidden = !!privateBios;
  if (ps1) byId("card").hidden = !ready;
  if (privateBios) byId("policy").textContent = saves.db
    ? "BIOS pribadi aktif. Simpan progres lewat menu game."
    : "Hanya sesi ini. Ekspor kartu sebelum keluar.";
  byId("reset").hidden = !ready;
}
function clearTransfer() {
  if (downloadURL) URL.revokeObjectURL(downloadURL);
  downloadURL = null;
  byId("file").value = "";
  byId("code").value = "";
  byId("alternate").open = false;
  byId("alternate").hidden = false;
  byId("download").removeAttribute("href");
}
function panel(id, title) {
  for (const name of ["list", "transfer", "confirm"]) byId(name).hidden = id !== name;
  byId("heading").textContent = title;
  message("");
  dialog.scrollTop = 0;
}
function showList() {
  clearTransfer();
  renderSlots();
  panel("list", "Simpanan");
}
function openLibrary() {
  resumeOnClose = ready && !player.paused;
  if (resumeOnClose) setPaused(true);
  showList();
  dialog.showModal();
}
function closeLibrary() {
  if (busy) return;
  dialog.close();
  clearTransfer();
  if (resumeOnClose && !document.hidden) setPaused(false);
  resumeOnClose = false;
}
dialog.oncancel = e => { e.preventDefault(); closeLibrary(); };
byId("close").onclick = closeLibrary;
byId("cancel").onclick = showList;
libraryButton.onclick = openLibrary;

async function runAction(action) {
  if (busy) return;
  busy = true;
  dialog.inert = true;
  try {
    await action();
  } catch (error) {
    if (dialog.open) message(error.message);
    else note(error.message);
  } finally {
    busy = false;
    dialog.inert = false;
  }
}

function confirmAction(question, label, action, back = showList) {
  panel("confirm", "Konfirmasi");
  byId("question").textContent = question;
  byId("yes").textContent = label;
  byId("yes").onclick = action;
  byId("no").onclick = back;
  byId("no").focus();
}

function saveTo(slot, bytes) {
  const commit = () => runAction(async () => {
    const durable = await saves.write(slot, bytes);
    showList();
    message(slotNames[slot] + (durable ? " tersimpan." : " hanya tersimpan untuk sesi ini."));
  });
  if (saves.slots[slot])
    confirmAction("Ganti simpanan di " + slotNames[slot] + "?", "Ganti", commit);
  else return commit();
}

function playSlot(slot) {
  try {
    if (privateBios && slot >= 0) throw Error("Gunakan memory card dengan BIOS pribadi.");
    const bytes = slot < 0 ? null : saves.decode(saves.slots[slot].text).state;
    if (ready) {
      restore(bytes);
      resumeOnClose = false;
      closeLibrary();
      statusText.textContent = slotNames[slot] + " dimuat";
    } else {
      if (dialog.open) closeLibrary();
      launch(bytes);
    }
  } catch (error) {
    if (dialog.open) message(error.message); else note(error.message);
  }
}

function exportText(text) {
  clearTransfer();
  panel("transfer", "Ekspor simpanan");
  byId("receive").hidden = true;
  byId("apply").hidden = true;
  byId("copy").hidden = false;
  byId("code").readOnly = true;
  byId("code").value = text;
  byId("help").textContent = "Unduh file untuk dipindahkan ke perangkat lain. Jika unduhan diblokir, salin seluruh teks cadangan.";
  downloadURL = URL.createObjectURL(new Blob([text], {type:"application/octet-stream"}));
  const link = byId("download");
  link.hidden = false;
  link.href = downloadURL;
  link.textContent = "Unduh .solzsave";
  link.download = "SolZ-" + saves.core + "-" + saves.rom.slice(0, 10) + "-" + Date.now() + ".solzsave";
}

byId("copy").onclick = async () => {
  const code = byId("code");
  code.focus();
  code.select();
  try {
    await navigator.clipboard.writeText(code.value);
    message("Teks cadangan disalin.");
  } catch { message("Teks sudah dipilih. Gunakan Salin di perangkat."); }
};
byId("export").onclick = () => runAction(() => exportText(saves.encode(snapshot())));
byId("import").onclick = () => {
  clearTransfer();
  panel("transfer", "Impor simpanan");
  byId("help").textContent = "Gunakan cadangan tepercaya dari game dan versi emulator yang sama. Setelah impor, pilih Muat.";
  byId("receive").hidden = false;
  byId("apply").hidden = false;
  byId("download").hidden = true;
  byId("copy").hidden = true;
  byId("code").readOnly = false;
  byId("code").maxLength = saves.fileLimit;
  byId("target").value = String(Math.max(1, saves.slots.findIndex((row, i) => i > 0 && !row)));
};
byId("file").onchange = () => { byId("code").value = ""; };
byId("code").oninput = () => { byId("file").value = ""; };
byId("apply").onclick = async () => {
  const slot = Number(byId("target").value);
  const file = byId("file").files[0];
  if (file && file.size > saves.fileLimit) return message("File terlalu besar.");
  let bytes;
  await runAction(async () => {
    const text = file ? await file.text() : byId("code").value.trim();
    if (!text) throw Error("Pilih file atau tempel teks cadangan.");
    const decoded = saves.decode(text);
    if (stateSize && decoded.state.length !== stateSize) throw Error("Ukuran snapshot tidak cocok.");
    bytes = decoded.state;
  });
  if (bytes && dialog.open) saveTo(slot, bytes);
};

slotNames.forEach((name, slot) => {
  const row = byId("slot").content.firstElementChild.cloneNode(true);
  row.dataset.slot = slot;
  row.querySelector("b").textContent = name;
  row.querySelector(".write").onclick = () => {
    try { saveTo(slot, snapshot()); } catch (error) { message(error.message); }
  };
  row.querySelector(".read").onclick = () => {
    if (ready && engaged) {
      confirmAction("Muat " + name + "? Progres yang belum disimpan akan hilang.",
        "Muat", () => playSlot(slot));
    } else playSlot(slot);
  };
  row.querySelector(".send").onclick = () => exportText(saves.slots[slot].text);
  byId("rows").appendChild(row);
  rows.push(row);
});

async function leave(action) {
  if (!ready) return action();
  setPaused(true);
  if (!engaged || ((stateSize || privateBios) && await checkpoint(true))) {
    engaged = false;
    return action();
  }
  if (!dialog.open) openLibrary();
  confirmAction("Progres belum tersimpan permanen. Kembali ke simpanan untuk ekspor, atau keluar sekarang?",
    "Keluar", action);
}
byId("reset").onclick = () => leave(() => location.reload());
// Kiwix rewrites collection links to /viewer#… and handles clicks in its
// parent frame. Let it navigate once, after the snapshot has been committed.
let returning = false;
byId("back").onclick = event => {
  if (!ready || returning || event.ctrlKey || event.metaKey || event.shiftKey) return;
  event.preventDefault();
  event.stopPropagation();
  leave(() => {
    returning = true;
    byId("back").click();
    returning = false;
  });
};
byId("download").onclick = event => event.stopPropagation();
if (ps1) setupCard();

start.onclick = () => playSlot(saves.latest());
byId("new").onclick = () => {
  openLibrary();
  confirmAction("Mulai dari awal? Setelah bermain, simpanan otomatis akan diganti. Slot manual tetap ada.",
    "Mulai baru", () => playSlot(-1), closeLibrary);
};
saves.open().then(() => {
  renderSlots();
  start.disabled = false;
  libraryButton.disabled = false;
  statusText.textContent = "Siap dimainkan";
  // Storage opens asynchronously. Keep its status separate from validation
  // and audio feedback, including when a reader refuses persistent storage.
  const warnings = [];
  if (saves.storage === "session") warnings.push("Penyimpanan sementara. Ekspor sebelum keluar.");
  if (saves.damaged) warnings.push("Ada simpanan yang tidak bisa dibaca. Coba pulihkan dari cadangan.");
  byId("storageNotice").textContent = warnings.join(" ");
});
