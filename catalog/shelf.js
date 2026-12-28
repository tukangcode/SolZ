const search = document.querySelector("input");
const cards = [...document.querySelectorAll("li")];
const empty = document.querySelector("[role=status]");
function filter() {
  const query = search.value.trim().toLocaleLowerCase();
  for (const card of cards)
    card.hidden = !card.querySelector(".info").textContent.toLocaleLowerCase().includes(query);
  empty.hidden = cards.some(card => !card.hidden);
}
search.closest("label").hidden = false;
search.addEventListener("input", filter);
window.addEventListener("pageshow", filter);
filter();

// Recover an error before defer ran, or a temporary first-read failure in Kiwix.
for (const img of document.querySelectorAll("img[data-file]")) {
  let tries = 0;
  function retry() {
    if (tries === 2) {
      img.hidden = true;
      img.style.display = "none";
      return;
    }
    const delay = [200, 900][tries++];
    setTimeout(() => { img.src = img.dataset.file; }, delay);
  }
  img.addEventListener("error", retry);
  if (img.complete && !img.naturalWidth) retry();
}
