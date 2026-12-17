// ==========================================================================
// BIOLAB NEBULA — SYNCHRONISATION · LECTURE MOBILE DU JOURNAL
// Les fichiers .biolab, la fusion sécurisée et les règles de signature
// restent strictement inchangés : seule la présentation est enrichie.
// ==========================================================================

function syncJournalMobileCard(h) {
  return `<article class="sync-journal-mobile-card">
    <div class="sync-journal-mobile-top"><strong>${esc(h.auteur_nom)}</strong><span class="badge ${h.canal.includes("Wi-Fi") ? "badge-green" : "badge-amber"}">${esc(h.canal)}</span></div>
    <div class="sync-journal-mobile-meta"><span class="badge badge-blue">${esc(h.auteur_role)}</span><span>${esc(h.horodatage)}</span></div>
    <div class="sync-journal-mobile-details"><div><span>Notes mises à jour</span><strong>${h.nb_notes_maj || 0}</strong></div><div><span>Validé par</span><strong>${esc(h.importe_par)}</strong></div></div>
    ${h.details ? `<div class="sync-journal-mobile-note">${esc(h.details)}</div>` : ""}
  </article>`;
}

function enhanceSyncPage(view) {
  const table = view.querySelector("table.data-table");
  const wrap = table?.closest(".table-wrap");
  if (table && wrap) {
    table.classList.add("sync-journal-table");
    wrap.classList.add("sync-journal-table-wrap");
    let mobile = view.querySelector(".sync-journal-mobile-list");
    if (!mobile) {
      mobile = document.createElement("div");
      mobile.className = "sync-journal-mobile-list";
      wrap.after(mobile);
    }
    const historique = (window._lastSyncInfo && window._lastSyncInfo.historique) || [];
    mobile.innerHTML = historique.length
      ? historique.map(syncJournalMobileCard).join("")
      : `<div class="sync-journal-empty">Aucune synchronisation enregistrée pour le moment.</div>`;
  }
  const mergeRow = document.getElementById("central-merge-files")?.closest('div[style*="flex-wrap:wrap"]');
  mergeRow?.classList.add("sync-merge-row");
}

(function wrapSyncRenderer() {
  const original = window.renderSync;
  if (typeof original !== "function") return;
  window.renderSync = async function wrappedRenderSync(view) {
    await original.apply(this, arguments);
    enhanceSyncPage(view);
  };
})();
