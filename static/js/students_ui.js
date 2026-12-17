// ==========================================================================
// BIOLAB NEBULA — ÉLÈVES & INSCRIPTIONS · LECTURE ET ACTIONS RESPONSIVES
// Les filtres, routes, droits et actions historiques sont conservés.
// ==========================================================================

function studentsRoleInfo() {
  const role = STATE.user?.role || "DIRECTEUR";
  return { role, isIntendant: role === "INTENDANT", isCenseur: role === "CENSEUR" };
}

function studentsSummaryHtml() {
  const { isIntendant, isCenseur } = studentsRoleInfo();
  const active = (STATE.eleves || []).filter((e) => e.statut_actif === "Actif");
  const classes = new Set(active.map((e) => e.classe_id)).size;
  const filles = active.filter((e) => e.sexe === "F").length;
  const garcons = active.filter((e) => e.sexe === "M").length;
  const aJour = active.filter((e) => Number(e.reste_a_payer || 0) <= 0).length;
  const reste = active.reduce((sum, e) => sum + Number(e.reste_a_payer || 0), 0);
  const cards = isCenseur
    ? [["Élèves actifs", active.length, "Dossiers présents", "👥"], ["Classes représentées", classes, "Avec au moins un élève", "🏫"], ["Filles", filles, "Effectif actif", "♀"], ["Garçons", garcons, "Effectif actif", "♂"]]
    : [["Élèves actifs", active.length, "Dossiers présents", "👥"], ["Classes représentées", classes, "Avec au moins un élève", "🏫"], ["Élèves à jour", aJour, "Situation soldée", "✅"], ["Reste à recouvrer", fmtFCFA(reste), "Sur les élèves actifs", "💼"]];
  return `<div class="kpi-grid students-summary ${isIntendant ? "students-summary-intendant" : ""}">${cards.map(([label, value, sub, icon], index) => `<div class="kpi-card ${index === 1 ? "kpi-emerald" : index === 2 ? "kpi-violet" : index === 3 ? "kpi-amber" : ""}"><div><div class="kpi-label">${esc(label)}</div><div class="kpi-value">${esc(value)}</div><div class="kpi-sub">${esc(sub)}</div></div><div class="kpi-icon" aria-hidden="true">${icon}</div></div>`).join("")}</div>`;
}

function ensureStudentsStructure() {
  const view = document.getElementById("app-view");
  const tbody = document.getElementById("eleves-tbody");
  if (!view || !tbody) return null;
  const table = tbody.closest("table");
  const wrap = table?.closest(".table-wrap");
  const card = table?.closest(".card");
  if (!table || !wrap || !card) return null;
  view.classList.add("students-workspace");
  card.classList.add("students-card");
  card.querySelector(".card-header")?.classList.add("students-header");
  card.querySelector(".card-header > div:last-child")?.classList.add("students-header-actions");
  card.querySelector(".form-grid")?.classList.add("students-filters");
  table.classList.add("students-table");
  table.setAttribute("aria-label", "Registre des élèves");
  wrap.classList.add("students-table-wrap");
  let meta = card.querySelector(".students-result-meta");
  if (!meta) {
    meta = document.createElement("div");
    meta.className = "students-result-meta";
    meta.setAttribute("aria-live", "polite");
    wrap.parentNode.insertBefore(meta, wrap);
  }
  let mobile = card.querySelector(".students-mobile-list");
  if (!mobile) {
    mobile = document.createElement("div");
    mobile.className = "students-mobile-list";
    mobile.setAttribute("aria-label", "Cartes des élèves");
    wrap.parentNode.insertBefore(mobile, wrap.nextSibling);
  }
  card.querySelectorAll(".form-group").forEach((group) => {
    const label = group.querySelector("label");
    const control = group.querySelector("input[id], select[id], textarea[id]");
    if (label && control && !label.htmlFor) label.htmlFor = control.id;
  });
  return { view, card, table, wrap, meta, mobile };
}

function studentMobileActions(e) {
  const { isIntendant, isCenseur } = studentsRoleInfo();
  return `<div class="student-mobile-actions">
    ${!isCenseur ? `<button type="button" class="btn btn-sm btn-emerald" title="Encaisser un versement" onclick="openQuickPaymentModal(${e.id})">💳 Encaisser</button>` : ""}
    ${!isIntendant ? `<button type="button" class="btn btn-sm btn-primary" title="Historique du parcours scolaire" onclick="openStudentParcoursModal(${e.id})">📜 Parcours</button>` : ""}
    ${!isIntendant ? `<button type="button" class="btn btn-sm btn-outline" title="Photo d’identité" onclick="openStudentPhotoModal(${e.id})">📷 Photo</button>` : ""}
    ${!isIntendant ? `<button type="button" class="btn btn-sm btn-outline" title="Certificat de scolarité officiel" onclick="previewCertificatScolarite(${e.id})">📄 Certificat</button>` : ""}
    ${!isIntendant ? `<button type="button" class="btn btn-sm btn-outline" title="Archiver ou changer le statut" onclick="openArchiverEleveModal(${e.id})">📦 Statut</button>` : ""}
  </div>`;
}

function studentMobileCard(e) {
  const { isCenseur } = studentsRoleInfo();
  const date = e.date_naissance_fr || fmtDateNaissance(e.date_naissance);
  const aJour = Number(e.reste_a_payer || 0) <= 0;
  return `<article class="student-mobile-card ${e.statut_actif !== "Actif" ? "is-archived" : ""}">
    <div class="student-mobile-top"><code>${esc(e.matricule)}</code><span class="badge badge-blue">${esc(e.classe_nom || "—")}</span></div>
    <h3>${esc(e.nom)} ${esc(e.prenom)}</h3>
    <div class="student-mobile-birth">${esc(date)} · ${esc(e.sexe)} · ${esc(e.lieu_naissance || "—")}</div>
    <div class="student-mobile-badges"><span class="badge badge-slate">${esc(e.regime_tarifaire || "—")}</span>${e.statut_pedagogique === "Redoublant" ? `<span class="badge badge-amber">Redoublant</span>` : ""}${e.est_edi ? `<span class="badge badge-red">EDI</span>` : ""}${e.statut_actif !== "Actif" ? `<span class="badge badge-red">${esc(e.statut_actif)}</span>` : ""}</div>
    <div class="student-mobile-details"><div><span>Parent / contact</span><strong>${esc(e.parent_nom || "—")}</strong><small>${esc(e.parent_telephone || "—")} · ${esc(e.parent_localite || "—")}</small></div>${isCenseur ? "" : `<div><span>Situation financière</span><strong class="${aJour ? "is-paid" : "is-due"}">${aJour ? "À jour" : `Reste ${fmtFCFA(e.reste_a_payer)}`}</strong><small>Payé : ${fmtFCFA(e.total_paye)} / ${fmtFCFA(e.total_frais_du)}</small></div>`}</div>
    ${studentMobileActions(e)}
  </article>`;
}

function enhanceStudentsFilterResults() {
  const structure = ensureStudentsStructure();
  if (!structure) return;
  const { table, meta, mobile } = structure;
  const rows = window._lastFilteredEleves || [];
  const headers = [...table.querySelectorAll("thead th")].map((th) => th.textContent.trim());
  table.dataset.columns = String(headers.length);
  table.querySelectorAll("tbody tr").forEach((row) => {
    [...row.children].forEach((cell, index) => {
      if (!cell.hasAttribute("colspan")) cell.dataset.label = headers[index] || `Champ ${index + 1}`;
    });
  });
  const total = (STATE.eleves || []).length;
  meta.textContent = `${rows.length} élève(s) affiché(s) sur ${total} dossier(s)`;
  mobile.innerHTML = rows.length ? rows.map(studentMobileCard).join("") : `<div class="students-empty-state"><span aria-hidden="true">🔎</span><strong>Aucun élève ne correspond à ces critères</strong><p>Modifiez la recherche ou réinitialisez les filtres pour retrouver des dossiers.</p></div>`;
}

function enhanceStudentsPage() {
  const structure = ensureStudentsStructure();
  if (!structure) return;
  const { view, card } = structure;
  const { isIntendant } = studentsRoleInfo();
  if (!isIntendant && !view.querySelector(".students-summary")) card.insertAdjacentHTML("beforebegin", studentsSummaryHtml());
  if (isIntendant) view.querySelector(".kpi-grid")?.classList.add("students-summary", "students-summary-intendant");
  enhanceStudentsFilterResults();
}

(function wrapStudentsRenderers() {
  if (typeof window.filterElevesTable === "function") {
    const originalFilter = window.filterElevesTable;
    window.filterElevesTable = function wrappedStudentsFilter(...args) {
      const result = originalFilter.apply(this, args);
      enhanceStudentsFilterResults();
      return result;
    };
  }
  if (typeof window.renderEleves === "function") {
    const originalRender = window.renderEleves;
    window.renderEleves = async function wrappedStudentsRender(view) {
      await originalRender(view);
      enhanceStudentsPage();
    };
  }
})();
