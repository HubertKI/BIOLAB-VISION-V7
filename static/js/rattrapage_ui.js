// ==========================================================================
// BIOLAB NEBULA 7.11 — RATTRAPAGE CIBLÉ PAR COMPÉTENCE / CHAPITRE
// S'appuie sur les chapitres déjà définis dans le Cahier de textes.
// ==========================================================================

window.renderRattrapageTab = async function renderRattrapageTab(container, aff, trim) {
  const data = await api(`/api/rattrapage?classe_id=${aff.classe_id}&matiere_id=${aff.matiere_id}&trimestre=${trim}`);
  window._lastRattrapage = { aff, trim, data };

  if (!data.programme.length) {
    container.innerHTML = `
      <div class="vs-empty-state">
        <span>📔</span>
        <strong>Aucun chapitre défini</strong>
        <p>Définissez d'abord vos chapitres dans l'onglet « Cahier de textes » : un rattrapage doit toujours être rattaché à un chapitre précis.</p>
      </div>
    `;
    return;
  }

  container.innerHTML = `
    ${data.candidats.length ? `
      <div class="vs-info-panel" style="margin-bottom:14px;">
        <strong>💡 Élèves suggérés (moyenne &lt; 10/20 ce trimestre)</strong>
        <span>${data.candidats.map((c) => esc(`${c.nom} ${c.prenom} (${c.moyenne}/20)`)).join(" · ")}</span>
      </div>
    ` : ""}

    <h4 style="margin:0 0 8px;color:#1b365d;">🎯 Nouveau rattrapage</h4>
    <div class="ticket-form-panel" style="margin-bottom:20px;">
      <div class="ticket-form-grid">
        <div class="form-group">
          <label for="rtg-chapitre">Chapitre concerné *</label>
          <select id="rtg-chapitre" class="input">
            ${data.programme.map((c) => `<option value="${c.id}">${esc(c.titre)}</option>`).join("")}
          </select>
        </div>
        <div class="form-group">
          <label for="rtg-date">Date du rattrapage *</label>
          <input type="date" id="rtg-date" class="input" value="${new Date().toISOString().slice(0, 10)}" />
        </div>
        <div class="form-group" style="grid-column:span 2;">
          <label for="rtg-objectifs">Objectifs (optionnel)</label>
          <input type="text" id="rtg-objectifs" class="input" placeholder="Ce qui doit être consolidé pendant cette séance" />
        </div>
        <div class="form-group" style="grid-column:span 2;">
          <label>Élèves concernés *</label>
          <div id="rtg-eleves-list" style="border:1px solid #cbd5e1;border-radius:8px;padding:10px;background:#f8fafc;max-height:220px;overflow-y:auto;">
            ${(window._lastRattrapageEleves || []).length ? "" : `<span style="color:#64748b;font-size:12.5px;">Chargement de la liste des élèves…</span>`}
          </div>
        </div>
        <div class="ticket-actions">
          <button type="button" class="btn btn-emerald" onclick="creerRattrapage(${trim})">➕ Créer le rattrapage</button>
        </div>
      </div>
    </div>

    <h4 style="margin:0 0 8px;color:#1b365d;">📋 Rattrapages déjà organisés</h4>
    <div class="table-wrap">
      <table class="data-table">
        <thead><tr><th>Date</th><th>Chapitre</th><th>Élèves</th><th>Acquis</th><th>Action</th></tr></thead>
        <tbody>
          ${data.rattrapages.length ? data.rattrapages.map((r) => `
            <tr>
              <td>${esc(r.date_rattrapage)}</td>
              <td><strong>${esc(r.chapitre_titre || "—")}</strong></td>
              <td>${r.nb_eleves}</td>
              <td><span class="badge ${r.nb_acquis === r.nb_eleves && r.nb_eleves > 0 ? "badge-green" : "badge-amber"}">${r.nb_acquis} / ${r.nb_eleves}</span></td>
              <td><button type="button" class="btn btn-sm btn-primary" onclick="ouvrirDetailRattrapage(${r.id})">Gérer</button></td>
            </tr>
          `).join("") : `<tr><td colspan="5" style="text-align:center;color:#64748b;">Aucun rattrapage organisé pour l'instant.</td></tr>`}
        </tbody>
      </table>
    </div>
    <div id="rattrapage-detail-modal-zone"></div>
  `;

  const ficheRes = await api(`/api/fiche_classe?classe_id=${aff.classe_id}&matiere_id=${aff.matiere_id}&trimestre=${trim}`);
  const elevesClasse = ficheRes.eleves || [];
  const candidatIds = new Set(data.candidats.map((c) => c.id));
  const listEl = document.getElementById("rtg-eleves-list");
  if (listEl) {
    listEl.innerHTML = elevesClasse.length ? elevesClasse.map((e) => `
      <label style="display:flex;align-items:center;gap:8px;padding:3px 0;cursor:pointer;">
        <input type="checkbox" class="rtg-eleve-chk" value="${e.eleve_id}" ${candidatIds.has(e.eleve_id) ? "checked" : ""} />
        <span>${esc(e.nom)} ${esc(e.prenom)} ${candidatIds.has(e.eleve_id) ? `<span class="badge badge-amber" style="font-size:10px;">suggéré</span>` : ""}</span>
      </label>
    `).join("") : `<span style="color:#64748b;font-size:12.5px;">Aucun élève trouvé dans cette salle.</span>`;
  }
};

window.creerRattrapage = async function creerRattrapage(trim) {
  const { aff } = window._lastRattrapage;
  const chapitre_id = document.getElementById("rtg-chapitre")?.value || "";
  const date_rattrapage = document.getElementById("rtg-date")?.value || "";
  const objectifs = document.getElementById("rtg-objectifs")?.value.trim() || "";
  const eleve_ids = [...document.querySelectorAll(".rtg-eleve-chk:checked")].map((el) => Number(el.value));
  if (!eleve_ids.length) return showToast("Sélectionnez au moins un élève.", true);
  try {
    await api("/api/rattrapage", {
      method: "POST",
      body: { classe_id: aff.classe_id, matiere_id: aff.matiere_id, chapitre_id, trimestre: trim, date_rattrapage, objectifs, eleve_ids },
    });
    showToast("Rattrapage créé.");
    await renderEspaceProf(document.getElementById("app-view"));
  } catch (err) {
    showToast(err.message, true);
  }
};

window.ouvrirDetailRattrapage = async function ouvrirDetailRattrapage(id) {
  const res = await api(`/api/rattrapage/${id}`);
  const r = res.rattrapage;
  const zone = document.getElementById("rattrapage-detail-modal-zone");
  if (!zone) return;
  zone.innerHTML = `
    <div class="card" style="margin-top:14px;border:2px solid #0d9488;">
      <div class="card-header">
        <div>
          <div class="card-title">Rattrapage — ${esc(r.chapitre_titre || "—")} (${esc(r.date_rattrapage)})</div>
          <div class="card-subtitle">${esc(r.objectifs || "Aucun objectif précisé")}</div>
        </div>
        <button type="button" class="btn btn-outline" onclick="supprimerRattrapage(${r.id})">🗑️ Supprimer ce rattrapage</button>
      </div>
      <div class="card-body">
        <div class="table-wrap">
          <table class="data-table">
            <thead><tr><th>Élève</th><th>Présent</th><th>Résultat</th><th>Observation</th><th>Action</th></tr></thead>
            <tbody>
              ${r.eleves.map((e) => `
                <tr data-eleve-id="${e.eleve_id}">
                  <td><strong>${esc(e.nom)}</strong> ${esc(e.prenom)}</td>
                  <td><input type="checkbox" class="rtg-present" ${e.present ? "checked" : ""} /></td>
                  <td>
                    <select class="input rtg-resultat">
                      ${["Non évalué", "Acquis", "En cours d'acquisition", "Non acquis"].map((v) => `<option value="${v}" ${e.resultat === v ? "selected" : ""}>${v}</option>`).join("")}
                    </select>
                  </td>
                  <td><input type="text" class="input rtg-observation" value="${esc(e.observation || "")}" placeholder="Observation" /></td>
                  <td><button type="button" class="btn btn-sm btn-primary" onclick="enregistrerResultatRattrapage(${r.id}, ${e.eleve_id})">💾</button></td>
                </tr>
              `).join("")}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  `;
  zone.scrollIntoView({ behavior: "smooth", block: "start" });
};

window.enregistrerResultatRattrapage = async function enregistrerResultatRattrapage(rattrapage_id, eleve_id) {
  const row = document.querySelector(`tr[data-eleve-id="${eleve_id}"]`);
  if (!row) return;
  const present = row.querySelector(".rtg-present")?.checked || false;
  const resultat = row.querySelector(".rtg-resultat")?.value || "Non évalué";
  const observation = row.querySelector(".rtg-observation")?.value || "";
  try {
    await api("/api/rattrapage/resultat", { method: "POST", body: { rattrapage_id, eleve_id, present, resultat, observation } });
    showToast("Résultat enregistré.");
  } catch (err) {
    showToast(err.message, true);
  }
};

window.supprimerRattrapage = async function supprimerRattrapage(id) {
  if (!confirm("Supprimer ce rattrapage et tous ses résultats ?")) return;
  try {
    await api("/api/rattrapage/supprimer", { method: "POST", body: { id } });
    showToast("Rattrapage supprimé.");
    await renderEspaceProf(document.getElementById("app-view"));
  } catch (err) {
    showToast(err.message, true);
  }
};
