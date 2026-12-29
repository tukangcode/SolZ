const board = document.querySelector(".board");
const status = document.querySelector("#status");
const tiles = ["♒", "✸", "◉", "✦"];
let first, pairs, moves, timer;
function update() {
  status.textContent = (pairs === 4 ? "Selesai!" : pairs + " / 4 pasang") + " · " + moves + " langkah";
}
function start() {
  clearTimeout(timer);
  timer = first = null;
  pairs = moves = 0;
  update();
  board.replaceChildren();
  const deck = [...tiles, ...tiles];
  for (let i = deck.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [deck[i], deck[j]] = [deck[j], deck[i]];
  }
  deck.forEach((symbol, i) => {
    const b = document.createElement("button");
    b.textContent = "?";
    b.setAttribute("aria-label", "Kartu " + (i + 1));
    board.append(b);
    b.onclick = () => {
      if (timer || first === b || b.disabled) return;
      b.className = "open";
      b.textContent = symbol;
      b.setAttribute("aria-label", "Kartu " + (i + 1) + " " + symbol);
      if (!first) { first = b; return; }
      const pair = [first, b];
      moves++;
      if (first.textContent === symbol) {
        pairs++;
        for (const card of pair) {
          card.className = "pair";
          card.disabled = true;
        }
      } else {
        timer = setTimeout(() => {
          for (const card of pair) {
            card.className = "";
            card.textContent = "?";
            card.setAttribute("aria-label", card.getAttribute("aria-label").split(" ").slice(0, 2).join(" "));
          }
          timer = null;
        }, 800);
      }
      first = null;
      update();
    };
  });
}
document.querySelector("#again").onclick = start;
start();
