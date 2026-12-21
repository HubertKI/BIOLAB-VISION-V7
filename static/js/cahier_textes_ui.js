// ==========================================================================
// BIOLAB NEBULA 7.10 — CAHIER DE TEXTES NUMÉRIQUE AVEC PROGRESSION DE PROGRAMME
// Programme de référence (chapitres attendus) + journal des séances données.
// ==========================================================================

window.renderCahierTextesTab = async function renderCahierTextesTab(container, aff, trim) {
  const data = await api(`/api/cahier_textes?classe_id=${aff.classe_id}&matiere_id=${aff.matiere_id}`);
  window._lastCahierTextes = { aff, trim, data };
  const prog = data.progression;

  container.innerHTML = `
    <div class="kpi-grid" style="margin-bottom:16px;">
      <div class="kpi-card"><div><div class="kpi-label">Progression du programme</div><div class="kpi-value">${prog.pct_progression !== null ? prog.pct_progression + " %" : "—"}</div></div></div>
      <div class="kpi-card"><div><div class="kpi-label">Chapitres terminés</div><div class="kpi-value">${prog.nb_chapitres_termines} / ${prog.nb_chapitres}</div></div></div>
      <div class="kpi-card"><div><div class="kpi-label">Séances données / prévues</div><div class="kpi-value">${prog.total_seances_faites} / ${prog.total_seances_prevues}</div></div></div>
    </div>

    <h4 style="margin:0 0 8px;color:#1b365d;">📘 Programme de référence (chapitres attendus)</h4>
    <div class="table-wrap" style="margin-bottom:16px;">
      <table class="data-table">
        <thead><tr><th>Ordre</th><th>Chapitre</th><th>Trim. prévu</th><th>Séances faites / prévues</th><th>Progression</th><th>Action</th></tr></thead>
        <tbody>
          ${data.programme.length ? data.programme.map((c) => `
            <tr>
              <td>${c.ordre}</td>
              <td><strong>${esc(c.titre)}</strong></td>
              <td>${c.trimestre_prevu ? "T" + c.trimestre_prevu : "—"}</td>
              <td>${c.nb_seances_faites} / ${c.nb_seances_prevues}</td>
              <td><span class="badge ${c.termine ? "badge-green" : "badge-amber"}">${c.pct_progression} %</span></td>
              <td><button type="button" class="btn btn-sm btn-outline" onclick="supprimerChapitreCahierTextes(${c.id})">Supprimer</button></td>
            </tr>
          `).join("") : `<tr><td colspan="6" style="text-align:center;color:#64748b;">Aucun chapitre défini pour l'instant.</td></tr>`}
        </tbody>
      </table>
    </div>
    <div class="ticket-form-panel" style="margin-bottom:20px;">
      <div class="ticket-form-grid">
        <div class="form-group" style="grid-column:span 2;">
          <label for="ct-chap-titre">Titre du nouveau chapitre *</label>
          <input type="text" id="ct-chap-titre" class="input" placeholder="Ex: Les fractions, La Révolution française…" />
        </div>
        <div class="form-group">
          <label for="ct-chap-nb">Nombre de séances prévues</label>
          <input type="number" id="ct-chap-nb" class="input" min="1" value="1" />
        </div>
        <div class="form-group">
          <label for="ct-chap-trim">Trimestre prévu</label>
          <select id="ct-chap-trim" class="input">
            <option value="">Non précisé</option>
            <option value="1" ${trim === 1 ? "selected" : ""}>1er trimestre</option>
            <option value="2" ${trim === 2 ? "selected" : ""}>2e trimestre</option>
            <option value="3" ${trim === 3 ? "selected" : ""}>3e trimestre</option>
          </select>
        </div>
        <div class="ticket-actions">
          <button type="button" class="btn btn-emerald" onclick="ajouterChapitreCahierTextes()">➕ Ajouter le chapitre</button>
        </div>
      </div>
    </div>

    <h4 style="margin:0 0 8px;color:#1b365d;">🗓️ Journal des séances données</h4>
    <div class="ticket-form-panel" style="margin-bottom:16px;">
      <div class="ticket-form-grid">
        <div class="form-group">
          <label for="ct-seance-date">Date de la séance *</label>
          <input type="date" id="ct-seance-date" class="input" value="${new Date().toISOString().slice(0, 10)}" />
        </div>
        <div class="form-group">
          <label for="ct-seance-chapitre">Chapitre concerné</label>
          <select id="ct-seance-chapitre" class="input">
            <option value="">Hors programme / libre</option>
            ${data.programme.map((c) => `<option value="${c.id}">${esc(c.titre)}</option>`).join("")}
          </select>
        </div>
        <div class="form-group">
          <label for="ct-seance-duree">Durée (heures)</label>
          <input type="number" id="ct-seance-duree" class="input" min="0.5" step="0.5" value="1" />
        </div>
        <div class="form-group" style="grid-column:span 2;">
          <label for="ct-seance-titre">Titre de la séance *</label>
          <input type="text" id="ct-seance-titre" class="input" placeholder="Ex: Addition de fractions de même dénominateur" />
        </div>
        <div class="form-group" style="grid-column:span 2;">
          <label for="ct-seance-contenu">Contenu / déroulement (optionnel)</label>
          <input type="text" id="ct-seance-contenu" class="input" placeholder="Résumé de ce qui a été fait en classe" />
        </div>
        <div class="ticket-actions">
          <button type="button" class="btn btn-emerald" onclick="ajouterSeanceCahierTextes(${trim})">➕ Enregistrer la séance</button>
        </div>
      </div>
    </div>
    <div class="table-wrap">
      <table class="data-table">
        <thead><tr><th>Date</th><th>Chapitre</th><th>Titre de la séance</th><th>Durée</th><th>Trim.</th><th>Action</th></tr></thead>
        <tbody>
          ${data.seances.length ? data.seances.map((s) => `
            <tr>
              <td>${esc(s.date_seance)}</td>
              <td>${esc(s.chapitre_titre || "—")}</td>
              <td>${esc(s.titre_seance)}</td>
              <td>${s.duree_heures} h</td>
              <td>T${s.trimestre}</td>
              <td><button type="button" class="btn btn-sm btn-outline" onclick="supprimerSeanceCahierTextes(${s.id})">Supprimer</button></td>
            </tr>
          `).join("") : `<tr><td colspan="6" style="text-align:center;color:#64748b;">Aucune séance enregistrée pour l'instant.</td></tr>`}
        </tbody>
      </table>
    </div>
  `;
};

window.ajouterChapitreCahierTextes = async function ajouterChapitreCahierTextes() {
  const { aff } = window._lastCahierTextes;
  const titre = document.getElementById("ct-chap-titre")?.value.trim() || "";
  const nb_seances_prevues = Number(document.getElementById("ct-chap-nb")?.value || 1);
  const trimestre_prevu = document.getElementById("ct-chap-trim")?.value || "";
  if (!titre) return showToast("Le titre du chapitre est obligatoire.", true);
  try {
    await api("/api/cahier_textes/chapitre", {
      method: "POST",
      body: { classe_id: aff.classe_id, matiere_id: aff.matiere_id, titre, nb_seances_prevues, trimestre_prevu: trimestre_prevu || null },
    });
    showToast("Chapitre ajouté au programme.");
    await renderEspaceProf(document.getElementById("app-view"));
  } catch (err) {
    showToast(err.message, true);
  }
};

window.supprimerChapitreCahierTextes = async function supprimerChapitreCahierTextes(id) {
  if (!confirm("Supprimer ce chapitre du programme ? Les séances déjà enregistrées resteront dans le journal.")) return;
  try {
    await api("/api/cahier_textes/chapitre/supprimer", { method: "POST", body: { id } });
    showToast("Chapitre supprimé.");
    await renderEspaceProf(document.getElementById("app-view"));
  } catch (err) {
    showToast(err.message, true);
  }
};

window.ajouterSeanceCahierTextes = async function ajouterSeanceCahierTextes(trim) {
  const { aff } = window._lastCahierTextes;
  const date_seance = document.getElementById("ct-seance-date")?.value || "";
  const chapitre_id = document.getElementById("ct-seance-chapitre")?.value || "";
  const duree_heures = Number(document.getElementById("ct-seance-duree")?.value || 1);
  const titre_seance = document.getElementById("ct-seance-titre")?.value.trim() || "";
  const contenu = document.getElementById("ct-seance-contenu")?.value.trim() || "";
  if (!date_seance || !titre_seance) return showToast("La date et le titre de la séance sont obligatoires.", true);
  try {
    await api("/api/cahier_textes/seance", {
      method: "POST",
      body: {
        classe_id: aff.classe_id, matiere_id: aff.matiere_id, trimestre: trim,
        date_seance, chapitre_id: chapitre_id || null, titre_seance, contenu, duree_heures,
      },
    });
    showToast("Séance enregistrée.");
    await renderEspaceProf(document.getElementById("app-view"));
  } catch (err) {
    showToast(err.message, true);
  }
};

window.supprimerSeanceCahierTextes = async function supprimerSeanceCahierTextes(id) {
  if (!confirm("Supprimer cette séance du journal ?")) return;
  try {
    await api("/api/cahier_textes/seance/supprimer", { method: "POST", body: { id } });
    showToast("Séance supprimée.");
    await renderEspaceProf(document.getElementById("app-view"));
  } catch (err) {
    showToast(err.message, true);
  }
};
