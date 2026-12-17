// ==========================================================================
// BIOLAB NEBULA — TABLEAU DE BORD · LECTURE RESPONSIVE DES TABLEAUX
// Les calculs, les données et les actions existantes sont conservés.
// Se branche après pilotage_v78.js pour inclure l'encart d'alertes.
// ==========================================================================

function renderBackupBanner(info) {
  if (info === undefined) return "";
  if (!info) {
    return `<div class="pl-alert-card rouge" id="dash-backup-banner">🛡️ <div><strong>Aucune sauvegarde locale trouvée.</strong> Créez-en une dès maintenant depuis <em>Paramètres › Sauvegardes</em>.</div><button class="btn btn-primary" onclick="navigateTo('parametres');STATE.paramSubtab='sauvegarde'">Aller aux sauvegardes →</button></div>`;
  }
  const jours = info.jours;
  const etat = jours >= 7 ? "rouge" : jours >= 2 ? "ambre" : "vert";
  const icone = etat === "vert" ? "✅" : etat === "ambre" ? "🛡️" : "⚠️";
  const phrase = jours <= 0
    ? "Dernière sauvegarde : aujourd'hui."
    : jours === 1
    ? "Dernière sauvegarde : hier."
    : `Dernière sauvegarde il y a ${jours} jours.`;
  const conseil = etat === "rouge"
    ? " Pensez à en créer une nouvelle sans tarder."
    : etat === "ambre"
    ? " Une sauvegarde récente reste recommandée."
    : "";
  return `<div class="pl-alert-card ${etat}" id="dash-backup-banner">${icone} <div><strong>${esc(phrase)}</strong>${esc(conseil)} <span style="opacity:.8;">(${esc(info.filename)}, ${esc(info.modified_at)})</span></div>${etat !== "vert" ? `<button class="btn btn-outline" onclick="navigateTo('parametres');STATE.paramSubtab='sauvegarde'">Voir les sauvegardes →</button>` : ""}</div>`;
}

function enhanceDashboardTables(view) {
  const tables = view.querySelectorAll("table.data-table");
  tables.forEach((table) => {
    const wrap = table.closest(".table-wrap");
    if (!wrap) return;
    table.classList.add("dashboard-table");
    wrap.classList.add("dashboard-table-wrap");
    const headers = [...table.querySelectorAll("thead th")].map((th) => th.textContent.trim());
    table.querySelectorAll("tbody tr").forEach((row) => {
      [...row.children].forEach((cell, index) => {
        if (!cell.hasAttribute("colspan")) cell.dataset.label = headers[index] || `Champ ${index + 1}`;
      });
    });
  });
}

(function wrapDashboardRenderer() {
  const original = window.renderNebulaDashboard;
  if (typeof original !== "function") return;
  window.renderNebulaDashboard = async function renderAccessibleNebulaDashboard(view) {
    await original.apply(this, arguments);
    enhanceDashboardTables(view);
    const backupHtml = renderBackupBanner(window._lastDashboardData?.derniere_sauvegarde);
    if (backupHtml) view.insertAdjacentHTML("afterbegin", backupHtml);
  };
})();
