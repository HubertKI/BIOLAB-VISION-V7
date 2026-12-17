// ==========================================================================
// BIOLAB NEBULA — LISTES & FICHES ALPHABÉTIQUES · LECTURE MOBILE
// Partagé avec l'onglet « Vérification » de Notes & Bulletins.
// Les calculs, les colonnes réglementaires et l'impression officielle
// restent strictement inchangés : seule la présentation est enrichie.
// ==========================================================================

function ficheClasseMobileCard(e) {
  return `<article class="fiche-classe-mobile-card">
    <div class="fiche-classe-mobile-top"><strong>${esc(e.nom)} ${esc(e.prenom)}</strong><span class="badge ${e.sexe === 'F' ? 'badge-sky' : 'badge-slate'}">${esc(e.sexe)}</span></div>
    <div class="fiche-classe-mobile-birth">Né(e) le ${esc(fmtDateNaissance(e.date_naissance || e.date_naissance_fr))}</div>
    <div class="fiche-classe-mobile-notes">
      <div><span>Note 1</span><strong>${esc(e.note1 || "—")}</strong></div>
      <div><span>Note 2</span><strong>${esc(e.note2 || "—")}</strong></div>
      <div><span>Note 3</span><strong>${esc(e.note3 || "—")}</strong></div>
      <div><span>Compo</span><strong>${esc(e.compo || "—")}</strong></div>
    </div>
  </article>`;
}

function enhanceFicheClasseContainer(container) {
  if (!container) return;
  const table = container.querySelector("table.data-table");
  const wrap = table?.closest(".table-wrap");
  if (!table || !wrap) return;
  table.classList.add("fiche-classe-table");
  wrap.classList.add("fiche-classe-table-wrap");
  const toolbar = container.querySelector(':scope > div[style*="justify-content:space-between"]');
  toolbar?.classList.add("fiche-classe-toolbar");

  const data = window._lastFicheClasseData;
  const eleves = data?.eleves || [];
  let mobile = container.querySelector(".fiche-classe-mobile-list");
  if (!mobile) {
    mobile = document.createElement("div");
    mobile.className = "fiche-classe-mobile-list";
    wrap.after(mobile);
  }
  mobile.innerHTML = eleves.length
    ? eleves.map(ficheClasseMobileCard).join("")
    : `<div class="fiche-classe-empty">Aucun élève inscrit dans cette classe.</div>`;
}

(function wrapListesRenderers() {
  if (typeof window.renderListeVerificationTab === "function") {
    const original = window.renderListeVerificationTab;
    window.renderListeVerificationTab = async function wrappedRenderListeVerification(container, ...rest) {
      await original.call(this, container, ...rest);
      enhanceFicheClasseContainer(container);
    };
  }
})();
