"use strict";
const stage = document.querySelector("#stage");
const statusText = document.querySelector("[role=status]");
const start = document.querySelector("#start");
const runtime = new URL("../../ruffle/", document.baseURI);
const movie = new URL(document.querySelector("main").dataset.movie, document.baseURI);

document.querySelector("#reset").onclick = () => location.reload();
start.onclick = async () => {
  start.disabled = true;
  start.textContent = "Memuat…";
  statusText.textContent = "Menyiapkan Ruffle dari arsip.";
  window.RufflePlayer = {config: {
    publicPath: runtime.href, polyfills: false, autoplay: "on", allowScriptAccess: false,
    openUrlMode: "deny", allowNetworking: "internal", unmuteOverlay: "visible",
  }};
  try {
    await new Promise((resolve, reject) => {
      const script = document.createElement("script");
      script.src = new URL("ruffle.js", runtime).href;
      script.onload = resolve;
      script.onerror = reject;
      document.head.append(script);
    });
    const player = window.RufflePlayer.newest().createPlayer();
    stage.replaceChildren(player);
    player.addEventListener("loadedmetadata", () => {
      statusText.textContent = "Ruffle · " + player.ruffle().metadata.width + " × " + player.ruffle().metadata.height;
      stage.dataset.ready = "yes";
    });
    await player.ruffle().load({url: movie.href, base: new URL(".", movie).href});
  } catch (error) {
    statusText.textContent = "Gagal memuat Flash. Coba muat ulang atau buka melalui Kiwix Serve di Chrome.";
    console.error(error);
  }
};
