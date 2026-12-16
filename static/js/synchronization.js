// ==========================================================================
// BIOLAB NEBULA 7.0 — SECTION 5.5 : ASSISTANT DE FUSION .BIOLAB EN 3 ÉTAPES
// 1. Réception -> 2. Vérification & Conflits -> 3. Validation sans perte
// ==========================================================================

window.NEBULA_SYNC_WIZARD = {
  step: 1,
  loadedPackages: [],
  previews: [],
  selectedIndices: new Set(),
  lastMergeReport: null,
};

// Surcharge enrichie de renderSync pour offrir l'assistant 3 étapes aux administrateurs centraux
window.renderSync = async function renderNebulaSync(view) {
  const info = await api("/api/sync/infos");
  const role = STATE.user?.role || "DIRECTEUR";
  const isCentralAdmin = role === "DIRECTEUR" || role === "CENSEUR";
  const urlsHtml = (info.urls_reseau && info.urls_reseau.length)
    ? info.urls_reseau.map((u) => `<code style="background:#080F20;color:#22D3EE;border:1px solid rgba(34,211,238,0.4);padding:4px 9px;border-radius:6px;font-weight:800;margin-right:6px;">${esc(u)}</code>`).join("")
    : `<span style="color:#FCD34D;">Connectez ce PC à un routeur Wi-Fi ou partage téléphone (même sans forfait Internet) pour afficher l'adresse réseau locale.</span>`;

  const wz = window.NEBULA_SYNC_WIZARD;

  view.innerHTML = `
    <div class="card nebula-sync-stream" style="background:linear-gradient(135deg,#080F20 0%,#111B32 55%,#162B5B 100%) !important;border:1px solid rgba(34,211,238,0.35) !important;margin-bottom:18px;">
      <div class="card-body" style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:14px;">
        <div>
          <div style="font-size:11px;text-transform:uppercase;letter-spacing:1.2px;color:#22D3EE;font-weight:800;">🔄 Synchronisation Sans Perte de Données · BIOLAB NEBULA 7.0</div>
          <div style="font-size:18px;font-weight:900;margin-top:4px;color:#EAF2FF;">Adresse Réseau Local de ce Poste : ${urlsHtml}</div>
          <div style="font-size:12.5px;color:#9FB2D4;margin-top:5px;">
            Fusion chirurgicale signée <code>HMAC-SHA256</code> par Clé USB / WhatsApp (<code>.biolab</code>) ou en 1 clic par Wi-Fi local.
          </div>
        </div>
        ${isCentralAdmin ? `
          <button class="btn btn-primary" onclick="exportSchoolPackBiolab()">
            📦 Générer le « Pack École (.biolab) » pour les Profs
          </button>
        ` : ""}
      </div>
    </div>

    ${isCentralAdmin ? `
      <div class="card">
        <div class="card-header">
          <div>
            <div class="card-title">🛡️ Assistant de Fusion Contrôlée en 3 Étapes (${role === "DIRECTEUR" ? "Directeur" : "Censeur"})</div>
            <div class="card-subtitle">Réceptionnez, comparez les écarts éventuels avec la base centrale, puis validez la fusion</div>
          </div>
          ${wz.step > 1 ? `<button class="btn btn-sm btn-outline" onclick="resetSyncWizard()">↺ Nouvelle réception</button>` : ""}
        </div>
        <div class="card-body">
          <!-- Barre visuelle des 3 étapes -->
          <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin-bottom:18px;">
            <div style="padding:10px 12px;border-radius:10px;border:1px solid ${wz.step === 1 ? '#22D3EE' : 'rgba(148,163,184,0.2)'};background:${wz.step === 1 ? 'rgba(37,99,235,0.22)' : 'rgba(8,15,32,0.5)'};">
              <div style="font-size:11px;color:#22D3EE;font-weight:800;">ÉTAPE 1</div>
              <div style="font-weight:800;font-size:13.5px;">1. Réception</div>
              <div style="font-size:11.5px;color:#9FB2D4;">Identification auteur, date &amp; signature</div>
            </div>
            <div style="padding:10px 12px;border-radius:10px;border:1px solid ${wz.step === 2 ? '#22D3EE' : 'rgba(148,163,184,0.2)'};background:${wz.step === 2 ? 'rgba(37,99,235,0.22)' : 'rgba(8,15,32,0.5)'};">
              <div style="font-size:11px;color:#22D3EE;font-weight:800;">ÉTAPE 2</div>
              <div style="font-weight:800;font-size:13.5px;">2. Vérification &amp; Conflits</div>
              <div style="font-size:11.5px;color:#9FB2D4;">Comparaison avant écriture en base</div>
            </div>
            <div style="padding:10px 12px;border-radius:10px;border:1px solid ${wz.step === 3 ? '#10B981' : 'rgba(148,163,184,0.2)'};background:${wz.step === 3 ? 'rgba(16,185,129,0.2)' : 'rgba(8,15,32,0.5)'};">
              <div style="font-size:11px;color:#10B981;font-weight:800;">ÉTAPE 3</div>
              <div style="font-weight:800;font-size:13.5px;">3. Validation</div>
              <div style="font-size:11.5px;color:#9FB2D4;">Fusion contrôlée &amp; rapport historisé</div>
            </div>
          </div>

          <div id="nebula-sync-wizard-body">
            ${renderSyncWizardStepHtml()}
          </div>
        </div>
      </div>
    ` : ""}

    <div style="margin:14px 0 8px;font-weight:800;color:#EAF2FF;font-size:14px;">
      💻 Travail sur ordinateur personnel / à domicile (${esc(STATE.user?.nom_complet || "")}) :
    </div>
    ${renderColleagueHomeSyncCards(STATE.user?.nom_complet || "", role)}

    <div class="card">
      <div class="card-header">
        <div>
          <div class="card-title">📜 Journal des Synchronisations &amp; Rapports de Fusion (${(info.historique || []).length})</div>
          <div class="card-subtitle">Historique intégral conservé sur ce poste</div>
        </div>
      </div>
      <div class="table-wrap">
        <table class="data-table">
          <thead>
            <tr><th>Date &amp; Heure</th><th>Auteur</th><th>Profil</th><th>Canal</th><th>Notes MAJ</th><th>Détails</th><th>Validé par</th></tr>
          </thead>
          <tbody>
            ${(info.historique || []).length ? info.historique.map((h) => `
              <tr>
                <td style="font-size:12px;white-space:nowrap;">${esc(h.horodatage)}</td>
                <td><strong>${esc(h.auteur_nom)}</strong></td>
                <td><span class="badge badge-blue">${esc(h.auteur_role)}</span></td>
                <td><span class="badge ${h.canal.includes('Wi-Fi') ? 'badge-green' : 'badge-amber'}">${esc(h.canal)}</span></td>
                <td><strong>${h.nb_notes_maj || 0}</strong></td>
                <td>${esc(h.details)}</td>
                <td style="font-size:12px;">${esc(h.importe_par)}</td>
              </tr>
            `).join("") : `<tr><td colspan="7" style="text-align:center;padding:20px;">Aucune synchronisation enregistrée pour le moment.</td></tr>`}
          </tbody>
        </table>
      </div>
    </div>
  `;
};

function renderSyncWizardStepHtml() {
  const wz = window.NEBULA_SYNC_WIZARD;

  if (wz.step === 1) {
    return `
      <div class="rule-banner">
        <strong>Étape 1 · Réception des fichiers :</strong> Sélectionnez un ou plusieurs fichiers <code>.biolab</code> reçus des professeurs, du Censeur ou de l'Intendant. Aucune donnée ne sera écrite avant votre validation à l'étape 3.
      </div>
      <div style="display:flex;gap:12px;align-items:center;flex-wrap:wrap;">
        <input type="file" id="central-merge-files" accept=".biolab,.json" multiple class="input" style="max-width:440px;" />
        <button class="btn btn-primary" onclick="startSyncStep2Preview(document.getElementById('central-merge-files'))">
          🔍 Analyser &amp; Vérifier le contenu (Étape 2 →)
        </button>
      </div>
    `;
  }

  if (wz.step === 2) {
    return `
      <div class="rule-banner">
        <strong>Étape 2 · Vérification &amp; Détection des conflits :</strong> Vérifiez ci-dessous l'auteur, la validité cryptographique et la comparaison avec les notes déjà présentes sur ce poste central.
      </div>
      <div class="table-wrap" style="margin-bottom:14px;">
        <table class="data-table">
          <thead>
            <tr>
              <th>Inclure</th>
              <th>Auteur &amp; Profil</th>
              <th>Date du fichier</th>
              <th>Signature</th>
              <th>Nouvelles notes</th>
              <th>Conflits / Modifs</th>
              <th>Déjà identiques</th>
              <th>Salles / Contenu</th>
            </tr>
          </thead>
          <tbody>
            ${wz.previews.map((p) => `
              <tr>
                <td>
                  <input type="checkbox" ${p.autorise && wz.selectedIndices.has(p.index) ? "checked" : ""} ${!p.autorise ? "disabled" : ""} onchange="toggleSyncPreviewSelect(${p.index}, this.checked)" />
                </td>
                <td><strong>${esc(p.author_nom)}</strong><br/><span class="badge badge-blue">${esc(p.author_role)}</span></td>
                <td style="font-size:12px;">${esc(p.exported_at)}</td>
                <td>${p.signature_valide && p.autorise
                  ? `<span class="badge badge-green">HMAC Valide</span>`
                  : `<span class="badge badge-red">${esc(p.erreur || "Rejeté")}</span>`}
                </td>
                <td><strong style="color:#10B981;">+${p.nb_ajouts}</strong></td>
                <td>${p.nb_conflits > 0
                  ? `<span class="badge badge-amber">⚠️ ${p.nb_conflits} modif(s)</span>`
                  : `<span class="badge badge-slate">0 conflit</span>`}
                </td>
                <td>${p.nb_identiques}</td>
                <td style="font-size:12px;">${esc((p.salles_concernees || []).join(", ") || p.resume_contenu)}</td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      </div>

      ${wz.previews.some((p) => (p.conflits_details || []).length > 0) ? `
        <div style="background:rgba(245,158,11,0.12);border:1px solid rgba(245,158,11,0.4);border-radius:11px;padding:12px 14px;margin-bottom:14px;">
          <strong style="color:#FCD34D;">⚠️ Détail des notes existantes qui seront mises à jour si vous validez :</strong>
          <ul style="margin:6px 0 0 18px;font-size:12px;color:#EAF2FF;line-height:1.55;">
            ${wz.previews.flatMap((p) => (p.conflits_details || []).slice(0, 12).map((c) =>
              `<li><strong>${esc(c.eleve)}</strong> (${esc(c.classe)} · ${esc(c.matiere)} T${c.trimestre}) : Base actuelle <code>${esc(c.avant)}</code> → Fichier reçu <code>${esc(c.apres)}</code></li>`
            )).join("")}
          </ul>
        </div>
      ` : ""}

      <div style="display:flex;gap:10px;justify-content:flex-end;">
        <button class="btn btn-outline" onclick="resetSyncWizard()">Annuler</button>
        <button class="btn btn-emerald" onclick="confirmSyncStep3Validation()">
          ✅ Étape 3 · Valider et Fusionner les fichiers sélectionnés
        </button>
      </div>
    `;
  }

  const resList = wz.lastMergeReport || [];
  return `
    <div class="nebula-success-burst" style="background:rgba(16,185,129,0.16);border:1.5px solid #10B981;border-radius:13px;padding:16px 18px;color:#ECFDF5;">
      <div style="font-size:16px;font-weight:900;color:#6EE7B7;margin-bottom:6px;">✅ Étape 3 · Fusion contrôlée terminée avec succès (${resList.length} fichier(s))</div>
      <ul style="margin:6px 0 12px 18px;line-height:1.65;font-size:13px;">
        ${resList.map((r) => `<li><strong>${esc(r.author_nom)}</strong> (${esc(r.author_role)}) : ${esc(r.details)}</li>`).join("")}
      </ul>
      <button class="btn btn-sm btn-outline" onclick="resetSyncWizard()">🔄 Fusionner d'autres fichiers .biolab</button>
    </div>
  `;
}

function resetSyncWizard() {
  window.NEBULA_SYNC_WIZARD = { step: 1, loadedPackages: [], previews: [], selectedIndices: new Set(), lastMergeReport: null };
  if (STATE.page === "sync") renderSync(document.getElementById("app-view"));
}

function toggleSyncPreviewSelect(idx, checked) {
  if (checked) window.NEBULA_SYNC_WIZARD.selectedIndices.add(idx);
  else window.NEBULA_SYNC_WIZARD.selectedIndices.delete(idx);
}

async function startSyncStep2Preview(fileInput) {
  const files = Array.from(fileInput?.files || []);
  if (!files.length) return showToast("Veuillez d'abord sélectionner au moins un fichier .biolab.", true);
  try {
    const packages = [];
    for (const f of files) {
      const txt = await f.text();
      packages.push(JSON.parse(txt));
    }
    const res = await api("/api/sync/previsualiser_fichiers", { method: "POST", body: { packages } });
    const previews = res.previews || [];
    const sel = new Set(previews.filter((p) => p.autorise).map((p) => p.index));
    window.NEBULA_SYNC_WIZARD = {
      step: 2,
      loadedPackages: packages,
      previews,
      selectedIndices: sel,
      lastMergeReport: null,
    };
    await renderSync(document.getElementById("app-view"));
  } catch (err) {
    showToast("Erreur lors de la vérification : " + err.message, true);
  }
}

async function confirmSyncStep3Validation() {
  const wz = window.NEBULA_SYNC_WIZARD;
  const chosen = Array.from(wz.selectedIndices).map((i) => wz.loadedPackages[i]).filter(Boolean);
  if (!chosen.length) return showToast("Aucun fichier valide sélectionné pour la fusion.", true);
  try {
    const res = await api("/api/sync/fusionner_fichiers", { method: "POST", body: { packages: chosen } });
    wz.step = 3;
    wz.lastMergeReport = res.resultats || [];
    await bootstrapApp();
    if (typeof refreshNebulaNotificationCenter === "function") refreshNebulaNotificationCenter();
    await renderSync(document.getElementById("app-view"));
    showToast(`${wz.lastMergeReport.length} fichier(s) .biolab fusionné(s) avec succès !`);
  } catch (err) {
    showToast("Erreur de fusion : " + err.message, true);
  }
}
