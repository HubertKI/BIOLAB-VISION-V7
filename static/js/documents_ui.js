// ==========================================================================
// BIOLAB NEBULA — DOCUMENTS · GÉNÉRATEURS, DPEPS ET ARCHIVES
// Les modèles officiels, les routes et les fonctions d'impression sont conservés.
// ==========================================================================

function centerActiveDocumentsTab() {
  const tabs = document.querySelector(".documents-tabs");
  const active = tabs?.querySelector(".documents-tab.active");
  if (!tabs || !active || tabs.scrollWidth <= tabs.clientWidth) return;
  tabs.scrollTo({
    left: Math.max(0, active.offsetLeft - (tabs.clientWidth - active.offsetWidth) / 2),
    behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth",
  });
}

function handleDocumentsTabKeydown(ev) {
  const keys = ["ArrowLeft", "ArrowRight", "Home", "End"];
  if (!keys.includes(ev.key)) return;
  const tabs = [...ev.currentTarget.querySelectorAll(".documents-tab")];
  if (!tabs.length) return;
  const current = Math.max(0, tabs.indexOf(document.activeElement));
  let next = current;
  if (ev.key === "ArrowLeft") next = (current - 1 + tabs.length) % tabs.length;
  if (ev.key === "ArrowRight") next = (current + 1) % tabs.length;
  if (ev.key === "Home") next = 0;
  if (ev.key === "End") next = tabs.length - 1;
  ev.preventDefault();
  window._documentsFocusTabId = tabs[next].id;
  tabs[next].click();
}

function finishDocumentsRender() {
  const focusTabId = window._documentsFocusTabId || "";
  window._documentsFocusTabId = "";
  requestAnimationFrame(() => {
    centerActiveDocumentsTab();
    if (focusTabId) document.getElementById(focusTabId)?.focus({ preventScroll: true });
  });
}

function documentsClassSummaryHtml(classe) {
  if (!classe) return `<div class="documents-class-empty">Aucune classe disponible.</div>`;
  return `
    <div class="documents-selected-class">
      <div class="documents-selected-class-heading"><span class="documents-selected-class-icon" aria-hidden="true">🏫</span><div><strong>${esc(classe.nom)}</strong><span>${esc(classe.serie || "Général")} · ${esc(classe.salle || "Salle non renseignée")}</span></div></div>
      <div class="documents-selected-class-facts"><span><strong>${Number(classe.nb_eleves || 0)}</strong> élève(s)</span><span><strong>${Number(classe.nb_matieres || 0)}</strong> discipline(s)</span></div>
      <div class="documents-selected-class-pp">Professeur principal : <strong>${esc(classe.pp_nom || "Non assigné")}</strong></div>
    </div>`;
}

function updateDocumentsClassSummary() {
  const select = document.getElementById("doc-classe-sel");
  const host = document.getElementById("documents-class-summary");
  if (!select || !host) return;
  const classe = (STATE.classes || []).find((c) => c.id === Number(select.value));
  STATE.selectedClasseId = Number(select.value || 0) || null;
  host.innerHTML = documentsClassSummaryHtml(classe);
}

function renderDocumentsGenerator(classes, selectedClass) {
  const hasClasses = classes.length > 0;
  const disabled = hasClasses ? "" : "disabled";
  return `
    <div class="documents-generator-layout">
      <section class="documents-class-picker-panel">
        <div class="documents-panel-heading"><div><h3>Classe cible</h3><p>Les documents sont générés pour la classe choisie.</p></div></div>
        <div class="form-group"><label for="doc-classe-sel">Sélectionner une classe</label><select id="doc-classe-sel" class="input" onchange="updateDocumentsClassSummary()" ${disabled}>${classes.map((c) => `<option value="${c.id}" ${c.id === Number(selectedClass?.id) ? "selected" : ""}>${esc(c.nom)} — ${esc(c.serie || "Général")} (${Number(c.nb_eleves || 0)} élève(s))</option>`).join("")}</select></div>
        <div id="documents-class-summary">${documentsClassSummaryHtml(selectedClass)}</div>
        <div class="documents-generator-note"><strong>Besoin d’un certificat individuel ?</strong><span>Ouvrez le dossier de l’élève dans <em>Dossiers Élèves &amp; Inscriptions</em>.</span><button type="button" class="btn btn-sm btn-outline" onclick="navigateTo('eleves')">Voir les dossiers élèves</button></div>
      </section>
      <section class="documents-actions-panel">
        <div class="documents-panel-heading"><div><h3>Documents par classe</h3><p>Choisissez un modèle pour ouvrir son aperçu avant impression.</p></div></div>
        <div class="documents-action-grid">
          <article class="documents-action-card featured"><div class="documents-action-card-heading"><span class="documents-action-icon" aria-hidden="true">📝</span><div><h4>Fiche de notes vierge</h4><p>Liste alphabétique avec les colonnes de saisie officielles.</p></div></div><button type="button" class="btn btn-primary" onclick="previewFicheNotesViergeDirect()" ${disabled}>Ouvrir l’aperçu</button></article>
          <article class="documents-action-card"><div class="documents-action-card-heading"><span class="documents-action-icon" aria-hidden="true">✅</span><div><h4>Fiche avec notes</h4><p>Retrouvez les notes pré-remplies pour la vérification en classe.</p></div></div><button type="button" class="btn btn-outline" onclick="openListeVerificationClasse(document.getElementById('doc-classe-sel').value)" ${disabled}>Ouvrir la fiche</button></article>
          <article class="documents-action-card"><div class="documents-action-card-heading"><span class="documents-action-icon" aria-hidden="true">📋</span><div><h4>Liste d’appel</h4><p>La liste hebdomadaire des élèves actifs, prête à imprimer.</p></div></div><button type="button" class="btn btn-outline" onclick="previewListeAppel()" ${disabled}>Générer la liste</button></article>
          <article class="documents-action-card"><div class="documents-action-card-heading"><span class="documents-action-icon" aria-hidden="true">🪪</span><div><h4>Cartes scolaires QR</h4><p>La planche des cartes avec photos et codes QR lorsqu’ils sont disponibles.</p></div></div><button type="button" class="btn btn-outline" onclick="previewCartesScolaires()" ${disabled}>Générer la planche</button></article>
        </div>
      </section>
    </div>`;
}

function documentsStatMobileCard(r, isTotal = false) {
  return `
    <article class="documents-stat-mobile-card ${isTotal ? "is-total" : ""}">
      <div class="documents-stat-mobile-heading"><strong>${esc(isTotal ? "TOTAL ÉTABLISSEMENT" : r.nom)}</strong><span class="badge ${isTotal ? "badge-sky" : "badge-blue"}">${Number(r.total || 0)} élève(s)</span></div>
      <div class="documents-stat-mobile-cycle">${esc(isTotal ? "Synthèse générale" : r.cycle || "Cycle non renseigné")}</div>
      <div class="documents-stat-mobile-grid"><div><span>Filles</span><strong>${Number(r.filles || 0)}</strong></div><div><span>Garçons</span><strong>${Number(r.garcons || 0)}</strong></div><div><span>Redoublants</span><strong>${Number(r.redoublants || 0)}</strong></div><div><span>Affectés État</span><strong>${Number(r.affectes || 0)}</strong></div><div><span>Recrutés</span><strong>${Number(r.recrutes || 0)}</strong></div><div><span>Dont EDI</span><strong class="${Number(r.edi || 0) ? "is-alert" : ""}">${Number(r.edi || 0)}</strong></div></div>
    </article>`;
}

function renderDocumentsStats(rows, tot) {
  return `
    <div class="documents-panel-head"><div><h3>Canevas statistique officiel — DPEPS du Gourma</h3><p>Synthèse réglementaire par classe, sexe et statut des élèves.</p></div><div class="documents-panel-actions"><button type="button" class="btn btn-primary" onclick="previewRapportDPEPS()">🖨️ Version officielle DPEPS</button><button type="button" class="btn btn-outline" onclick="downloadProtectedFile('/api/export/eleves.xlsx', 'Eleves_CEG_Diabo.xlsx')">📥 Fichier Excel</button></div></div>
    <div class="documents-stat-summary"><div><span>Effectif total</span><strong>${tot.total}</strong></div><div><span>Filles</span><strong>${tot.filles}</strong></div><div><span>Garçons</span><strong>${tot.garcons}</strong></div><div><span>Redoublants</span><strong>${tot.redoublants}</strong></div><div><span>Affectés État</span><strong>${tot.affectes}</strong></div><div><span>Dont EDI</span><strong class="${tot.edi ? "is-alert" : ""}">${tot.edi}</strong></div></div>
    <div class="documents-table-heading"><div><h4>Aperçu par classe</h4><p>Les totaux sont repris dans la version officielle imprimable.</p></div><span class="badge badge-sky">${rows.length} classe(s)</span></div>
    ${rows.length ? `<div class="table-wrap documents-stats-table-wrap"><table class="data-table documents-stats-table" aria-label="Statistiques DPEPS par classe"><thead><tr><th>Classe</th><th>Cycle</th><th>Filles</th><th>Garçons</th><th>Total</th><th>Redoublants</th><th>Affectés État</th><th>Recrutés</th><th>Dont EDI</th></tr></thead><tbody>${rows.map((r) => `<tr><td><strong>${esc(r.nom)}</strong></td><td>${esc(r.cycle)}</td><td>${Number(r.filles || 0)}</td><td>${Number(r.garcons || 0)}</td><td><strong>${Number(r.total || 0)}</strong></td><td>${Number(r.redoublants || 0)}</td><td>${Number(r.affectes || 0)}</td><td>${Number(r.recrutes || 0)}</td><td>${Number(r.edi || 0) ? `<span class="badge badge-red">${Number(r.edi || 0)}</span>` : 0}</td></tr>`).join("")}<tr class="documents-stats-total"><td colspan="2">TOTAL ÉTABLISSEMENT</td><td>${tot.filles}</td><td>${tot.garcons}</td><td>${tot.total}</td><td>${tot.redoublants}</td><td>${tot.affectes}</td><td>${tot.recrutes}</td><td>${tot.edi}</td></tr></tbody></table></div><div class="documents-stats-mobile-list">${rows.map((r) => documentsStatMobileCard(r)).join("")}${documentsStatMobileCard(tot, true)}</div>` : `<div class="documents-empty-state"><span aria-hidden="true">📊</span><strong>Aucune donnée statistique</strong><p>Les effectifs par classe apparaîtront ici dès que des élèves seront inscrits.</p></div>`}`;
}

function renderDocumentsArchiveMobileCard(d) {
  return `
    <article class="documents-archive-mobile-card">
      <div class="documents-archive-mobile-top"><code>${esc(d.reference_doc)}</code><span class="badge badge-blue">${esc(d.type_document)}</span></div>
      <h4>${esc(d.titre)}</h4>
      <div class="documents-archive-mobile-meta"><span>Année scolaire : <strong>${esc(d.annee_scolaire || "—")}</strong></span><span>Archivé par : <strong>${esc(d.cree_par || "—")}</strong></span><span>Date : <strong>${esc(d.cree_le || "—")}</strong></span>${d.classe_nom ? `<span>Classe : <strong>${esc(d.classe_nom)}</strong></span>` : ""}</div>
      <button type="button" class="btn btn-sm btn-emerald" onclick="reopenArchivedDocument(${d.id})">👁️ Ouvrir / Réimprimer</button>
    </article>`;
}

window.loadArchivesDocumentairesSection = async function loadNebulaDocumentArchives() {
  const host = document.getElementById("nebula-doc-archives-host");
  if (!host) return;
  const q = document.getElementById("arch-doc-q")?.value || "";
  const tp = document.getElementById("arch-doc-type")?.value || "";
  try {
    const res = await api(`/api/nebula/documents_archives?q=${encodeURIComponent(q)}&type=${encodeURIComponent(tp)}`);
    if (document.getElementById("nebula-doc-archives-host") !== host) return;
    const docs = res.documents || [];
    const types = res.types || [];
    host.innerHTML = `
      <div class="documents-archive-header"><div><h3>Registre des pièces archivées</h3><p>Conservez et réimprimez à l’identique les documents officiels produits.</p></div><span class="badge badge-sky" id="documents-archive-count">${docs.length} pièce(s)</span></div>
      <div class="documents-archive-filters"><div class="form-group"><label for="arch-doc-q">Rechercher une référence, un titre ou un élève</label><input type="text" id="arch-doc-q" class="input" value="${esc(q)}" placeholder="Ex. DOC-CEGD, Certificat, LOMPO…" onkeydown="if(event.key==='Enter')loadArchivesDocumentairesSection()" /></div><div class="form-group"><label for="arch-doc-type">Type de pièce</label><select id="arch-doc-type" class="input" onchange="loadArchivesDocumentairesSection()"><option value="">Tous les types de documents</option>${types.map((t) => `<option value="${esc(t)}" ${t === tp ? "selected" : ""}>${esc(t)}</option>`).join("")}</select></div><button type="button" class="btn btn-primary" onclick="loadArchivesDocumentairesSection()">🔎 Filtrer</button></div>
      ${docs.length ? `<div class="table-wrap documents-archive-table-wrap"><table class="data-table documents-archive-table" aria-label="Registre des documents archivés"><thead><tr><th>N° référence</th><th>Type</th><th>Intitulé de la pièce</th><th>Année</th><th>Archivé par</th><th>Date</th><th>Action</th></tr></thead><tbody>${docs.map((d) => `<tr><td><code>${esc(d.reference_doc)}</code></td><td><span class="badge badge-blue">${esc(d.type_document)}</span></td><td><strong>${esc(d.titre)}</strong>${d.classe_nom ? `<div class="documents-archive-class">${esc(d.classe_nom)}</div>` : ""}</td><td>${esc(d.annee_scolaire || "—")}</td><td>${esc(d.cree_par || "—")}</td><td>${esc(d.cree_le || "—")}</td><td><button type="button" class="btn btn-sm btn-emerald" onclick="reopenArchivedDocument(${d.id})">👁️ Ouvrir / Réimprimer</button></td></tr>`).join("")}</tbody></table></div><div class="documents-archive-mobile-list">${docs.map(renderDocumentsArchiveMobileCard).join("")}</div>` : `<div class="documents-empty-state archives-empty"><span aria-hidden="true">🗄️</span><strong>${q || tp ? "Aucune pièce ne correspond à ce filtre" : "Aucune pièce archivée pour le moment"}</strong><p>${q || tp ? "Essayez une autre recherche ou réinitialisez le type de pièce." : "Dans un aperçu avant impression A4, cliquez sur « Archiver au registre » pour conserver une copie officielle numérotée."}</p>${q || tp ? `<button type="button" class="btn btn-outline" onclick="document.getElementById('arch-doc-q').value='';document.getElementById('arch-doc-type').value='';loadArchivesDocumentairesSection()">Réinitialiser les filtres</button>` : `<button type="button" class="btn btn-primary" onclick="STATE.documentsSubtab='generate';navigateTo('documents')">Créer un document</button>`}</div>`}`;
  } catch (err) {
    if (document.getElementById("nebula-doc-archives-host") === host) host.innerHTML = `<div class="documents-empty-state"><strong>Impossible de charger les archives</strong><p>${esc(err.message)}</p><button type="button" class="btn btn-outline" onclick="loadArchivesDocumentairesSection()">Réessayer</button></div>`;
  }
};

window.renderDocuments = async function renderNebulaDocuments(view) {
  const dpeps = await api("/api/rapports/dpeps");
  window._lastDpeps = dpeps;
  const rows = dpeps.statistiques_classes || [];
  const tot = rows.reduce((a, r) => ({
    total: a.total + Number(r.total || 0),
    filles: a.filles + Number(r.filles || 0),
    garcons: a.garcons + Number(r.garcons || 0),
    redoublants: a.redoublants + Number(r.redoublants || 0),
    affectes: a.affectes + Number(r.affectes || 0),
    recrutes: a.recrutes + Number(r.recrutes || 0),
    edi: a.edi + Number(r.edi || 0),
  }), { total: 0, filles: 0, garcons: 0, redoublants: 0, affectes: 0, recrutes: 0, edi: 0 });
  const classes = STATE.classes || [];
  const selectedId = Number(STATE.selectedClasseId || classes[0]?.id || 0);
  if (selectedId) STATE.selectedClasseId = selectedId;
  const selectedClass = classes.find((c) => c.id === selectedId);
  const tab = ["generate", "stats", "archives"].includes(STATE.documentsSubtab) ? STATE.documentsSubtab : "generate";
  const tabs = [
    ["generate", "🗂️", "Générer", "Générateur de documents par classe"],
    ["stats", "📊", "Statistiques DPEPS", "Canevas statistique officiel DPEPS"],
    ["archives", "🗄️", "Archives", "Registre et archives documentaires"],
  ];
  view.innerHTML = `
    <div class="documents-workspace">
      <div class="kpi-grid documents-kpi-grid"><div class="kpi-card"><div><div class="kpi-label">Effectif recensé</div><div class="kpi-value">${tot.total}</div><div class="kpi-sub">Élèves actifs dans les états DPEPS</div></div><div class="kpi-icon" aria-hidden="true">👥</div></div><div class="kpi-card kpi-emerald"><div><div class="kpi-label">Filles</div><div class="kpi-value">${tot.filles}</div><div class="kpi-sub">${tot.total ? Math.round(tot.filles * 100 / tot.total) : 0} % de l’effectif</div></div><div class="kpi-icon" aria-hidden="true">♀</div></div><div class="kpi-card kpi-violet"><div><div class="kpi-label">Garçons</div><div class="kpi-value">${tot.garcons}</div><div class="kpi-sub">${tot.total ? Math.round(tot.garcons * 100 / tot.total) : 0} % de l’effectif</div></div><div class="kpi-icon" aria-hidden="true">♂</div></div><div class="kpi-card kpi-amber"><div><div class="kpi-label">Classes recensées</div><div class="kpi-value">${rows.length}</div><div class="kpi-sub">De la 6e à la Terminale</div></div><div class="kpi-icon" aria-hidden="true">🏫</div></div></div>
      <div class="card documents-card"><div class="subtabs documents-tabs" role="tablist" aria-label="Documents et archives" onkeydown="handleDocumentsTabKeydown(event)">${tabs.map(([id, icon, label, fullLabel], idx) => `<button type="button" class="subtab documents-tab ${tab === id ? "active" : ""}" id="documents-tab-${id}" data-tab="${id}" role="tab" aria-selected="${tab === id}" aria-controls="documents-inner-body" aria-label="${esc(fullLabel)}" tabindex="${tab === id ? "0" : "-1"}" onclick="STATE.documentsSubtab='${id}';navigateTo('documents')"><span class="documents-tab-number">${String(idx + 1).padStart(2, "0")}</span><span class="documents-tab-icon" aria-hidden="true">${icon}</span><span>${esc(label)}</span></button>`).join("")}</div><div class="card-body" id="documents-inner-body" role="tabpanel" aria-labelledby="documents-tab-${esc(tab)}">${tab === "stats" ? renderDocumentsStats(rows, tot) : tab === "archives" ? `<div id="nebula-doc-archives-host"><div class="documents-loading">Chargement des archives…</div></div>` : renderDocumentsGenerator(classes, selectedClass)}</div></div>
    </div>`;
  if (tab === "archives") await loadArchivesDocumentairesSection();
  finishDocumentsRender();
};
