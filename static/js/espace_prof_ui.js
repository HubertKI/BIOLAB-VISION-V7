// ==========================================================================
// BIOLAB NEBULA — ESPACE PROFESSEUR · ONGLETS ACCESSIBLES ET LECTURE MOBILE
// Les attributions, les notes saisies et les règles de calcul restent inchangées.
// ==========================================================================

function centerActiveEspaceProfTab() {
  const tabs = document.querySelector(".espace-prof-tabs");
  const active = tabs?.querySelector(".espace-prof-tab.active");
  if (!tabs || !active || tabs.scrollWidth <= tabs.clientWidth) return;
  tabs.scrollTo({
    left: Math.max(0, active.offsetLeft - (tabs.clientWidth - active.offsetWidth) / 2),
    behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth",
  });
}

function handleEspaceProfTabKeydown(ev) {
  const keys = ["ArrowLeft", "ArrowRight", "Home", "End"];
  if (!keys.includes(ev.key)) return;
  const tabs = [...ev.currentTarget.querySelectorAll(".espace-prof-tab")];
  if (!tabs.length) return;
  const current = Math.max(0, tabs.indexOf(document.activeElement));
  let next = current;
  if (ev.key === "ArrowLeft") next = (current - 1 + tabs.length) % tabs.length;
  if (ev.key === "ArrowRight") next = (current + 1) % tabs.length;
  if (ev.key === "Home") next = 0;
  if (ev.key === "End") next = tabs.length - 1;
  ev.preventDefault();
  window._espaceProfFocusTabId = tabs[next].id;
  tabs[next].click();
}

function enhanceEspaceProfWeeklySchedule(panel) {
  const table = panel.querySelector(".edt-grid-table");
  const wrap = table?.closest(".table-wrap");
  if (!table || !wrap) return;
  table.classList.add("prof-edt-table");
  wrap.classList.add("prof-edt-table-wrap");
  // La grille horaire officielle (petits_plus.js) ajoute déjà son propre indicateur "edt-scroll-hint" :
  // on évite d'en superposer un second.
  const previousHint = wrap.previousElementSibling;
  const hasHint = previousHint?.classList?.contains("table-scroll-hint") || previousHint?.classList?.contains("edt-scroll-hint");
  if (!hasHint) {
    const hint = document.createElement("div");
    hint.className = "table-scroll-hint";
    hint.setAttribute("aria-hidden", "true");
    hint.textContent = "Faites glisser le tableau pour voir toute la semaine →";
    wrap.before(hint);
  }
}

function enhanceEspaceProfPage() {
  const panel = document.getElementById("espace-prof-panel");
  if (panel) enhanceEspaceProfWeeklySchedule(panel);
  const focusTabId = window._espaceProfFocusTabId || "";
  window._espaceProfFocusTabId = "";
  requestAnimationFrame(() => {
    centerActiveEspaceProfTab();
    if (focusTabId) document.getElementById(focusTabId)?.focus({ preventScroll: true });
  });
}

(function wrapEspaceProfRenderer() {
  const original = window.renderEspaceProf;
  if (typeof original !== "function") return;
  window.renderEspaceProf = async function wrappedRenderEspaceProf(view) {
    await original.apply(this, arguments);
    enhanceEspaceProfPage();
  };
})();
