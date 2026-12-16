// ==========================================================================
// BIOLAB NEBULA 7.0 — MODULE SCOLARITÉ (static/js/students.js)
// Espace 02 · Scolarité (PDF p. 7) : Historique des parcours scolaires,
// contrôle de complétude des dossiers et impression de la Fiche de Parcours.
// ==========================================================================

window.formatDateNaissanceFr = window.formatDateNaissanceFr || function (isoStr) {
  return typeof fmtDateNaissance === "function" ? fmtDateNaissance(isoStr) : (isoStr || "—");
};

async function openStudentParcoursModal(eleveId) {
  try {
    const data = await api(`/api/nebula/eleve_parcours?eleve_id=${eleveId}`);
    window._lastParcoursData = data;
    const e = data.eleve;
    const syn = data.synthese_annuelle || {};
    const dtNaiss = fmtDateNaissance(e.date_naissance);

    document.getElementById("form-modal-title").textContent = `📜 Parcours Scolaire — ${e.nom} ${e.prenom} (${e.matricule})`;
    document.getElementById("form-modal-body").innerHTML = `
      <div style="background:rgba(8,15,32,0.75);border:1px solid rgba(34,211,238,0.3);border-radius:13px;padding:14px 16px;margin-bottom:14px;">
        <div style="display:flex;justify-content:space-between;align-items:flex-start;flex-wrap:wrap;gap:12px;">
          <div style="display:flex;gap:12px;align-items:center;">
            <div style="width:62px;height:76px;border-radius:9px;border:1.5px solid rgba(34,211,238,0.45);background:#111B32;overflow:hidden;display:flex;align-items:center;justify-content:center;flex-shrink:0;">
              ${data.photo_data_uri
                ? `<img src="${data.photo_data_uri}" alt="Photo" style="width:100%;height:100%;object-fit:cover;" />`
                : `<span style="font-size:11px;color:#9FB2D4;font-weight:800;">PHOTO</span>`}
            </div>
            <div>
              <div style="font-size:16px;font-weight:900;color:#EAF2FF;">${esc(e.nom)} ${esc(e.prenom)}</div>
              <div style="font-size:12px;color:#9FB2D4;margin-top:3px;">
                Matricule : <strong>${esc(e.matricule)}</strong> ${e.iue ? `· IUE : <strong>${esc(e.iue)}</strong>` : ""} ·
                Né(e) le <strong>${esc(dtNaiss)}</strong> à <strong>${esc(e.lieu_naissance || "—")}</strong> · Sexe : <strong>${esc(e.sexe)}</strong>
              </div>
              <div style="font-size:12px;color:#9FB2D4;margin-top:2px;">
                Classe actuelle (${esc(data.annee_actuelle)}) : <strong style="color:#22D3EE;">${esc(e.classe_nom)}</strong> (${esc(e.classe_serie)}) ·
                Statut : <strong>${esc(e.statut_pedagogique)}</strong> · Régime : <strong>${esc(e.regime_tarifaire)}</strong>
                ${e.etablissement_origine ? ` · Établissement d'origine : <strong>${esc(e.etablissement_origine)}</strong>` : ""}
              </div>
            </div>
          </div>
          <div style="display:flex;flex-direction:column;align-items:flex-end;gap:6px;">
            ${data.dossier_complet
              ? `<span class="badge badge-green">✅ Dossier administratif complet</span>`
              : `<span class="badge badge-amber" title="${esc(data.pieces_manquantes.join(', '))}">⚠️ À compléter (${data.pieces_manquantes.length})</span>`}
            <button type="button" class="btn btn-sm btn-outline" onclick="openStudentPhotoModal(${e.id})">📷 Gérer la photo d'identité</button>
          </div>
        </div>
      </div>

      <h4 style="font-size:13.5px;color:#EAF2FF;margin-bottom:8px;">📈 Progression Pédagogique (${esc(data.annee_actuelle)})</h4>
      <div class="table-wrap" style="margin-bottom:14px;">
        <table class="data-table">
          <thead>
            <tr>
              <th>Période</th>
              <th>Matières évaluées</th>
              <th>Moyenne /20</th>
              <th>Rang</th>
              <th>Mention</th>
              <th>Conduite &amp; Assiduité</th>
            </tr>
          </thead>
          <tbody>
            ${(data.trimestres || []).map((t) => `
              <tr>
                <td><strong>Trimestre ${t.trimestre}</strong></td>
                <td>${t.nb_matieres_notees}/${t.total_matieres}</td>
                <td><strong style="color:${t.moyenne !== null && t.moyenne >= 10 ? '#10B981' : '#F59E0B'};">${t.moyenne !== null ? Number(t.moyenne).toFixed(2) : "—"}</strong></td>
                <td>${esc(t.rang)}</td>
                <td><span class="badge badge-blue">${esc(t.mention)}</span></td>
                <td style="font-size:11.5px;">${esc(t.conduite)} · Abs. NJ: ${t.absences_non_justifiees || 0}h · Retards: ${t.retards || 0}</td>
              </tr>
            `).join("")}
            <tr style="font-weight:800;background:rgba(37,99,235,0.12);">
              <td colspan="2">BILAN ANNUEL</td>
              <td>${syn.moyenne_annuelle !== null && syn.moyenne_annuelle !== undefined ? Number(syn.moyenne_annuelle).toFixed(2) + " / 20" : "En cours"}</td>
              <td>${esc(syn.rang_annuel || "—")}</td>
              <td colspan="2">${esc(syn.decision_conseil || "En cours d'année")}</td>
            </tr>
          </tbody>
        </table>
      </div>

      ${(data.annees_archivees && data.annees_archivees.length) ? `
        <h4 style="font-size:13.5px;color:#EAF2FF;margin-bottom:8px;">🏛️ Années Scolaires Antérieures (Archives Lecture Seule)</h4>
        <div class="table-wrap" style="margin-bottom:14px;">
          <table class="data-table">
            <thead><tr><th>Année archivée</th><th>Classe fréquentée</th><th>Statut</th><th>Notes archivées</th></tr></thead>
            <tbody>
              ${data.annees_archivees.map((a) => `
                <tr>
                  <td><strong>${esc(a.annee_scolaire)}</strong></td>
                  <td>${esc(a.classe_nom)}</td>
                  <td>${esc(a.statut_pedagogique)}</td>
                  <td>${a.nb_notes_archivees} note(s)</td>
                </tr>
              `).join("")}
            </tbody>
          </table>
        </div>
      ` : ""}

      ${data.finances ? `
        <h4 style="font-size:13.5px;color:#EAF2FF;margin-bottom:8px;">💳 Récapitulatif Financier (Visible Directeur uniquement)</h4>
        <div style="font-size:12.5px;color:#9FB2D4;padding:10px 12px;border-radius:10px;background:rgba(8,15,32,0.55);border:1px solid rgba(148,163,184,0.18);">
          Frais annuels : <strong style="color:#EAF2FF;">${fmtFCFA(data.finances.frais_annuel)}</strong> ·
          Total versé : <strong style="color:#10B981;">${fmtFCFA(data.finances.total_paye)}</strong> ·
          Reste à payer : <strong style="color:#F59E0B;">${fmtFCFA(data.finances.reste_a_payer)}</strong>
          (${(data.finances.versements || []).length} reçu(s) actif(s))
        </div>
      ` : ""}
    `;
    document.getElementById("form-modal-footer").innerHTML = `
      <button class="btn btn-outline" onclick="closeFormModal()">Fermer</button>
      <button class="btn btn-emerald" onclick="closeFormModal();previewParcoursScolairePrint()">🖨️ Imprimer la Fiche de Parcours (A4)</button>
    `;
    document.getElementById("form-modal").classList.add("open");
    if (typeof ppEnhanceParcoursModal === "function") ppEnhanceParcoursModal(data);
  } catch (err) {
    showToast(err.message, true);
  }
}

function previewParcoursScolairePrint() {
  const data = window._lastParcoursData;
  if (!data) return;
  const e = data.eleve;
  const syn = data.synthese_annuelle || {};
  const ville = STATE.parametres.ville || "Diabo";

  document.getElementById("print-modal-title").textContent = `Fiche de Parcours Scolaire — ${e.nom} ${e.prenom}`;
  document.getElementById("print-modal-body").innerHTML = `
    <div class="official-sheet" style="padding:26px;">
      ${renderOfficialHeaderHtml({ showTopDate: false })}
      <div class="official-doc-title" style="margin:18px 0;">
        <h2>FICHE INDIVIDUELLE DE PARCOURS SCOLAIRE (${esc(data.annee_actuelle)})</h2>
      </div>
      <table class="official-table" style="margin-bottom:16px;">
        <tbody>
          <tr>
            <td style="text-align:left;"><strong>Nom &amp; Prénom(s) :</strong> ${esc(e.nom)} ${esc(e.prenom)}</td>
            <td style="text-align:left;"><strong>Matricule :</strong> ${esc(e.matricule)}</td>
          </tr>
          <tr>
            <td style="text-align:left;"><strong>Date et lieu de naissance :</strong> ${esc(fmtDateNaissance(e.date_naissance))} à ${esc(e.lieu_naissance || "—")}</td>
            <td style="text-align:left;"><strong>Sexe :</strong> ${esc(e.sexe)} · <strong>Classe :</strong> ${esc(e.classe_nom)}</td>
          </tr>
          <tr>
            <td style="text-align:left;"><strong>Régime &amp; Statut :</strong> ${esc(e.regime_tarifaire)} (${esc(e.statut_pedagogique)})${e.etablissement_origine ? `<br><strong>Établissement d'origine :</strong> ${esc(e.etablissement_origine)}` : ""}</td>
            <td style="text-align:left;"><strong>Parent / Tuteur :</strong> ${esc(e.parent_nom || "—")} (${esc(e.parent_telephone || "—")})</td>
          </tr>
        </tbody>
      </table>

      <table class="official-table" style="margin-bottom:18px;">
        <thead>
          <tr><th>Trimestre</th><th>Matières notées</th><th>Moyenne /20</th><th>Rang</th><th>Mention</th><th>Conduite &amp; Absences NJ</th></tr>
        </thead>
        <tbody>
          ${(data.trimestres || []).map((t) => `
            <tr>
              <td>Trimestre ${t.trimestre}</td>
              <td>${t.nb_matieres_notees}/${t.total_matieres}</td>
              <td><strong>${t.moyenne !== null ? Number(t.moyenne).toFixed(2) : "—"}</strong></td>
              <td>${esc(t.rang)}</td>
              <td>${esc(t.mention)}</td>
              <td>${esc(t.conduite)} (${t.absences_non_justifiees || 0}h NJ)</td>
            </tr>
          `).join("")}
          <tr>
            <td colspan="2"><strong>SYNTHÈSE ANNUELLE</strong></td>
            <td><strong>${syn.moyenne_annuelle !== null && syn.moyenne_annuelle !== undefined ? Number(syn.moyenne_annuelle).toFixed(2) : "—"}</strong></td>
            <td><strong>${esc(syn.rang_annuel || "—")}</strong></td>
            <td colspan="2"><strong>${esc(syn.decision_conseil || "En cours")}</strong></td>
          </tr>
        </tbody>
      </table>

      <div style="margin-top:30px;text-align:right;font-size:13px;">
        <div>Fait à ${esc(ville)}, le ${dateFr()}</div>
        <div style="margin-top:8px;font-weight:bold;">${esc(STATE.parametres.chef_etablissement_titre || "Le Directeur")}</div>
        <div style="margin-top:46px;font-weight:bold;">${esc(STATE.parametres.chef_etablissement_nom || "")}</div>
      </div>
    </div>
  `;
  document.getElementById("print-modal").classList.add("open");
}

// ==========================================================================
// VOLET 4A · GESTION DES PHOTOS D'IDENTITÉ HORS-LIGNE & CARTES SCOLAIRES A4
// ==========================================================================
let _webcamStream = null;
window._pendingPhotoDataUri = "";

function stopActiveWebcam() {
  if (_webcamStream) {
    _webcamStream.getTracks().forEach((t) => t.stop());
    _webcamStream = null;
  }
}

async function openStudentPhotoModal(eleveId) {
  stopActiveWebcam();
  const e = STATE.eleves.find((x) => x.id === eleveId);
  if (!e) return;
  const res = await api(`/api/nebula/photos_eleves?eleve_id=${eleveId}`);
  const existingUri = (res.photos || {})[String(eleveId)] || "";
  window._pendingPhotoDataUri = existingUri;

  document.getElementById("form-modal-title").textContent = `📷 Photo d'Identité Scolaire — ${e.nom} ${e.prenom} (${e.classe_nom})`;
  document.getElementById("form-modal-body").innerHTML = `
    <div class="rule-banner">
      <strong>Traitement 100 % local et hors-ligne :</strong> L'image est automatiquement recadrée au format portrait carte scolaire (<code>180×220 px</code>, &lt; 25 Ko) sans quitter votre ordinateur.
    </div>
    <div class="grid-equal" style="align-items:center;">
      <div style="display:flex;flex-direction:column;align-items:center;gap:10px;padding:14px;background:rgba(8,15,32,0.65);border-radius:12px;border:1px solid rgba(34,211,238,0.3);">
        <div id="stu-photo-preview-box" style="width:126px;height:154px;border-radius:10px;border:2px solid #22D3EE;background:#111B32;overflow:hidden;display:flex;align-items:center;justify-content:center;">
          ${existingUri
            ? `<img src="${existingUri}" alt="Photo" style="width:100%;height:100%;object-fit:cover;" />`
            : `<span style="font-size:12px;color:#9FB2D4;">Aucune photo</span>`}
        </div>
        <video id="stu-webcam-video" autoplay playsinline style="display:none;width:180px;border-radius:8px;border:1px solid #22D3EE;"></video>
        <button type="button" id="btn-snap-webcam" class="btn btn-sm btn-emerald" style="display:none;" onclick="captureWebcamFrameToPortrait()">📸 Capturer l'image</button>
      </div>

      <div style="display:flex;flex-direction:column;gap:10px;">
        <div class="form-group">
          <label>Option 1 — Choisir une photo depuis l'ordinateur / clé USB</label>
          <input type="file" accept="image/*" class="input" onchange="handleLocalPhotoFile(this)" />
        </div>
        <div>
          <label style="display:block;font-size:12px;color:#9FB2D4;margin-bottom:5px;">Option 2 — Prendre directement avec la webcam du PC</label>
          <button type="button" class="btn btn-sm btn-outline" onclick="startStudentWebcam()">🎥 Activer la caméra</button>
        </div>
        ${existingUri ? `
          <div style="margin-top:6px;">
            <button type="button" class="btn btn-sm btn-danger-soft" onclick="deleteStudentPhotoNow(${e.id})">🗑️ Supprimer la photo actuelle</button>
          </div>
        ` : ""}
      </div>
    </div>
  `;
  document.getElementById("form-modal-footer").innerHTML = `
    <button class="btn btn-outline" onclick="stopActiveWebcam();closeFormModal()">Annuler</button>
    <button class="btn btn-emerald" onclick="saveStudentPhotoNow(${e.id})">💾 Enregistrer la photo d'identité</button>
  `;
  document.getElementById("form-modal").classList.add("open");
}

function resizeImageElementToPortraitUri(imgSource, srcW, srcH) {
  const targetW = 180;
  const targetH = 220;
  const canvas = document.createElement("canvas");
  canvas.width = targetW;
  canvas.height = targetH;
  const ctx = canvas.getContext("2d");
  ctx.fillStyle = "#ffffff";
  ctx.fillRect(0, 0, targetW, targetH);

  const scale = Math.max(targetW / srcW, targetH / srcH);
  const drawW = srcW * scale;
  const drawH = srcH * scale;
  const dx = (targetW - drawW) / 2;
  const dy = (targetH - drawH) / 2;
  ctx.drawImage(imgSource, dx, dy, drawW, drawH);
  return canvas.toDataURL("image/jpeg", 0.84);
}

function handleLocalPhotoFile(inputEl) {
  const file = inputEl?.files?.[0];
  if (!file) return;
  const reader = new FileReader();
  reader.onload = (ev) => {
    const img = new Image();
    img.onload = () => {
      const uri = resizeImageElementToPortraitUri(img, img.width, img.height);
      window._pendingPhotoDataUri = uri;
      const box = document.getElementById("stu-photo-preview-box");
      if (box) box.innerHTML = `<img src="${uri}" alt="Aperçu" style="width:100%;height:100%;object-fit:cover;" />`;
    };
    img.src = ev.target.result;
  };
  reader.readAsDataURL(file);
}

async function startStudentWebcam() {
  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
    return showToast("Caméra non détectée sur ce navigateur. Utilisez l'import de fichier image.", true);
  }
  try {
    _webcamStream = await navigator.mediaDevices.getUserMedia({ video: { width: 360, height: 440 } });
    const vid = document.getElementById("stu-webcam-video");
    const btn = document.getElementById("btn-snap-webcam");
    if (vid) {
      vid.srcObject = _webcamStream;
      vid.style.display = "block";
    }
    if (btn) btn.style.display = "inline-flex";
  } catch (err) {
    showToast("Impossible d'ouvrir la webcam : " + err.message, true);
  }
}

function captureWebcamFrameToPortrait() {
  const vid = document.getElementById("stu-webcam-video");
  if (!vid || !vid.videoWidth) return;
  const uri = resizeImageElementToPortraitUri(vid, vid.videoWidth, vid.videoHeight);
  window._pendingPhotoDataUri = uri;
  const box = document.getElementById("stu-photo-preview-box");
  if (box) box.innerHTML = `<img src="${uri}" alt="Aperçu" style="width:100%;height:100%;object-fit:cover;" />`;
  stopActiveWebcam();
  vid.style.display = "none";
  const btn = document.getElementById("btn-snap-webcam");
  if (btn) btn.style.display = "none";
}

async function saveStudentPhotoNow(eleveId) {
  stopActiveWebcam();
  if (!window._pendingPhotoDataUri) {
    return showToast("Veuillez d'abord charger ou capturer une photo.", true);
  }
  try {
    await api("/api/nebula/photos_eleves", {
      method: "POST",
      body: { eleve_id: eleveId, photo_data_uri: window._pendingPhotoDataUri },
    });
    closeFormModal();
    showToast("Photo d'identité enregistrée (prête pour les cartes scolaires) !");
  } catch (err) {
    showToast(err.message, true);
  }
}

async function deleteStudentPhotoNow(eleveId) {
  stopActiveWebcam();
  await api("/api/nebula/photos_eleves", { method: "POST", body: { eleve_id: eleveId, delete: true } });
  closeFormModal();
  showToast("Photo supprimée.");
}

// Surcharge enrichie de la Planche des Cartes Scolaires avec Photo d'Identité réelle & Date de naissance JJ/MM/AAAA
window.previewCartesScolaires = async function previewCartesScolairesIllustrees() {
  const cid = Number(document.getElementById("doc-classe-sel").value);
  const cl = STATE.classes.find((c) => c.id === cid);
  const list = STATE.eleves.filter((e) => e.classe_id === cid && e.statut_actif === "Actif");
  let photosMap = {};
  try {
    const pRes = await api(`/api/nebula/photos_eleves?classe_id=${cid}`);
    photosMap = pRes.photos || {};
  } catch (_) {}

  document.getElementById("print-modal-title").textContent = `Cartes d'identité scolaires — ${cl?.nom || ""}`;
  document.getElementById("print-modal-body").innerHTML = `
    <div class="official-sheet">
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:14px;">
        ${list.map((e) => {
          const ph = photosMap[String(e.id)];
          const initials = `${(e.nom || "E")[0]}${(e.prenom || "L")[0]}`.toUpperCase();
          return `
            <div style="border:1.5px solid #1b365d;border-radius:8px;padding:10px;page-break-inside:avoid;font-size:11px;background:#fff;color:#0f172a;">
              <div style="background:#1b365d;color:#fff;padding:5px 8px;border-radius:5px;text-align:center;font-weight:bold;margin-bottom:8px;">
                <div>BURKINA FASO — DPEPS DU GOURMA</div>
                <div style="font-size:11.5px;">${esc(STATE.parametres.nom_etablissement || "CEG DE DIABO")}</div>
                <div style="font-size:9.5px;color:#93c5fd;">CARTE D'IDENTITÉ SCOLAIRE ${esc(STATE.parametres.annee_scolaire || "2026-2027")}</div>
              </div>
              <div style="display:flex;justify-content:space-between;gap:8px;">
                <div style="line-height:1.45;">
                  <div><strong>Nom :</strong> ${esc(e.nom)}</div>
                  <div><strong>Prénom(s) :</strong> ${esc(e.prenom)}</div>
                  <div><strong>Né(e) le :</strong> ${esc(fmtDateNaissance(e.date_naissance))} à ${esc(e.lieu_naissance || "—")}</div>
                  <div><strong>Classe :</strong> <strong>${esc(cl?.nom || "")}</strong> (${esc(e.sexe)})</div>
                  <div><strong>Matricule :</strong> <strong>${esc(e.matricule)}</strong></div>
                  <div><strong>Urgence :</strong> ${esc(e.parent_telephone || "—")}</div>
                  <div style="margin-top:5px;font-size:9.5px;color:#475569;">Cachet &amp; Signature : <em>${esc(STATE.parametres.chef_etablissement_titre || "Le Directeur")}</em></div>
                </div>
                <div style="text-align:center;flex-shrink:0;">
                  <div style="width:62px;height:76px;border:1.5px solid #1b365d;border-radius:4px;overflow:hidden;display:flex;align-items:center;justify-content:center;background:#f8fafc;margin-bottom:4px;">
                    ${ph
                      ? `<img src="${ph}" alt="Photo" style="width:100%;height:100%;object-fit:cover;" />`
                      : `<span style="font-size:13px;font-weight:800;color:#64748b;">${esc(initials)}<br/><small style="font-size:8px;">PHOTO</small></span>`}
                  </div>
                  ${renderQrSvg(e.matricule, 46)}
                </div>
              </div>
            </div>
          `;
        }).join("")}
      </div>
    </div>
  `;
  document.getElementById("print-modal").classList.add("open");
};
