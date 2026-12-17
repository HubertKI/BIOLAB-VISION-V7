// ==========================================================================
// BIOLAB NEBULA — TABLEAU DE BORD · LECTURE RESPONSIVE DES TABLEAUX
// Les calculs, les données et les actions existantes sont conservés.
// Se branche après pilotage_v78.js pour inclure l'encart d'alertes.
// ==========================================================================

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
  };
})();
