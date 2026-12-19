// ==========================================================================
// BIOLAB NEBULA — MODE FORMATION · BANDEAU D'ALERTE PERMANENT
// Affiche un repère visuel impossible à manquer lorsque le serveur tourne
// avec --formation (base d'entraînement séparée). N'affecte aucun droit,
// aucune règle de calcul et aucune route : lecture seule de STATE.modeFormation.
// ==========================================================================

function updateTrainingModeBanner() {
  const banner = document.getElementById("training-mode-banner");
  const brand = document.getElementById("sb-school-name");
  const active = Boolean(STATE.modeFormation);
  if (banner) banner.style.display = active ? "flex" : "none";
  document.body.classList.toggle("training-mode-active", active);
  if (brand) {
    const base = brand.dataset.baseText || brand.textContent;
    brand.dataset.baseText = base;
    brand.textContent = active ? `${base} · FORMATION` : base;
  }
}

(function wrapBootstrapForTrainingBanner() {
  const original = window.bootstrapApp;
  if (typeof original !== "function") return;
  window.bootstrapApp = async function wrappedBootstrapWithTrainingBanner(...args) {
    const result = await original.apply(this, args);
    updateTrainingModeBanner();
    return result;
  };
})();
