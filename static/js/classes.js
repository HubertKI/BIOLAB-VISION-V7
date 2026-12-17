// ==========================================================================
// BIOLAB NEBULA — CLASSES, SÉRIES & COEFFICIENTS
// Présentation responsive ; les routes, droits et règles de calcul restent inchangés.
// ==========================================================================

function centerActiveClassesTab() {
  const tabs = document.querySelector(".classes-tabs");
  const active = tabs?.querySelector(".classes-tab.active");
  if (!tabs || !active || tabs.scrollWidth <= tabs.clientWidth) return;
  tabs.scrollTo({
    left: Math.max(0, active.offsetLeft - (tabs.clientWidth - active.offsetWidth) / 2),
    behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth",
  });
}

function handleClassesTabKeydown(ev) {
  const keys = ["ArrowLeft", "ArrowRight", "Home", "End"];
  if (!keys.includes(ev.key)) return;
  const tabs = [...ev.currentTarget.querySelectorAll(".classes-tab")];
  if (!tabs.length) return;
  const current = Math.max(0, tabs.indexOf(document.activeElement));
  let next = current;
  if (ev.key === "ArrowLeft") next = (current - 1 + tabs.length) % tabs.length;
  if (ev.key === "ArrowRight") next = (current + 1) % tabs.length;
  if (ev.key === "Home") next = 0;
  if (ev.key === "End") next = tabs.length - 1;
  ev.preventDefault();
  window._classesFocusTabId = tabs[next].id;
  tabs[next].click();
}

function finishClassesRender() {
  const focusTabId = window._classesFocusTabId || "";
  window._classesFocusTabId = "";
  requestAnimationFrame(() => {
    centerActiveClassesTab();
    if (focusTabId) document.getElementById(focusTabId)?.focus({ preventScroll: true });
  });
}

function selectClasseForManagement(classeId, tab = "classes") {
  STATE.selectedClasseId = Number(classeId);
  STATE.classesSubtab = tab;
  return navigateTo("classes");
}

function renderClassMobileCard(c, selectedId) {
  const effectif = Number(c.nb_eleves || 0);
  const capacite = Number(c.effectif_max || 0);
  const selected = c.id === Number(selectedId);
  return `
    <article class="class-mobile-card ${selected ? "is-selected" : ""}" data-class-id="${c.id}">
      <div class="class-mobile-top">
        <div>
          <button type="button" class="class-name-button" onclick="selectClasseForManagement(${c.id})" aria-pressed="${selected}">
            ${esc(c.nom)}
          </button>
          <div class="class-mobile-room">${esc(c.salle || "Salle non renseignée")}</div>
        </div>
        <span class="badge badge-blue">${esc(c.serie || "Général")}</span>
      </div>
      <div class="class-mobile-stats">
        <div><span>Effectif</span><strong>${effectif} <small>/ ${capacite || "—"}</small></strong></div>
        <div><span>Disciplines</span><strong>${Number(c.nb_matieres || 0)}</strong></div>
      </div>
      <div class="class-mobile-pp"><span>Professeur principal</span><strong>${esc(c.pp_nom || "Non assigné")}</strong></div>
      <div class="class-mobile-actions">
        <button type="button" class="btn btn-sm btn-outline" onclick="openListeVerificationClasse(${c.id})">📋 Liste / fiche</button>
        <button type="button" class="btn btn-sm btn-primary" onclick="selectClasseForManagement(${c.id}, 'coefficients')">∑ Coefficients</button>
      </div>
    </article>`;
}

function renderCoefficientMobileCard(m) {
  return `
    <article class="coefficient-mobile-card">
      <div class="coefficient-mobile-top">
        <div class="coefficient-mobile-subject">
          <strong>${esc(m.matiere_nom)}</strong>
          <span>${esc(m.code || "—")}${m.categorie ? ` · ${esc(m.categorie)}` : ""}</span>
        </div>
        <span class="badge badge-blue">Coef. ${m.coefficient}</span>
      </div>
      <div class="coefficient-mobile-teacher"><span>Enseignant titulaire</span><strong>${esc(m.enseignant_nom || "Non assigné")}</strong></div>
      <button type="button" class="btn btn-sm btn-danger-soft" onclick="deleteClasseMatiere(${m.id})">Retirer la discipline</button>
    </article>`;
}

function renderClassesTab(classes, selectedId) {
  return `
    <div class="classes-section-head">
      <div>
        <h3>Classes ouvertes</h3>
        <p>Sélectionnez une classe pour consulter ses disciplines ou ouvrir sa liste alphabétique.</p>
      </div>
      <button type="button" class="btn btn-primary" onclick="openNewClasseModal()">+ Ouvrir une classe</button>
    </div>
    ${classes.length ? `
      <div class="table-wrap classes-table-wrap">
        <table class="data-table classes-table" aria-label="Classes ouvertes">
          <thead><tr><th>Classe</th><th>Série</th><th>Effectif</th><th>Professeur principal</th><th>Actions</th></tr></thead>
          <tbody>
            ${classes.map((c) => {
              const selected = c.id === Number(selectedId);
              return `
                <tr class="${selected ? "is-selected" : ""}" onclick="selectClasseForManagement(${c.id})">
                  <td>
                    <button type="button" class="class-name-button" onclick="event.stopPropagation();selectClasseForManagement(${c.id})" aria-pressed="${selected}">${esc(c.nom)}</button>
                    <div class="class-room">${esc(c.salle || "Salle non renseignée")} · ${Number(c.nb_matieres || 0)} discipline(s)</div>
                  </td>
                  <td><span class="badge badge-blue">${esc(c.serie || "Général")}</span></td>
                  <td><strong>${Number(c.nb_eleves || 0)}</strong><span class="class-capacity"> / ${Number(c.effectif_max || 0) || "—"}</span></td>
                  <td>${esc(c.pp_nom || "Non assigné")}</td>
                  <td>
                    <div class="class-row-actions">
                      <button type="button" class="btn btn-sm btn-outline" onclick="event.stopPropagation();openListeVerificationClasse(${c.id})">📋 Liste / fiche</button>
                      <button type="button" class="btn btn-sm btn-primary" onclick="event.stopPropagation();selectClasseForManagement(${c.id}, 'coefficients')">∑ Coefficients</button>
                    </div>
                  </td>
                </tr>`;
            }).join("")}
          </tbody>
        </table>
      </div>
      <div class="classes-mobile-list">${classes.map((c) => renderClassMobileCard(c, selectedId)).join("")}</div>
    ` : `
      <div class="classes-empty-state"><span aria-hidden="true">🏫</span><strong>Aucune classe ouverte</strong><p>Commencez par créer la première classe de l’établissement.</p><button type="button" class="btn btn-primary" onclick="openNewClasseModal()">+ Ouvrir une classe</button></div>
    `}`;
}

function renderCoefficientsTab(classes, activeClasse, matieresClasse) {
  const cid = Number(activeClasse?.id || 0);
  const totalCoeff = matieresClasse.reduce((sum, m) => sum + Number(m.coefficient || 0), 0);
  return `
    <div class="coefficients-head">
      <div class="coefficients-class-picker">
        <label for="cm-classe">Classe configurée</label>
        <select id="cm-classe" class="input" onchange="STATE.selectedClasseId=Number(this.value);renderClasses(document.getElementById('app-view'))">
          ${classes.map((c) => `<option value="${c.id}" ${c.id === cid ? "selected" : ""}>${esc(c.nom)} — ${esc(c.serie || "Général")}</option>`).join("")}
        </select>
      </div>
      ${cid ? `<button type="button" class="btn btn-emerald" onclick="openListeVerificationClasse(${cid})">🖨️ Fiche de notes ${esc(activeClasse.nom)}</button>` : ""}
    </div>
    ${activeClasse ? `
      <div class="selected-class-banner">
        <div class="selected-class-title"><span class="selected-class-icon" aria-hidden="true">🏫</span><div><strong>${esc(activeClasse.nom)}</strong><span>${esc(activeClasse.cycle || "Cycle non renseigné")} · ${esc(activeClasse.serie || "Général")}</span></div></div>
        <div class="selected-class-facts"><span><strong>${Number(activeClasse.nb_eleves || 0)}</strong> élève(s)</span><span><strong>${matieresClasse.length}</strong> discipline(s)</span><span><strong>${totalCoeff}</strong> coef. au total</span></div>
      </div>
      <div class="coefficient-form-panel">
        <div class="coefficient-form-title"><strong>Ajouter ou mettre à jour une discipline</strong><span>Le coefficient et l’enseignant sont enregistrés avec les validations existantes.</span></div>
        <div class="coefficient-form-grid">
          <div class="form-group"><label for="cm-matiere">Discipline</label><select id="cm-matiere" class="input">${(STATE.matieres || []).map((m) => `<option value="${m.id}">${esc(m.nom)} (${esc(m.code)})</option>`).join("")}</select></div>
          <div class="form-group"><label for="cm-coef">Coefficient</label><input type="number" id="cm-coef" class="input" value="3" min="1" max="10" /></div>
          <div class="form-group"><label for="cm-prof">Professeur affecté</label><select id="cm-prof" class="input"><option value="">— Non assigné —</option>${(STATE.enseignants || []).map((p) => `<option value="${p.id}">${esc(p.nom_complet)}</option>`).join("")}</select></div>
          <button type="button" class="btn btn-primary coefficient-save-btn" onclick="saveClasseMatiere(${cid})">+ Ajouter / MAJ</button>
        </div>
      </div>
      <div class="coefficients-list-head"><div><h3>Disciplines de ${esc(activeClasse.nom)}</h3><p>Total académique hors Conduite : <strong>${totalCoeff}</strong></p></div><span class="badge badge-sky">${matieresClasse.length} matière(s)</span></div>
      ${matieresClasse.length ? `
        <div class="table-wrap coefficients-table-wrap"><table class="data-table coefficients-table" aria-label="Disciplines et coefficients de ${esc(activeClasse.nom)}"><thead><tr><th>Matière</th><th>Code</th><th>Coefficient</th><th>Enseignant titulaire</th><th>Action</th></tr></thead><tbody>
          ${matieresClasse.map((m) => `<tr><td><strong>${esc(m.matiere_nom)}</strong>${m.categorie ? `<div class="coefficient-category">${esc(m.categorie)}</div>` : ""}</td><td><code class="coefficient-code">${esc(m.code || "—")}</code></td><td><span class="badge badge-blue">Coef. ${m.coefficient}</span></td><td>${esc(m.enseignant_nom || "Non assigné")}</td><td><button type="button" class="btn btn-sm btn-danger-soft" onclick="deleteClasseMatiere(${m.id})">Retirer</button></td></tr>`).join("")}
        </tbody></table></div>
        <div class="coefficients-mobile-list">${matieresClasse.map(renderCoefficientMobileCard).join("")}</div>
      ` : `<div class="classes-empty-state compact"><span aria-hidden="true">📚</span><strong>Aucune discipline configurée</strong><p>Ajoutez une matière ci-dessus pour commencer la configuration de cette classe.</p></div>`}
    ` : `<div class="classes-empty-state"><span aria-hidden="true">🏫</span><strong>Sélectionnez une classe</strong><p>Ouvrez d’abord une classe pour configurer ses coefficients.</p></div>`}`;
}

window.renderClasses = async function renderNebulaClasses(view) {
  await bootstrapApp();
  const classes = STATE.classes || [];
  const cid = Number(STATE.selectedClasseId || classes[0]?.id || 0);
  if (cid) STATE.selectedClasseId = cid;
  const activeClasse = classes.find((c) => c.id === cid);
  const cmRes = cid ? await api(`/api/classes/${cid}/matieres`) : { matieres_classe: [] };
  const matieresClasse = cmRes.matieres_classe || [];
  const tab = STATE.classesSubtab || "classes";
  const totalEleves = classes.reduce((sum, c) => sum + Number(c.nb_eleves || 0), 0);
  const totalCapacite = classes.reduce((sum, c) => sum + Number(c.effectif_max || 0), 0);
  const totalCoeff = matieresClasse.reduce((sum, m) => sum + Number(m.coefficient || 0), 0);
  const tabs = [
    ["classes", "🏫", `Classes (${classes.length})`, "Classes ouvertes et listes alphabétiques"],
    ["coefficients", "∑", "Matières & coefficients", "Disciplines et coefficients de la classe sélectionnée"],
  ];

  view.innerHTML = `
    <div class="classes-workspace">
      <div class="kpi-grid classes-kpi-grid">
        <div class="kpi-card"><div><div class="kpi-label">Classes ouvertes</div><div class="kpi-value">${classes.length}</div><div class="kpi-sub">De la 6e à la Terminale</div></div><div class="kpi-icon" aria-hidden="true">🏫</div></div>
        <div class="kpi-card kpi-emerald"><div><div class="kpi-label">Élèves actifs</div><div class="kpi-value">${totalEleves}</div><div class="kpi-sub">${totalCapacite} places déclarées</div></div><div class="kpi-icon" aria-hidden="true">👥</div></div>
        <div class="kpi-card kpi-violet"><div><div class="kpi-label">Disciplines · ${esc(activeClasse?.nom || "—")}</div><div class="kpi-value">${matieresClasse.length}</div><div class="kpi-sub">Classe sélectionnée</div></div><div class="kpi-icon" aria-hidden="true">📚</div></div>
        <div class="kpi-card kpi-amber"><div><div class="kpi-label">Total coefficients</div><div class="kpi-value">${totalCoeff}</div><div class="kpi-sub">Hors Conduite</div></div><div class="kpi-icon" aria-hidden="true">∑</div></div>
      </div>
      <div class="card classes-card">
        <div class="subtabs classes-tabs" role="tablist" aria-label="Gestion des classes et coefficients" onkeydown="handleClassesTabKeydown(event)">
          ${tabs.map(([id, icon, label, fullLabel], idx) => `<button type="button" class="subtab classes-tab ${tab === id ? "active" : ""}" id="classes-tab-${id}" data-tab="${id}" role="tab" aria-selected="${tab === id}" aria-controls="classes-inner-body" aria-label="${esc(fullLabel)}" tabindex="${tab === id ? "0" : "-1"}" onclick="STATE.classesSubtab='${id}';navigateTo('classes')"><span class="classes-tab-number">${String(idx + 1).padStart(2, "0")}</span><span class="classes-tab-icon" aria-hidden="true">${icon}</span><span>${esc(label)}</span></button>`).join("")}
        </div>
        <div class="card-body" id="classes-inner-body" role="tabpanel" aria-labelledby="classes-tab-${esc(tab)}">
          ${tab === "coefficients" ? renderCoefficientsTab(classes, activeClasse, matieresClasse) : renderClassesTab(classes, cid)}
        </div>
      </div>
    </div>`;
  finishClassesRender();
};
