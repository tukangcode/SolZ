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
