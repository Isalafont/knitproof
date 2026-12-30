// Confort seulement : la page marche sans ce fichier. Il montre la hauteur proposée dès que
// « Pour qui ? » change, et ouvre le modèle quand un lien mène à l’un de ses champs.
const size = document.getElementById("size");
const height = document.getElementById("height");
const heightFor = document.getElementById("height_for");
const heightHelp = document.getElementById("height-help");
const summary = document.getElementById("model-summary");
const model = document.querySelector(".model details");

const proposedFor = (id) =>
  [...size.options].find((option) => option.value === id)?.dataset.height ?? "";

function followSize() {
  const untouched = height.value.trim() === "" || height.value.trim() === proposedFor(heightFor.value);
  if (!untouched) return;
  const chosen = size.selectedOptions[0];
  const proposed = proposedFor(size.value);
  height.value = proposed;
  heightFor.value = size.value;
  heightHelp.textContent = proposed
    ? `Proposée pour : ${chosen.label.toLowerCase()}.`
    : "Laissez vide : knitproof la propose selon « Pour qui ? ».";
  summary.textContent = summary.textContent.replace(
    /^Un bonnet à revers( de [\d,]+\u00a0cm de haut)?/,
    proposed ? `Un bonnet à revers de ${proposed}\u00a0cm de haut` : "Un bonnet à revers",
  );
}

function openTarget() {
  const target = document.getElementById(location.hash.slice(1));
  if (!target) return;
  if (model.contains(target)) model.open = true;
  target.focus();
  target.scrollIntoView({ block: "center" });
}

size.addEventListener("change", followSize);
model.addEventListener("input", (event) => {
  if (event.target.id === "rows") return;
  summary.textContent = "Vous avez changé le modèle proposé.";
});
window.addEventListener("hashchange", openTarget);
document.getElementById("erreurs")?.focus();
openTarget();
