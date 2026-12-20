// ==========================================================================
// BIOLAB NEBULA 7.0 (v7.3) — MODULE EXAMENS NATIONAUX (BEPC/BAC), ORIENTATION,
// BILLETS VIE SCOLAIRE A5, RELEVÉS DEMI-PAGE, SMS/WHATSAPP & ÉCO-PAPIER / LOGO A4
// ==========================================================================

// --------------------------------------------------------------------------
// VOLET 4 — IDENTITÉ VISUELLE OFFICIELLE SUR TOUS LES IMPRIMÉS A4 + ÉCO-PAPIER
// --------------------------------------------------------------------------
window.generateDefaultSchoolEmblemDataUri = function generateDefaultSchoolEmblemDataUri() {
  const nom = (STATE.parametres?.nom_etablissement || "CEG DE DIABO").toUpperCase().slice(0, 28);
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="160" height="160" viewBox="0 0 160 160">
    <defs>
      <linearGradient id="bfTop" x1="0" y1="0" x2="1" y2="0"><stop offset="0%" stop-color="#EF2B2D"/><stop offset="100%" stop-color="#C81E1E"/></linearGradient>
      <linearGradient id="bfBot" x1="0" y1="0" x2="1" y2="0"><stop offset="0%" stop-color="#009E49"/><stop offset="100%" stop-color="#047857"/></linearGradient>
    </defs>
    <circle cx="80" cy="80" r="75" fill="#FFFFFF" stroke="#080F20" stroke-width="4"/>
    <circle cx="80" cy="80" r="67" fill="none" stroke="#1E3A8A" stroke-width="1.6" stroke-dasharray="3,2"/>
    <path d="M 24 68 A 56 56 0 0 1 136 68 Z" fill="url(#bfTop)" opacity="0.92"/>
    <path d="M 24 92 A 56 56 0 0 0 136 92 Z" fill="url(#bfBot)" opacity="0.92"/>
    <rect x="22" y="66" width="116" height="28" fill="#080F20"/>
    <text x="80" y="84" text-anchor="middle" fill="#FCD116" font-family="Arial,sans-serif" font-weight="900" font-size="11.5">CEG DE DIABO</text>
    <polygon points="80,32 84,44 97,44 86,51 90,63 80,55 70,63 74,51 63,44 76,44" fill="#FCD116" stroke="#080F20" stroke-width="0.8"/>
    <path d="M56 105 Q80 98 80 116 Q80 98 104 105 L104 123 Q80 116 80 128 Q80 116 56 123 Z" fill="#FFFFFF" stroke="#080F20" stroke-width="1.6"/>
    <text x="80" y="143" text-anchor="middle" fill="#080F20" font-family="Arial,sans-serif" font-weight="bold" font-size="8.5">GOURMA · BURKINA FASO</text>
  </svg>`;
  return "data:image/svg+xml;base64," + btoa(unescape(encodeURIComponent(svg)));
};

// Surcharge propre de renderOfficialHeaderHtml pour intégrer automatiquement
// le Logo / Blason officiel et le Filigrane discret sur 100 % des états A4 !
window.renderOfficialHeaderHtml = function renderNebulaOfficialHeaderHtml(opts = {}) {
  const showTopDate = opts.showTopDate !== undefined ? opts.showTopDate : false;
  const customDateLabel = opts.customDateLabel || null;
  const compact = Boolean(opts.compact);
  const p = STATE.parametres || {};
  const ville = p.ville || "Diabo";
  const dtStr = customDateLabel || `${esc(ville)}, le ${dateFr()}`;
  const logoUri = (p.logo_etablissement_data_uri || "").trim();
  const filigraneActif = p.filigrane_actif === "1" && logoUri && !compact;

  return `
    ${filigraneActif ? `
      <div style="position:relative;height:0;overflow:visible;pointer-events:none;z-index:0;">
        <img src="${logoUri}" alt="" style="position:absolute;top:170px;left:50%;transform:translateX(-50%);width:290px;height:290px;object-fit:contain;opacity:0.045;" />
      </div>
    ` : ""}
    <div class="official-stamp-row" style="align-items:center;position:relative;z-index:1;">
      <div class="stamp-left" style="${logoUri ? "width:43%;" : ""}">
        <div style="font-weight:bold;">${esc(p.timbre_ligne1 || "MINISTÈRE DE L'ENSEIGNEMENT SECONDAIRE ET DE LA FORMATION PROFESSIONNELLE ET TECHNIQUE")}</div>
        ${compact ? "" : `<div>******************</div>`}
        <div style="font-weight:bold;">${esc(p.timbre_region || "RÉGION DE L'EST")}</div>
        ${compact ? "" : `
          <div>******************</div>
          <div style="font-weight:bold;">${esc(p.timbre_direction_regionale || "DIRECTION RÉGIONALE DE L'ENSEIGNEMENT SECONDAIRE ET DE LA FORMATION PROFESSIONNELLE ET TECHNIQUE")}</div>
          <div>******************</div>
        `}
        <div style="font-weight:bold;">${esc(p.timbre_direction_provinciale || "DIRECTION PROVINCIALE DU GOURMA")}</div>
        ${compact ? "" : `<div>******************</div>`}
        <div style="font-weight:bold;font-size:12px;margin-top:2px;">${esc(p.nom_etablissement || "COLLÈGE D'ENSEIGNEMENT GÉNÉRAL DE DIABO")}</div>
      </div>
      ${logoUri ? `
        <div style="width:14%;text-align:center;padding:0 4px;">
          <img src="${logoUri}" alt="Logo établissement" style="width:${compact ? 50 : 68}px;height:${compact ? 50 : 68}px;object-fit:contain;display:inline-block;" />
        </div>
      ` : ""}
      <div class="stamp-right" style="${logoUri ? "width:41%;" : ""}">
        <div style="font-weight:bold;font-size:12.5px;">${esc(p.pays || "BURKINA FASO")}</div>
        <div>**************</div>
        <div style="font-style:italic;margin-bottom:${compact ? 4 : 10}px;">${esc(p.devise_pays || "La Patrie ou la Mort, Nous Vaincrons")}</div>
        ${showTopDate ? `<div style="margin-top:6px;">${dtStr}</div>` : ""}
        <div style="font-size:11px;margin-top:6px;">Année scolaire : <strong>${esc(p.annee_scolaire || "2026-2027")}</strong></div>
      </div>
    </div>
  `;
};

window.previewEcoDeuxRecusParA4 = async function previewEcoDeuxRecusParA4() {
  const caisseRes = window._lastCaisseData || (await api("/api/caisse"));
  const valides = (caisseRes.paiements || []).filter((p) => !p.annule).slice(0, 20);
  if (!valides.length) return showToast("Aucun reçu valide à imprimer.", true);
  const ville = STATE.parametres.ville || "Diabo";

  const pairs = [];
  for (let i = 0; i < valides.length; i += 2) {
    pairs.push(valides.slice(i, i + 2));
  }

  const renderHalfRecu = (rec) => {
    const qr = renderQrSvg(`${rec.numero_recu}|${rec.matricule}|${rec.montant}`, 54);
    return `
      <div style="border:1.5px solid #000;padding:10px 12px;margin-bottom:8px;page-break-inside:avoid;">
        ${renderOfficialHeaderHtml({ showTopDate: true, compact: true, customDateLabel: `${esc(ville)}, le ${esc(rec.date_paiement)}` })}
        <div style="display:flex;justify-content:space-between;align-items:center;border-top:1px solid #000;border-bottom:1px solid #000;padding:4px 0;margin:5px 0;font-size:12px;">
          <strong>REÇU ÉCO N° ${esc(rec.numero_recu)}</strong>
          <span>Élève : <strong>${esc(rec.nom)} ${esc(rec.prenom)}</strong> (${esc(rec.classe_nom)})</span>
          <strong>${fmtFCFA(rec.montant)}</strong>
        </div>
        <div style="display:flex;justify-content:space-between;align-items:center;font-size:11.5px;">
          <div>
            <div><strong>Matricule :</strong> ${esc(rec.matricule)} · <strong>Mode :</strong> ${esc(rec.mode_paiement)} ${rec.reference ? `(${esc(rec.reference)})` : ""}</div>
            <div><strong>Objet :</strong> ${esc(rec.libelle)}</div>
            <div><strong>Cumul versé :</strong> ${fmtFCFA(rec.cumul_paye_eleve ?? rec.montant)} &nbsp;|&nbsp; <strong>Reste dû :</strong> ${fmtFCFA(rec.reste_actuel ?? 0)}</div>
            <div style="margin-top:8px;display:flex;gap:36px;">
              <span>Signature Parent/Élève : _____________</span>
              <span>L'Intendant : _____________</span>
            </div>
          </div>
          <div style="text-align:center;">${qr}</div>
        </div>
      </div>
    `;
  };

  document.getElementById("print-modal-title").textContent = `Planche Éco-Papier (2 Reçus par page A4) — ${valides.length} reçus`;
  document.getElementById("print-modal-body").innerHTML = pairs.map((pair, idx) => `
    <div class="official-sheet" style="${idx < pairs.length - 1 ? "page-break-after:always;margin-bottom:18px;" : ""}">
      ${renderHalfRecu(pair[0])}
      ${pair[1] ? `
        <div style="text-align:center;font-size:10px;margin:8px 0;letter-spacing:2px;">✂ — — — — — DÉCOUPER ICI (MODE ÉCO-PAPIER : 2 REÇUS PAR A4) — — — — — ✂</div>
        ${renderHalfRecu(pair[1])}
      ` : ""}
    </div>
  `).join("");
  document.getElementById("print-modal").classList.add("open");
};

// --------------------------------------------------------------------------
// VOLET 1 — EXAMENS NATIONAUX (BEPC / BAC), 1er & 2nd TOUR & ORIENTATION
// --------------------------------------------------------------------------
window.renderExamensEtOrientationTab = async function renderExamensEtOrientationTab(container, cid, trim) {
  container.innerHTML = `<div style="padding:18px;color:#9FB2D4;">Calcul de la simulation d'examen (1er &amp; 2nd tour) et des vœux d'orientation…</div>`;
  const data = await api(`/api/nebula/examens?classe_id=${cid}&trimestre=${trim}`);
  window._lastExamensData = data;
  const st = data.statistiques;
  const epr = data.epreuves_2nd_tour || [];
  const ep1 = epr[0] || { code: "EPR1", coefficient: 3 };
  const ep2 = epr[1] || { code: "EPR2", coefficient: 3 };

  container.innerHTML = `
    <div class="rule-banner">
      <strong>🎓 Module Examens Nationaux (${esc(data.type_examen)}) &amp; Orientation Post-3e — CEG de Diabo :</strong>
      Simulation officielle du <strong>1er tour (Admission directe ≥ 10,00/20)</strong>, du <strong>2nd tour de rattrapage (seuil ≥ ${data.seuil_admissible_2nd_tour.toFixed(2)}/20 sur ${esc(ep1.code)} coef. ${ep1.coefficient} &amp; ${esc(ep2.code)} coef. ${ep2.coefficient})</strong> et préparation des <strong>Fiches d'Orientation Post-3e</strong>.
    </div>

    <div style="display:flex;justify-content:space-between;align-items:end;flex-wrap:wrap;gap:10px;margin-bottom:14px;">
      <div style="display:flex;gap:10px;flex-wrap:wrap;">
        <div class="form-group">
          <label>Classe candidate / simulée</label>
          <select class="input" onchange="STATE.selectedClasseId=Number(this.value);renderNotes(document.getElementById('app-view'))">
            ${STATE.classes.map((c) => `<option value="${c.id}" ${c.id === cid ? "selected" : ""}>${esc(c.nom)} — ${esc(c.serie)}</option>`).join("")}
          </select>
        </div>
        <div class="form-group">
          <label>Centre d'examen officiel</label>
          <input type="text" id="ex-centre-global" class="input" value="${esc(data.candidats[0]?.centre_examen || "Centre Secondaire de Diabo")}" style="min-width:210px;" />
        </div>
      </div>

      <div style="display:flex;gap:8px;flex-wrap:wrap;">
        <button class="btn btn-outline" onclick="autoNumberExamPV(${cid})">🔢 Numéroter les N° PV</button>
        <button class="btn btn-emerald" onclick="saveExamensCandidats(${cid}, ${trim})">💾 Enregistrer PV, 2nd Tour &amp; Orientation</button>
        <button class="btn btn-primary" onclick="previewListeCandidatsExamenPrint()">🖨️ Liste Officielle Candidats</button>
        <button class="btn btn-primary" onclick="previewPvExamenBlancPrint()">🖨️ PV Délibération 1er/2nd Tour</button>
        <button class="btn btn-outline" onclick="previewFichesOrientationPrint()">🧭 Fiches d'Orientation (A4)</button>
      </div>
    </div>

    <div class="kpi-grid" style="margin-bottom:14px;">
      <div class="kpi-card">
        <div>
          <div class="kpi-label">Candidats (${esc(data.classe.nom)})</div>
          <div class="kpi-value">${st.total} <span style="font-size:12px;color:#9FB2D4;">(${st.filles}F / ${st.garcons}G)</span></div>
        </div>
      </div>
      <div class="kpi-card">
        <div>
          <div class="kpi-label">Admis d'office au 1er Tour</div>
          <div class="kpi-value" style="color:#10B981;">${st.admis_1er_tour} <span style="font-size:13px;">(${st.taux_1er_tour_pct}%)</span></div>
        </div>
      </div>
      <div class="kpi-card">
        <div>
          <div class="kpi-label">Admissibles au 2nd Tour</div>
          <div class="kpi-value" style="color:#F59E0B;">${st.admissibles_2nd_tour}</div>
        </div>
      </div>
      <div class="kpi-card">
        <div>
          <div class="kpi-label">Taux Global après 2nd Tour</div>
          <div class="kpi-value" style="color:#22D3EE;">${st.taux_global_pct}% <span style="font-size:11px;color:#9FB2D4;">(F:${st.taux_filles_pct}% · G:${st.taux_garcons_pct}%)</span></div>
        </div>
      </div>
    </div>

    <div class="table-wrap">
      <table class="data-table" id="examens-table">
        <thead>
          <tr>
            <th>N° PV / Table</th>
            <th>Candidat(e)</th>
            <th>EPS</th>
            <th>Moy. 1er Tour</th>
            <th>Verdict 1er Tour &amp; Pts à rattraper</th>
            <th>2nd Tour ${esc(ep1.code)} /20</th>
            <th>2nd Tour ${esc(ep2.code)} /20</th>
            <th>Verdict Final</th>
            <th>Profil Sci / Lit</th>
            <th>Vœu 1 &amp; Avis Orientation</th>
          </tr>
        </thead>
        <tbody>
          ${data.candidats.map((c) => {
            const badge1 = c.verdict_1er_tour.includes("ADMIS(E)") ? "badge-green" : (c.verdict_1er_tour.includes("ADMISSIBLE") ? "badge-amber" : "badge-red");
            const badgeF = c.verdict_final.includes("ADMIS(E)") ? "badge-green" : (c.verdict_final.includes("ADMISSIBLE") ? "badge-amber" : "badge-red");
            return `
              <tr data-eleve-id="${c.eleve_id}">
                <td><input type="text" class="input ex-pv" value="${esc(c.numero_pv)}" style="width:128px;font-family:monospace;" /></td>
                <td>
                  <strong>${esc(c.nom)} ${esc(c.prenom)}</strong>
                  <div style="font-size:11px;opacity:0.75;">${esc(c.sexe)} · Né(e) ${esc(fmtDateNaissance(c.date_naissance))}</div>
                </td>
                <td>
                  <select class="input ex-eps" style="width:84px;">
                    <option value="Apte" ${c.aptitude_eps === "Apte" ? "selected" : ""}>Apte</option>
                    <option value="Inapte" ${c.aptitude_eps === "Inapte" ? "selected" : ""}>Inapte</option>
                  </select>
                </td>
                <td><strong>${c.moyenne_1er_tour !== null ? Number(c.moyenne_1er_tour).toFixed(2) : "—"}</strong></td>
                <td>
                  <span class="badge ${badge1}">${esc(c.verdict_1er_tour)}</span>
                  ${c.verdict_1er_tour === "ADMISSIBLE 2nd TOUR" ? `<div style="font-size:11px;color:#F59E0B;margin-top:2px;">À rattraper : <strong>+${c.points_a_rattraper} pts</strong></div>` : ""}
                </td>
                <td>
                  <input type="number" step="0.25" min="0" max="20" class="input ex-n2-1" style="width:74px;"
                    value="${c.note_2nd_tour_ecrit1 ?? ""}" placeholder="—" ${c.verdict_1er_tour === "ADMISSIBLE 2nd TOUR" ? "" : "disabled"} />
                </td>
                <td>
                  <input type="number" step="0.25" min="0" max="20" class="input ex-n2-2" style="width:74px;"
                    value="${c.note_2nd_tour_ecrit2 ?? ""}" placeholder="—" ${c.verdict_1er_tour === "ADMISSIBLE 2nd TOUR" ? "" : "disabled"} />
                </td>
                <td>
                  <span class="badge ${badgeF}">${esc(c.verdict_final)}</span>
                  ${c.moyenne_apres_2nd_tour !== null ? `<div style="font-size:11px;">Moy. 2nd T : <strong>${Number(c.moyenne_apres_2nd_tour).toFixed(2)}</strong></div>` : ""}
                </td>
                <td style="font-size:11.5px;">
                  Sci: <strong>${c.moyenne_scientifique !== null ? Number(c.moyenne_scientifique).toFixed(2) : "—"}</strong><br/>
                  Lit: <strong>${c.moyenne_litteraire !== null ? Number(c.moyenne_litteraire).toFixed(2) : "—"}</strong>
                </td>
                <td>
                  <select class="input ex-voeu1" style="margin-bottom:4px;font-size:12px;">
                    ${["2nde C", "2nde A", "Enseignement Technique / FPT", "Terminale D", "Terminale A4", "Études Supérieures / Concours", "Redoublement"].map((opt) => `<option value="${esc(opt)}" ${c.voeu_orientation_1 === opt ? "selected" : ""}>${esc(opt)}</option>`).join("")}
                  </select>
                  <input type="text" class="input ex-avis" value="${esc(c.avis_conseil_orientation)}" style="font-size:11.5px;" placeholder="Avis du conseil..." />
                </td>
              </tr>
            `;
          }).join("")}
        </tbody>
      </table>
    </div>
  `;
};

window.autoNumberExamPV = function autoNumberExamPV(cid) {
  const prefix = `PV-DIABO-${String(cid).padStart(2, "0")}`;
  document.querySelectorAll("#examens-table tbody tr").forEach((tr, idx) => {
    const inp = tr.querySelector(".ex-pv");
    if (inp) inp.value = `${prefix}${String(idx + 1).padStart(3, "0")}`;
  });
  showToast("Numéros PV séquentiels générés ! Cliquez sur « Enregistrer » pour sauvegarder.");
};

window.saveExamensCandidats = async function saveExamensCandidats(cid, trim) {
  const centre = document.getElementById("ex-centre-global")?.value.trim() || "Centre Secondaire de Diabo";
  const lignes = [];
  document.querySelectorAll("#examens-table tbody tr").forEach((tr) => {
    lignes.push({
      eleve_id: Number(tr.dataset.eleveId),
      numero_pv: tr.querySelector(".ex-pv")?.value || "",
      centre_examen: centre,
      aptitude_eps: tr.querySelector(".ex-eps")?.value || "Apte",
      note_2nd_tour_ecrit1: tr.querySelector(".ex-n2-1")?.value ?? "",
      note_2nd_tour_ecrit2: tr.querySelector(".ex-n2-2")?.value ?? "",
      voeu_orientation_1: tr.querySelector(".ex-voeu1")?.value || "",
      avis_conseil_orientation: tr.querySelector(".ex-avis")?.value || "",
    });
  });
  await api("/api/nebula/examens", { method: "POST", body: { classe_id: cid, lignes } });
  showToast("Données d'examen, simulation 2nd tour et orientation enregistrées !");
  await renderExamensEtOrientationTab(document.getElementById("notes-inner-body"), cid, trim);
};

window.previewListeCandidatsExamenPrint = function previewListeCandidatsExamenPrint() {
  const d = window._lastExamensData;
  if (!d) return;
  const ville = STATE.parametres.ville || "Diabo";
  document.getElementById("print-modal-title").textContent = `Liste Officielle des Candidats ${d.type_examen} — ${d.classe.nom}`;
  document.getElementById("print-modal-body").innerHTML = `
    <div class="official-sheet" style="padding:20px 24px;">
      ${renderOfficialHeaderHtml({ showTopDate: false })}
      <div class="official-doc-title" style="margin:12px 0;">
        <h2>LISTE OFFICIELLE DES CANDIDATS PRÉSENTÉS — ${esc(d.type_examen)}</h2>
        <div style="font-size:12px;margin-top:3px;">Classe : <strong>${esc(d.classe.nom)}</strong> · Centre : <strong>${esc(d.candidats[0]?.centre_examen || "Diabo")}</strong> · Effectif : <strong>${d.statistiques.total} (${d.statistiques.filles}F / ${d.statistiques.garcons}G)</strong></div>
      </div>
      <table class="official-table" style="font-size:11.5px;">
        <thead>
          <tr><th>N°</th><th>N° PV / Table</th><th>Matricule</th><th>Nom &amp; Prénom(s)</th><th>Sexe</th><th>Date &amp; Lieu de Naissance</th><th>Aptitude EPS</th><th>Émargement Candidat</th></tr>
        </thead>
        <tbody>
          ${d.candidats.map((c) => `
            <tr>
              <td style="text-align:center;">${c.ordre}</td>
              <td style="font-family:monospace;font-weight:bold;">${esc(c.numero_pv)}</td>
              <td>${esc(c.matricule)}</td>
              <td><strong>${esc(c.nom)}</strong> ${esc(c.prenom)}</td>
              <td style="text-align:center;">${esc(c.sexe)}</td>
              <td>${esc(fmtDateNaissance(c.date_naissance))} ${c.lieu_naissance ? `à ${esc(c.lieu_naissance)}` : ""}</td>
              <td style="text-align:center;">${esc(c.aptitude_eps)}</td>
              <td style="width:110px;"></td>
            </tr>
          `).join("")}
        </tbody>
      </table>
      <div style="display:flex;justify-content:space-between;margin-top:22px;font-size:12px;">
        <div>Le Censeur / Responsable des Examens</div>
        <div style="text-align:center;"><div>${esc(ville)}, le ${dateFr()}</div><strong>${esc(STATE.parametres.chef_etablissement_titre || "Le Directeur")}</strong></div>
      </div>
    </div>
  `;
  document.getElementById("print-modal").classList.add("open");
};

window.previewPvExamenBlancPrint = function previewPvExamenBlancPrint() {
  const d = window._lastExamensData;
  if (!d) return;
  const st = d.statistiques;
  const ville = STATE.parametres.ville || "Diabo";
  document.getElementById("print-modal-title").textContent = `PV Délibération Examen Blanc ${d.type_examen} — ${d.classe.nom}`;
  document.getElementById("print-modal-body").innerHTML = `
    <div class="official-sheet" style="padding:20px 24px;">
      ${renderOfficialHeaderHtml({ showTopDate: false })}
      <div class="official-doc-title" style="margin:12px 0;">
        <h2>PROCÈS-VERBAL DE DÉLIBÉRATION — ${esc(d.type_examen)} (SESSION BLANCHE T${d.trimestre})</h2>
        <div style="font-size:12px;margin-top:3px;">Admis 1er Tour : <strong>${st.admis_1er_tour}/${st.total} (${st.taux_1er_tour_pct}%)</strong> · Admissibles 2nd Tour : <strong>${st.admissibles_2nd_tour}</strong> · Total Admis après 2nd Tour : <strong>${st.admis_apres_2nd_tour}/${st.total} (${st.taux_global_pct}%)</strong></div>
      </div>
      <table class="official-table" style="font-size:11.2px;">
        <thead>
          <tr><th>N° PV</th><th>Nom &amp; Prénom(s)</th><th>Sexe</th><th>Total Pts</th><th>Moy. 1er Tour</th><th>Décision 1er Tour</th><th>Moy. 2nd Tour</th><th>Décision Définitive</th></tr>
        </thead>
        <tbody>
          ${d.candidats.map((c) => `
            <tr>
              <td style="font-family:monospace;">${esc(c.numero_pv)}</td>
              <td><strong>${esc(c.nom)}</strong> ${esc(c.prenom)}</td>
              <td style="text-align:center;">${esc(c.sexe)}</td>
              <td style="text-align:center;">${c.total_points} / ${c.total_coefs * 20}</td>
              <td style="text-align:center;font-weight:bold;">${c.moyenne_1er_tour !== null ? Number(c.moyenne_1er_tour).toFixed(2) : "—"}</td>
              <td style="text-align:center;">${esc(c.verdict_1er_tour)}</td>
              <td style="text-align:center;">${c.moyenne_apres_2nd_tour !== null ? Number(c.moyenne_apres_2nd_tour).toFixed(2) : "—"}</td>
              <td style="font-weight:bold;">${esc(c.verdict_final)}</td>
            </tr>
          `).join("")}
        </tbody>
      </table>
      <div style="display:flex;justify-content:space-between;margin-top:22px;font-size:12px;">
        <div>Le Président du Jury / Censeur</div>
        <div style="text-align:center;"><div>${esc(ville)}, le ${dateFr()}</div><strong>${esc(STATE.parametres.chef_etablissement_titre || "Le Directeur")}</strong></div>
      </div>
    </div>
  `;
  document.getElementById("print-modal").classList.add("open");
};

window.previewFichesOrientationPrint = function previewFichesOrientationPrint() {
  const d = window._lastExamensData;
  if (!d) return;
  const ville = STATE.parametres.ville || "Diabo";
  const pairs = [];
  for (let i = 0; i < d.candidats.length; i += 2) {
    pairs.push(d.candidats.slice(i, i + 2));
  }
  const renderFiche = (c) => `
    <div style="border:1.5px solid #0f172a;padding:12px 14px;margin-bottom:10px;page-break-inside:avoid;">
      ${renderOfficialHeaderHtml({ showTopDate: false, compact: true })}
      <div style="text-align:center;border-top:1px solid #000;border-bottom:1px solid #000;padding:4px 0;margin:6px 0;font-weight:bold;font-size:12.5px;">
        FICHE INDIVIDUELLE D'ORIENTATION SCOLAIRE — ${esc(d.classe.nom)} (${esc(d.annee_scolaire)})
      </div>
      <div style="font-size:11.8px;line-height:1.55;">
        <div><strong>Élève :</strong> ${esc(c.nom)} ${esc(c.prenom)} (${esc(c.matricule)}) · <strong>Né(e) le :</strong> ${esc(fmtDateNaissance(c.date_naissance))} · <strong>N° PV :</strong> ${esc(c.numero_pv)}</div>
        <div><strong>Moyenne Générale :</strong> ${c.moyenne_1er_tour !== null ? Number(c.moyenne_1er_tour).toFixed(2) + "/20" : "—"} &nbsp;|&nbsp; <strong>Pôle Scientifique (MATH/PC/SVT) :</strong> ${c.moyenne_scientifique !== null ? Number(c.moyenne_scientifique).toFixed(2) + "/20" : "—"} &nbsp;|&nbsp; <strong>Pôle Littéraire :</strong> ${c.moyenne_litteraire !== null ? Number(c.moyenne_litteraire).toFixed(2) + "/20" : "—"}</div>
        <div style="margin-top:4px;"><strong>1er Vœu de l'élève / famille :</strong> ${esc(c.voeu_orientation_1)} &nbsp;|&nbsp; <strong>Avis motivé du Conseil :</strong> <strong>${esc(c.avis_conseil_orientation)}</strong></div>
        <div style="display:flex;justify-content:space-between;margin-top:12px;font-size:11px;">
          <span>Visa du Parent / Tuteur : _______________</span>
          <span>Le Professeur Principal : _______________</span>
          <span>${esc(ville)}, ${esc(STATE.parametres.chef_etablissement_titre || "Le Directeur")} : _______________</span>
        </div>
      </div>
    </div>
  `;
  document.getElementById("print-modal-title").textContent = `Fiches d'Orientation (${d.classe.nom}) — Format Éco 2 par A4`;
  document.getElementById("print-modal-body").innerHTML = pairs.map((p, i) => `
    <div class="official-sheet" style="${i < pairs.length - 1 ? "page-break-after:always;margin-bottom:16px;" : ""}">
      ${renderFiche(p[0])}
      ${p[1] ? `<div style="text-align:center;font-size:10px;margin:6px 0;">✂ — — — — — — — — — — — — — — — — — — — — ✂</div>${renderFiche(p[1])}` : ""}
    </div>
  `).join("");
  document.getElementById("print-modal").classList.add("open");
};

// --------------------------------------------------------------------------
// VOLET 2 — VIE SCOLAIRE ENRICHIE : ASSIDUITÉ + BILLETS A5 + SMS / WHATSAPP
// --------------------------------------------------------------------------
function centerActiveVsTab() {
  const tabs = document.querySelector(".vs-tabs");
  const active = tabs?.querySelector(".vs-tab.active");
  if (!tabs || !active || tabs.scrollWidth <= tabs.clientWidth) return;
  tabs.scrollTo({
    left: Math.max(0, active.offsetLeft - (tabs.clientWidth - active.offsetWidth) / 2),
    behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth",
  });
}

function handleVsTabKeydown(ev) {
  const keys = ["ArrowLeft", "ArrowRight", "Home", "End"];
  if (!keys.includes(ev.key)) return;
  const tabs = [...ev.currentTarget.querySelectorAll(".vs-tab")];
  if (!tabs.length) return;
  const current = Math.max(0, tabs.indexOf(document.activeElement));
  let next = current;
  if (ev.key === "ArrowLeft") next = (current - 1 + tabs.length) % tabs.length;
  if (ev.key === "ArrowRight") next = (current + 1) % tabs.length;
  if (ev.key === "Home") next = 0;
  if (ev.key === "End") next = tabs.length - 1;
  ev.preventDefault();
  window._vsFocusTabId = tabs[next].id;
  tabs[next].click();
}

function finishVieScolaireRender() {
  const focusTabId = window._vsFocusTabId || "";
  window._vsFocusTabId = "";
  requestAnimationFrame(() => {
    centerActiveVsTab();
    if (focusTabId) document.getElementById(focusTabId)?.focus({ preventScroll: true });
  });
}

function updateVsLivePreview(el) {
  const row = el.closest("tr");
  if (!row) return;
  const statut = row.querySelector(".vs-statut")?.value || "RAS";
  const sanctions = row.querySelector(".vs-sanc")?.value.trim() || "";
  const anj = Number(row.querySelector(".vs-anj")?.value || 0);
  let label = "Bonne";
  if (statut && statut !== "RAS") label = sanctions ? `${statut} — ${sanctions}` : statut;
  else if (sanctions) label = `Passable — ${sanctions}`;
  else if (anj >= 10) label = "Passable (Absences non justifiées)";
  const badge = row.querySelector(".vs-bulletin");
  if (badge) {
    badge.textContent = label;
    badge.className = `badge vs-bulletin ${label === "Bonne" ? "badge-green" : "badge-amber"}`;
  }

  const rows = [...document.querySelectorAll("#vs-table tbody tr")];
  const totalAnj = rows.reduce((sum, tr) => sum + Number(tr.querySelector(".vs-anj")?.value || 0), 0);
  const totalRetards = rows.reduce((sum, tr) => sum + Number(tr.querySelector(".vs-ret")?.value || 0), 0);
  const signalements = rows.filter((tr) => tr.querySelector(".vs-bulletin")?.textContent !== "Bonne").length;
  const anjEl = document.getElementById("vs-sum-anj");
  const retEl = document.getElementById("vs-sum-retards");
  const sigEl = document.getElementById("vs-sum-signalements");
  if (anjEl) anjEl.textContent = `${totalAnj} h`;
  if (retEl) retEl.textContent = String(totalRetards);
  if (sigEl) sigEl.textContent = String(signalements);
}

window.renderVieScolaire = async function renderNebulaVieScolaire(view) {
  const trim = getActiveTrimestre();
  const cid = Number(STATE.selectedClasseId || STATE.classes[0]?.id);
  STATE.selectedClasseId = cid;
  const sub = STATE.vsSubtab || "assiduite";
  const vsTabs = [
    ["assiduite", "📋", "Assiduité", "Assiduité et conduite"],
    ["sanctions", "⚖️", "Sanctions & Retraits", "Sanctions disciplinaires et retraits sur la note pondérée"],
    ["abandon", "🚨", "Alertes Abandon", "Élèves sans signalement depuis 30 jours ou plus"],
    ["besoins", "🧩", "Besoins particuliers", "Handicap, élèves déplacés internes et orphelins"],
    ["billets", "🎫", "Billets & convocations", "Billets d'entrée, de sortie et convocations"],
    ["parents_sms", "📲", "Parents & SMS", "Relevés et diffusion SMS ou WhatsApp"],
  ];

  view.innerHTML = `
    <div class="card vs-workspace">
      <div class="subtabs vs-tabs" role="tablist" aria-label="Vie scolaire" onkeydown="handleVsTabKeydown(event)">
        ${vsTabs.map(([id, icon, label, fullLabel], idx) => `
          <button type="button" class="subtab vs-tab ${sub === id ? "active" : ""}"
            id="vs-tab-${id}" data-tab="${id}" role="tab" aria-selected="${sub === id}"
            aria-controls="vs-inner-body" aria-label="${esc(fullLabel)}" tabindex="${sub === id ? "0" : "-1"}"
            onclick="STATE.vsSubtab='${id}';navigateTo('viescolaire')">
            <span class="vs-tab-number">${String(idx + 1).padStart(2, "0")}</span>
            <span class="vs-tab-icon" aria-hidden="true">${icon}</span><span>${esc(label)}</span>
          </button>
        `).join("")}
      </div>
      <div class="card-body" id="vs-inner-body" role="tabpanel" aria-labelledby="vs-tab-${esc(sub)}">Chargement…</div>
    </div>
  `;

  const inner = document.getElementById("vs-inner-body");

  if (sub === "assiduite") {
    const res = await api(`/api/vie_scolaire?classe_id=${cid}&trimestre=${trim}`);
    const totalAnj = res.lignes.reduce((sum, l) => sum + Number(l.absences_non_justifiees_h || 0), 0);
    const totalRetards = res.lignes.reduce((sum, l) => sum + Number(l.retards || 0), 0);
    const signalements = res.lignes.filter((l) => l.conduite_bulletin !== "Bonne").length;
    inner.innerHTML = `
      <div class="vs-header">
        <div class="vs-header-copy"><h3>Assiduité &amp; conduite · Trimestre ${trim}</h3><p>Sans signalement, la conduite affichée sur le bulletin est automatiquement « Bonne ».</p></div>
        <div class="vs-header-actions">
          <div class="form-group"><label for="vs-classe">Classe</label><select id="vs-classe" class="input" onchange="STATE.selectedClasseId=Number(this.value);renderVieScolaire(document.getElementById('app-view'))">${STATE.classes.map((c) => `<option value="${c.id}" ${c.id === cid ? "selected" : ""}>${esc(c.nom)}</option>`).join("")}</select></div>
          <button type="button" class="btn btn-primary" onclick="saveVieScolaire(${trim})">💾 Enregistrer</button>
        </div>
      </div>
      <div class="vs-summary">
        <div><span>Élèves suivis</span><strong>${res.lignes.length}</strong></div>
        <div><span>Absences non justifiées</span><strong id="vs-sum-anj" class="is-warning">${totalAnj} h</strong></div>
        <div><span>Retards cumulés</span><strong id="vs-sum-retards">${totalRetards}</strong></div>
        <div><span>Signalements</span><strong id="vs-sum-signalements" class="is-warning">${signalements}</strong></div>
      </div>
      <div class="table-wrap vs-table-wrap">
        <table class="data-table" id="vs-table">
          <thead>
            <tr>
              <th>Élève</th>
              <th>Abs. Justifiées (h)</th>
              <th>Abs. Non Justifiées (h)</th>
              <th>Retards</th>
              <th>Signalement Conduite</th>
              <th>Motif / Sanction éventuelle</th>
              <th>Affichage Bulletin</th>
            </tr>
          </thead>
          <tbody>
            ${res.lignes.map((l) => `
              <tr data-eleve-id="${l.eleve_id}">
                <td><strong>${esc(l.nom)}</strong> ${esc(l.prenom)}<div class="vs-student-matricule">${esc(l.matricule)}</div></td>
                <td data-label="Abs. justifiées (h)"><input type="number" class="input vs-aj" style="width:74px;" min="0" value="${l.absences_justifiees_h}" aria-label="Absences justifiées — ${esc(l.nom)} ${esc(l.prenom)}" oninput="updateVsLivePreview(this)" /></td>
                <td data-label="Abs. non justifiées (h)"><input type="number" class="input vs-anj" style="width:74px;" min="0" value="${l.absences_non_justifiees_h}" aria-label="Absences non justifiées — ${esc(l.nom)} ${esc(l.prenom)}" oninput="updateVsLivePreview(this)" /></td>
                <td data-label="Retards"><input type="number" class="input vs-ret" style="width:70px;" min="0" value="${l.retards}" aria-label="Retards — ${esc(l.nom)} ${esc(l.prenom)}" oninput="updateVsLivePreview(this)" /></td>
                <td data-label="Signalement conduite">
                  <select class="input vs-statut" aria-label="Conduite — ${esc(l.nom)} ${esc(l.prenom)}" onchange="updateVsLivePreview(this)">
                    <option value="RAS" ${l.conduite_statut === "RAS" ? "selected" : ""}>Rien à signaler (Bonne)</option>
                    <option value="Passable" ${l.conduite_statut === "Passable" ? "selected" : ""}>Passable</option>
                    <option value="Médiocre (Avertissement)" ${l.conduite_statut.includes("Médiocre") ? "selected" : ""}>Médiocre (Avertissement)</option>
                    <option value="Mauvaise (Blâme)" ${l.conduite_statut.includes("Mauvaise") ? "selected" : ""}>Mauvaise (Blâme)</option>
                  </select>
                </td>
                <td data-label="Motif / Sanction"><input type="text" class="input vs-sanc" value="${esc(l.sanctions)}" placeholder="Néant (aucun signalement)" aria-label="Motif ou sanction — ${esc(l.nom)} ${esc(l.prenom)}" oninput="updateVsLivePreview(this)" /></td>
                <td data-label="Affichage bulletin"><span class="badge vs-bulletin ${l.conduite_bulletin === 'Bonne' ? 'badge-green' : 'badge-amber'}">${esc(l.conduite_bulletin)}</span></td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      </div>
    `;
    finishVieScolaireRender();
    return;
  }

  if (sub === "sanctions") {
    const res = await api(`/api/vie_scolaire/sanctions?classe_id=${cid}&trimestre=${trim}`);
    const elRes2 = await api(`/api/eleves?classe_id=${cid}`);
    const elevesClasse2 = (elRes2.eleves || []).filter((e) => e.statut_actif === "Actif" && e.classe_id === cid);
    inner.innerHTML = `
      <div class="vs-header">
        <div class="vs-header-copy"><h3>Sanctions &amp; retraits sur la note pondérée · Trimestre ${trim}</h3><p>Chaque sanction retire des points du total pondéré du bulletin de l'élève (barème ci-dessous, hors exclusion définitive qui relève du conseil de discipline).</p></div>
        <div class="vs-header-actions">
          <div class="form-group"><label for="sanc-classe">Classe</label><select id="sanc-classe" class="input" onchange="STATE.selectedClasseId=Number(this.value);renderVieScolaire(document.getElementById('app-view'))">${STATE.classes.map((c) => `<option value="${c.id}" ${c.id === cid ? "selected" : ""}>${esc(c.nom)}</option>`).join("")}</select></div>
        </div>
      </div>
      <section class="ticket-form-panel">
        <div class="ticket-form-grid">
          <div class="form-group">
            <label for="sanc-eleve">Élève concerné *</label>
            <select id="sanc-eleve" class="input">${elevesClasse2.map((e) => `<option value="${e.id}">${esc(e.nom)} ${esc(e.prenom)} (${esc(e.matricule)})</option>`).join("")}</select>
          </div>
          <div class="form-group">
            <label for="sanc-type">Type de sanction *</label>
            <select id="sanc-type" class="input">
              ${res.bareme.map((b) => `<option value="${b.type}">${esc(b.label)}${b.points > 0 ? ` (-${b.points} pt)` : ""}</option>`).join("")}
            </select>
          </div>
          <div class="form-group">
            <label for="sanc-date">Date des faits</label>
            <input type="date" id="sanc-date" class="input" value="${new Date().toISOString().slice(0, 10)}" />
          </div>
          <div class="form-group">
            <label for="sanc-motif">Motif *</label>
            <input type="text" id="sanc-motif" class="input" placeholder="Ex: Bagarre en cour de récréation" />
          </div>
          <div class="ticket-actions">
            <button type="button" class="btn btn-emerald" onclick="submitSanctionDisciplinaire(${trim})">➕ Enregistrer la sanction</button>
          </div>
        </div>
      </section>
      <div class="table-wrap">
        <table class="data-table">
          <thead><tr><th>Date</th><th>Élève</th><th>Sanction</th><th>Points retirés</th><th>Motif</th><th>Saisie par</th><th>Action</th></tr></thead>
          <tbody>
            ${res.sanctions.length ? res.sanctions.map((s) => `
              <tr>
                <td>${esc(s.date_sanction)}</td>
                <td><strong>${esc(s.nom)}</strong> ${esc(s.prenom)}</td>
                <td>${esc((res.bareme.find((b) => b.type === s.type_sanction) || {}).label || s.type_sanction)}</td>
                <td style="text-align:center;color:#b91c1c;">${s.points > 0 ? `- ${s.points}` : "—"}</td>
                <td>${esc(s.motif)}</td>
                <td>${esc(s.saisi_par)}</td>
                <td><button type="button" class="btn btn-sm btn-outline" onclick="annulerSanctionDisciplinaire(${s.id}, ${trim})">Annuler</button></td>
              </tr>
            `).join("") : `<tr><td colspan="7" style="text-align:center;color:#64748b;">Aucune sanction enregistrée pour cette classe ce trimestre.</td></tr>`}
          </tbody>
        </table>
      </div>
    `;
    finishVieScolaireRender();
    return;
  }

  if (sub === "abandon") {
    const res = await api(`/api/vie_scolaire/alertes_abandon`);
    inner.innerHTML = `
      <div class="vs-header">
        <div class="vs-header-copy"><h3>Alertes Abandon</h3><p>Élèves ayant accumulé ${res.seuil_jours} jours ou plus d'absence non justifiée sans aucun signalement (justification, contact famille, observation). Le logiciel alerte seulement : la confirmation du statut Abandon reste une décision du Directeur.</p></div>
      </div>
      ${res.alertes.length ? `
      <div class="table-wrap">
        <table class="data-table">
          <thead><tr><th>Élève</th><th>Classe</th><th>Jours sans signalement</th><th>Dernier signalement</th><th>Actions</th></tr></thead>
          <tbody>
            ${res.alertes.map((a) => `
              <tr>
                <td><strong>${esc(a.nom)}</strong> ${esc(a.prenom)}<div class="vs-student-matricule">${esc(a.matricule)}</div></td>
                <td>${esc(a.classe_nom)}</td>
                <td style="text-align:center;"><span class="badge badge-amber">${a.jours_absence_non_signalee} j</span></td>
                <td>${esc(a.dernier_signalement_date) || "Jamais"}</td>
                <td>
                  <button type="button" class="btn btn-sm btn-outline" onclick="signalerEleveAbandon(${a.id})">📞 Signaler un contact</button>
                  ${STATE.user?.role === "DIRECTEUR" ? `<button type="button" class="btn btn-sm btn-danger-soft" onclick="confirmerEleveAbandon(${a.id})">Confirmer l'Abandon</button>` : ""}
                </td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      </div>` : `<div class="vs-empty-state"><span>✅</span><strong>Aucune alerte</strong><p>Aucun élève n'a accumulé ${res.seuil_jours} jours d'absence non justifiée sans signalement.</p></div>`}
    `;
    finishVieScolaireRender();
    return;
  }

  if (sub === "besoins") {
    const res = await api(`/api/vie_scolaire/besoins_particuliers?classe_id=${cid}`);
    inner.innerHTML = `
      <div class="vs-header">
        <div class="vs-header-copy"><h3>Élèves à besoins particuliers</h3><p>Handicap, situation d'orphelin et élèves déplacés internes (EDI), avec statistiques pour le Conseil de classe et les rapports DPEPS.</p></div>
        <div class="vs-header-actions">
          <div class="form-group"><label for="besoins-classe">Classe</label><select id="besoins-classe" class="input" onchange="STATE.selectedClasseId=Number(this.value);renderVieScolaire(document.getElementById('app-view'))">${STATE.classes.map((c) => `<option value="${c.id}" ${c.id === cid ? "selected" : ""}>${esc(c.nom)}</option>`).join("")}</select></div>
        </div>
      </div>
      <div class="vs-summary">
        <div><span>Élèves actifs</span><strong>${res.stats.total_actifs}</strong></div>
        <div><span>Handicap visuel</span><strong>${res.stats.handicap.Visuel}</strong></div>
        <div><span>Handicap moteur</span><strong>${res.stats.handicap.Moteur}</strong></div>
        <div><span>Handicap auditif</span><strong>${res.stats.handicap.Auditif}</strong></div>
        <div><span>Handicap mental</span><strong>${res.stats.handicap.Mental}</strong></div>
        <div><span>Orphelins (père)</span><strong>${res.stats.orphelins.Pere}</strong></div>
        <div><span>Orphelins (mère)</span><strong>${res.stats.orphelins.Mere}</strong></div>
        <div><span>Orphelins (2 parents)</span><strong>${res.stats.orphelins.Total}</strong></div>
        <div><span>Déplacés internes (EDI)</span><strong>${res.stats.deplaces_internes}</strong></div>
      </div>
      <h4 style="margin:14px 0 8px;color:#1b365d;">Classer les élèves de ${esc(STATE.classes.find((c) => c.id === cid)?.nom || "")}</h4>
      <div class="table-wrap">
        <table class="data-table">
          <thead><tr><th>Élève</th><th>Handicap</th><th>Situation d'orphelin</th><th>Déplacé interne (EDI)</th></tr></thead>
          <tbody>
            ${res.eleves_classe.map((e) => `
              <tr data-eleve-id="${e.id}">
                <td><strong>${esc(e.nom)}</strong> ${esc(e.prenom)}<div class="vs-student-matricule">${esc(e.matricule)}</div></td>
                <td>
                  <select class="input besoins-handicap" onchange="saveBesoinsParticuliers(${e.id})">
                    ${res.types_handicap.map((t) => `<option value="${t}" ${e.type_handicap === t ? "selected" : ""}>${esc(t)}</option>`).join("")}
                  </select>
                </td>
                <td>
                  <select class="input besoins-orphelin" onchange="saveBesoinsParticuliers(${e.id})">
                    ${res.types_orphelin.map((t) => `<option value="${t.id}" ${e.situation_orpheline === t.id ? "selected" : ""}>${esc(t.label)}</option>`).join("")}
                  </select>
                </td>
                <td style="text-align:center;">
                  <input type="checkbox" class="besoins-edi" ${e.est_edi ? "checked" : ""} onchange="saveBesoinsParticuliers(${e.id})" />
                </td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      </div>
    `;
    finishVieScolaireRender();
    return;
  }

  const [vpData, elRes] = await Promise.all([
    api(`/api/nebula/vie_scolaire_parents?classe_id=${cid}&trimestre=${trim}`),
    api(`/api/eleves?classe_id=${cid}`),
  ]);
  window._lastVpData = vpData;
  const elevesClasse = elRes.eleves || [];

  if (sub === "billets") {
    const billets = vpData.billets || [];
    const ticketLabels = { BILLET_ENTREE: "Entrée en cours", CONVOCATION_PARENT: "Convocation parent", AUTORISATION_SORTIE: "Autorisation de sortie" };
    inner.innerHTML = `
      <div class="vs-info-panel"><strong>🎫 Billets et convocations au format A5</strong><span>Chaque pièce est numérotée et munie d'un QR code. La planche économique imprime deux billets par feuille A4.</span></div>
      <section class="ticket-form-panel">
        <div class="ticket-form-grid">
          <div class="form-group">
            <label for="bil-classe">Classe</label>
            <select id="bil-classe" class="input" onchange="STATE.selectedClasseId=Number(this.value);renderVieScolaire(document.getElementById('app-view'))">${STATE.classes.map((c) => `<option value="${c.id}" ${c.id === cid ? "selected" : ""}>${esc(c.nom)}</option>`).join("")}</select>
          </div>
          <div class="form-group">
            <label for="bil-eleve">Élève concerné *</label>
            <select id="bil-eleve" class="input">${elevesClasse.map((e) => `<option value="${e.id}">${esc(e.nom)} ${esc(e.prenom)} (${esc(e.matricule)})</option>`).join("")}</select>
          </div>
          <div class="form-group">
            <label for="bil-type">Nature de la pièce *</label>
            <select id="bil-type" class="input">
              <option value="BILLET_ENTREE">Billet d'entrée en salle de cours</option>
              <option value="CONVOCATION_PARENT">Convocation officielle de Parent / Tuteur</option>
              <option value="AUTORISATION_SORTIE">Autorisation exceptionnelle de sortie</option>
            </select>
          </div>
          <div class="form-group">
            <label for="bil-motif">Motif constaté *</label>
            <input type="text" id="bil-motif" class="input" placeholder="Ex: Justification d'absence du 02/12, Retard matinal..." />
          </div>
          <div class="form-group">
            <label for="bil-decision">Décision du Censorat / Date RDV Parent</label>
            <input type="text" id="bil-decision" class="input" value="Autorisé(e) à regagner la salle de cours" />
          </div>
          <div class="ticket-actions">
            <button type="button" class="btn btn-emerald" onclick="submitCreateBilletVieScolaire(${trim})">➕ Émettre &amp; Imprimer</button>
            <button type="button" class="btn btn-outline" onclick="previewPlancheBilletsEcoPrint()">🖨️ Planche Éco (2/A4)</button>
          </div>
        </div>
      </section>

      <div class="ticket-mobile-list">
        ${billets.length ? billets.map((b, idx) => `
          <article class="vs-mobile-card">
            <div class="vs-mobile-card-top"><code>${esc(b.reference_billet)}</code><span class="badge badge-blue">${esc(ticketLabels[b.type_billet] || b.type_billet)}</span></div>
            <div class="vs-mobile-person">${esc(b.nom)} ${esc(b.prenom)}</div>
            <div class="vs-mobile-meta">${esc(b.date_evenement)} · ${esc(b.classe_nom)} · Parent : ${esc(b.parent_nom || "—")}</div>
            <dl class="vs-mobile-details"><div><dt>Motif</dt><dd>${esc(b.motif)}</dd></div><div><dt>Décision</dt><dd>${esc(b.decision_censorat)}</dd></div></dl>
            <button type="button" class="btn btn-primary vs-mobile-main-action" onclick="previewSingleBilletEcoPrint(${idx})">🖨️ Imprimer le billet A5</button>
          </article>
        `).join("") : `<div class="vs-empty-state"><span>🎫</span><strong>Aucun billet pour cette classe</strong><p>Les billets et convocations émis apparaîtront ici.</p></div>`}
      </div>
      <div class="table-wrap tickets-table-wrap">
        <table class="data-table">
          <thead><tr><th>N° Référence</th><th>Type</th><th>Élève</th><th>Motif &amp; Décision</th><th>Émis par</th><th>Action</th></tr></thead>
          <tbody>
            ${billets.length ? billets.map((b, idx) => `
              <tr>
                <td><code>${esc(b.reference_billet)}</code><div style="font-size:11px;opacity:0.7;">${esc(b.date_evenement)}</div></td>
                <td><span class="badge badge-blue">${esc(ticketLabels[b.type_billet] || b.type_billet)}</span></td>
                <td><strong>${esc(b.nom)} ${esc(b.prenom)}</strong><div style="font-size:11px;">${esc(b.classe_nom)} · Parent: ${esc(b.parent_nom || "—")}</div></td>
                <td><strong>${esc(b.motif)}</strong><div style="font-size:11.5px;opacity:0.8;">${esc(b.decision_censorat)}</div></td>
                <td style="font-size:12px;">${esc(b.cree_par)}</td>
                <td><button class="btn btn-sm btn-primary" onclick="previewSingleBilletEcoPrint(${idx})">🖨️ Imprimer A5</button></td>
              </tr>
            `).join("") : `<tr><td colspan="6" style="text-align:center;padding:18px;">Aucun billet ou convocation enregistré pour cette classe.</td></tr>`}
          </tbody>
        </table>
      </div>
    `;
    finishVieScolaireRender();
    return;
  }

  // Onglet 3 : Relevés périodiques demi-page & Diffusion SMS / WhatsApp
  const campType = window._vsCampType || "resultats_trimestre";
  const campList = vpData.campagnes?.[campType] || [];

  inner.innerHTML = `
    <div class="grid-equal parents-tools-grid" style="margin-bottom:16px;">
      <div class="card" style="margin-bottom:0;">
        <div class="card-header">
          <div>
            <div class="card-title">📄 Relevés périodiques demi-page</div>
            <div class="card-subtitle">Deux relevés synthétiques par feuille A4 avec coupon de signature parent</div>
          </div>
        </div>
        <div class="card-body">
          <div class="form-group" style="margin-bottom:12px;">
            <label for="parents-classe">Classe</label>
            <select id="parents-classe" class="input" onchange="STATE.selectedClasseId=Number(this.value);renderVieScolaire(document.getElementById('app-view'))">${STATE.classes.map((c) => `<option value="${c.id}" ${c.id === cid ? "selected" : ""}>${esc(c.nom)}</option>`).join("")}</select>
          </div>
          <button type="button" class="btn btn-primary parents-print-btn" onclick="previewRelevesDemiPagePrint()">🖨️ Générer les relevés (2 élèves par A4)</button>
        </div>
      </div>

      <div class="card" style="margin-bottom:0;">
        <div class="card-header">
          <div>
            <div class="card-title">📲 Export SMS &amp; WhatsApp</div>
            <div class="card-subtitle">Messages personnalisés pour les parents et l'APE-AME, préparés hors-ligne</div>
          </div>
        </div>
        <div class="card-body">
          <div class="form-group" style="margin-bottom:10px;">
            <label for="vs-camp-type">Modèle de campagne</label>
            <select id="vs-camp-type" class="input" onchange="window._vsCampType=this.value;renderVieScolaire(document.getElementById('app-view'))">
              <option value="resultats_trimestre" ${campType === "resultats_trimestre" ? "selected" : ""}>📊 Résultats trimestriels personnalisés (${(vpData.campagnes?.resultats_trimestre || []).length})</option>
              <option value="assiduite_alertes" ${campType === "assiduite_alertes" ? "selected" : ""}>⚠️ Alertes absences / retards (${(vpData.campagnes?.assiduite_alertes || []).length})</option>
              <option value="convocation_ag_ape" ${campType === "convocation_ag_ape" ? "selected" : ""}>🤝 Invitation Rencontre APE / AME (${(vpData.campagnes?.convocation_ag_ape || []).length})</option>
              ${STATE.user?.role === "DIRECTEUR" ? `<option value="relances_scolarite" ${campType === "relances_scolarite" ? "selected" : ""}>💳 Relances courtoises scolarité / APE (${(vpData.campagnes?.relances_scolarite || []).length})</option>` : ""}
            </select>
          </div>
          <div class="parents-export-actions">
            <button type="button" class="btn btn-emerald" onclick="exportSmsCampaignCsv('${campType}')">📥 Exporter le CSV SMS</button>
            <button type="button" class="btn btn-outline" onclick="copySmsCampaignClipboard('${campType}')">📋 Copier les messages</button>
          </div>
        </div>
      </div>
    </div>

    <div class="message-mobile-list">
      ${campList.length ? campList.map((m) => `
        <article class="vs-mobile-card message-card">
          <div class="vs-mobile-card-top"><strong>${esc(m.eleve)}</strong><span class="badge badge-sky">${esc(m.classe_nom)}</span></div>
          <div class="vs-mobile-meta">${esc(m.parent_nom)} · ${esc(m.telephone || "Non renseigné")}</div>
          <p class="vs-message-text">${esc(m.message)}</p>
        </article>
      `).join("") : `<div class="vs-empty-state"><span>📲</span><strong>Aucun destinataire</strong><p>Aucun message ne correspond à ce filtre pour la classe sélectionnée.</p></div>`}
    </div>
    <div class="table-wrap messages-table-wrap">
      <table class="data-table">
        <thead><tr><th>Élève</th><th>Parent / Tuteur</th><th>Téléphone</th><th>Message personnalisé généré</th></tr></thead>
        <tbody>
          ${campList.length ? campList.map((m) => `
            <tr>
              <td><strong>${esc(m.eleve)}</strong><div style="font-size:11px;">${esc(m.classe_nom)}</div></td>
              <td>${esc(m.parent_nom)}</td>
              <td><code>${esc(m.telephone || "Non renseigné")}</code></td>
              <td style="font-size:12px;">${esc(m.message)}</td>
            </tr>
          `).join("") : `<tr><td colspan="4" style="text-align:center;padding:16px;">Aucun destinataire pour ce filtre dans la classe sélectionnée.</td></tr>`}
        </tbody>
      </table>
    </div>
  `;
  finishVieScolaireRender();
};

window.submitCreateBilletVieScolaire = async function submitCreateBilletVieScolaire(trim) {
  const eleve_id = Number(document.getElementById("bil-eleve")?.value || 0);
  const type_billet = document.getElementById("bil-type")?.value || "BILLET_ENTREE";
  const motif = document.getElementById("bil-motif")?.value.trim() || "";
  const decision_censorat = document.getElementById("bil-decision")?.value.trim() || "";
  try {
    const res = await api("/api/nebula/vie_scolaire_parents", {
      method: "POST",
      body: { eleve_id, trimestre: trim, type_billet, motif, decision_censorat },
    });
    showToast(`Pièce ${res.billet.reference_billet} enregistrée !`);
    await renderVieScolaire(document.getElementById("app-view"));
    previewSingleBilletEcoPrint(0);
  } catch (err) {
    showToast(err.message, true);
  }
};

function _renderBilletBoxHtml(b) {
  const qr = renderQrSvg(`${b.reference_billet}|${b.matricule}`, 54);
  const ville = STATE.parametres.ville || "Diabo";
  const titles = {
    BILLET_ENTREE: "BILLET OFFICIEL D'ENTRÉE EN SALLE DE COURS",
    CONVOCATION_PARENT: "CONVOCATION OFFICIELLE DE PARENT / TUTEUR D'ÉLÈVE",
    AUTORISATION_SORTIE: "AUTORISATION EXCEPTIONNELLE DE SORTIE D'ÉLÈVE",
  };
  return `
    <div style="border:1.5px solid #000;padding:12px 14px;margin-bottom:10px;page-break-inside:avoid;">
      ${renderOfficialHeaderHtml({ showTopDate: true, compact: true, customDateLabel: `${esc(ville)}, le ${esc(b.date_evenement)}` })}
      <div style="display:flex;justify-content:space-between;align-items:center;border-top:1px solid #000;border-bottom:1px solid #000;padding:4px 0;margin:6px 0;font-size:12.5px;">
        <strong>${titles[b.type_billet] || esc(b.type_billet)}</strong>
        <span>Réf. : <strong>${esc(b.reference_billet)}</strong></span>
      </div>
      <div style="display:flex;justify-content:space-between;align-items:center;font-size:12px;line-height:1.55;">
        <div>
          <div><strong>Élève :</strong> ${esc(b.nom)} ${esc(b.prenom)} (${esc(b.matricule)}) — <strong>Classe :</strong> ${esc(b.classe_nom)}</div>
          <div><strong>Parent / Tuteur :</strong> ${esc(b.parent_nom || "—")} (${esc(b.parent_telephone || "—")})</div>
          <div><strong>Motif :</strong> ${esc(b.motif)}</div>
          <div><strong>Observation / Décision :</strong> <strong>${esc(b.decision_censorat)}</strong></div>
          <div style="display:flex;gap:40px;margin-top:10px;font-size:11px;">
            <span>Visa Parent / Professeur : _______________</span>
            <span>Le Censeur : _______________</span>
          </div>
        </div>
        <div style="text-align:center;">${qr}</div>
      </div>
    </div>
  `;
}

window.previewSingleBilletEcoPrint = function previewSingleBilletEcoPrint(idx) {
  const b = window._lastVpData?.billets?.[idx];
  if (!b) return;
  document.getElementById("print-modal-title").textContent = `${b.reference_billet} — ${b.nom} ${b.prenom}`;
  document.getElementById("print-modal-body").innerHTML = `<div class="official-sheet">${_renderBilletBoxHtml(b)}</div>`;
  document.getElementById("print-modal").classList.add("open");
};

window.previewPlancheBilletsEcoPrint = function previewPlancheBilletsEcoPrint() {
  const list = window._lastVpData?.billets || [];
  if (!list.length) return showToast("Aucun billet émis à imprimer.", true);
  const pairs = [];
  for (let i = 0; i < list.length; i += 2) pairs.push(list.slice(i, i + 2));
  document.getElementById("print-modal-title").textContent = `Planche Éco-Papier Billets & Convocations (2 par A4)`;
  document.getElementById("print-modal-body").innerHTML = pairs.map((p, i) => `
    <div class="official-sheet" style="${i < pairs.length - 1 ? "page-break-after:always;margin-bottom:16px;" : ""}">
      ${_renderBilletBoxHtml(p[0])}
      ${p[1] ? `<div style="text-align:center;font-size:10px;margin:8px 0;">✂ — — — — — DÉCOUPER ICI — — — — — ✂</div>${_renderBilletBoxHtml(p[1])}` : ""}
    </div>
  `).join("");
  document.getElementById("print-modal").classList.add("open");
};

window.previewRelevesDemiPagePrint = function previewRelevesDemiPagePrint() {
  const list = window._lastVpData?.releves_demi_page || [];
  if (!list.length) return showToast("Aucun élève dans cette classe.", true);
  const trim = window._lastVpData.trimestre;
  const pairs = [];
  for (let i = 0; i < list.length; i += 2) pairs.push(list.slice(i, i + 2));

  const renderHalf = (r) => `
    <div style="border:1.5px solid #000;padding:10px 12px;margin-bottom:8px;page-break-inside:avoid;">
      ${renderOfficialHeaderHtml({ showTopDate: false, compact: true })}
      <div style="display:flex;justify-content:space-between;border-top:1px solid #000;border-bottom:1px solid #000;padding:3px 0;margin:4px 0;font-size:11.5px;font-weight:bold;">
        <span>RELEVÉ PÉRIODIQUE PARENTS — T${trim}</span>
        <span>${esc(r.nom)} ${esc(r.prenom)} (${esc(r.classe_nom)})</span>
        <span>Moy. : ${r.moyenne !== null ? Number(r.moyenne).toFixed(2) + "/20" : "—"} (Rang : ${esc(r.rang_label)})</span>
      </div>
      <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:4px;font-size:10.5px;margin:4px 0;">
        ${r.lignes.map((lg) => `<div style="border:1px solid #cbd5e1;padding:2px 5px;"><strong>${esc(lg.code)}</strong> (c.${lg.coef}) : ${lg.moyenne_matiere !== null ? Number(lg.moyenne_matiere).toFixed(2) : "—"}</div>`).join("")}
      </div>
      <div style="display:flex;justify-content:space-between;font-size:10.8px;margin-top:6px;">
        <span>Conduite : <strong>${esc(r.conduite)}</strong> · Abs. NJ : ${r.anj_h}h · Mention : <strong>${esc(r.mention)}</strong></span>
        <span>Signature Parent : _____________ &nbsp; Le Censeur : _____________</span>
      </div>
    </div>
  `;

  document.getElementById("print-modal-title").textContent = `Relevés Périodiques Demi-Page (2 par feuille A4)`;
  document.getElementById("print-modal-body").innerHTML = pairs.map((p, i) => `
    <div class="official-sheet" style="${i < pairs.length - 1 ? "page-break-after:always;margin-bottom:16px;" : ""}">
      ${renderHalf(p[0])}
      ${p[1] ? `<div style="text-align:center;font-size:10px;margin:6px 0;">✂ — — — — — DÉCOUPER ICI (ÉCO-PAPIER : 2 RELEVÉS PAR A4) — — — — — ✂</div>${renderHalf(p[1])}` : ""}
    </div>
  `).join("");
  document.getElementById("print-modal").classList.add("open");
};

window.exportSmsCampaignCsv = function exportSmsCampaignCsv(campType) {
  const rows = window._lastVpData?.campagnes?.[campType] || [];
  if (!rows.length) return showToast("Aucun message à exporter.", true);
  const csvLines = ["Telephone;Parent;Eleve;Classe;Message"];
  rows.forEach((r) => {
    // v7.7 : neutralise les formules (= + - @) à l'ouverture dans Excel, sauf numéros de téléphone (+226…)
    const safe = (s) => {
      const t = String(s || "");
      if (/^[=+\-@\t\r]/.test(t) && !/^[+\-][\d\s.,]+$/.test(t)) return "'" + t;
      return t;
    };
    const clean = (s) => `"${safe(s).replace(/"/g, '""')}"`;
    csvLines.push([clean(r.telephone), clean(r.parent_nom), clean(r.eleve), clean(r.classe_nom), clean(r.message)].join(";"));
  });
  const blob = new Blob(["\uFEFF" + csvLines.join("\r\n")], { type: "text/csv;charset=utf-8;" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = `Campagne_SMS_${campType}_CEG_Diabo.csv`;
  a.click();
  showToast(`Fichier CSV (${rows.length} messages) téléchargé !`);
};

window.copySmsCampaignClipboard = async function copySmsCampaignClipboard(campType) {
  const rows = window._lastVpData?.campagnes?.[campType] || [];
  if (!rows.length) return showToast("Aucun message à copier.", true);
  const txt = rows.map((r) => `${r.telephone || "SANS_NUM"} — ${r.message}`).join("\n");
  try {
    await navigator.clipboard.writeText(txt);
    showToast(`${rows.length} message(s) copiés dans le presse-papiers !`);
  } catch (_) {
    showToast("Utilisez le bouton Exporter CSV sur ce navigateur.", true);
  }
};

window.exportIntendanceRelancesSmsCsv = async function exportIntendanceRelancesSmsCsv() {
  const res = await api(`/api/nebula/vie_scolaire_parents?classe_id=0&trimestre=${getActiveTrimestre()}`);
  window._lastVpData = res;
  exportSmsCampaignCsv("relances_scolarite");
};

// --------------------------------------------------------------------------
// VOLET 5 — SANCTIONS & RETRAITS, ALERTES ABANDON, BESOINS PARTICULIERS
// --------------------------------------------------------------------------
window.submitSanctionDisciplinaire = async function submitSanctionDisciplinaire(trim) {
  const eleve_id = Number(document.getElementById("sanc-eleve")?.value || 0);
  const type_sanction = document.getElementById("sanc-type")?.value || "";
  const date_sanction = document.getElementById("sanc-date")?.value || "";
  const motif = document.getElementById("sanc-motif")?.value.trim() || "";
  if (!motif) return showToast("Le motif est obligatoire.", true);
  try {
    await api("/api/vie_scolaire/sanctions", {
      method: "POST",
      body: { eleve_id, trimestre: trim, type_sanction, date_sanction, motif },
    });
    showToast("Sanction enregistrée et retrait appliqué au bulletin.");
    await renderVieScolaire(document.getElementById("app-view"));
  } catch (err) {
    showToast(err.message, true);
  }
};

window.annulerSanctionDisciplinaire = async function annulerSanctionDisciplinaire(id, trim) {
  if (!confirm("Annuler cette sanction ? Le retrait sur la note pondérée sera supprimé.")) return;
  try {
    await api("/api/vie_scolaire/sanctions/annuler", { method: "POST", body: { id } });
    showToast("Sanction annulée.");
    await renderVieScolaire(document.getElementById("app-view"));
  } catch (err) {
    showToast(err.message, true);
  }
};

window.signalerEleveAbandon = async function signalerEleveAbandon(eleve_id) {
  const motif = prompt("Motif du signalement (ex: justification reçue, visite à domicile, contact famille) :", "");
  if (motif === null) return;
  try {
    await api("/api/vie_scolaire/signaler", { method: "POST", body: { eleve_id, motif } });
    showToast("Signalement enregistré.");
    await renderVieScolaire(document.getElementById("app-view"));
  } catch (err) {
    showToast(err.message, true);
  }
};

window.confirmerEleveAbandon = async function confirmerEleveAbandon(eleve_id) {
  if (!confirm("Confirmer le statut Abandon pour cet élève ? Cette décision est définitive et doit être motivée.")) return;
  const motif = prompt("Motif de la confirmation d'Abandon :", "Abandon confirmé — 30 jours consécutifs sans signalement") || "";
  try {
    await api("/api/vie_scolaire/confirmer_abandon", { method: "POST", body: { eleve_id, motif } });
    showToast("Statut Abandon confirmé.");
    await renderVieScolaire(document.getElementById("app-view"));
  } catch (err) {
    showToast(err.message, true);
  }
};

window.saveBesoinsParticuliers = async function saveBesoinsParticuliers(eleve_id) {
  const row = document.querySelector(`tr[data-eleve-id="${eleve_id}"]`);
  if (!row) return;
  const type_handicap = row.querySelector(".besoins-handicap")?.value || "Aucun";
  const situation_orpheline = row.querySelector(".besoins-orphelin")?.value || "Aucun";
  const est_edi = row.querySelector(".besoins-edi")?.checked || false;
  try {
    await api("/api/vie_scolaire/besoins_particuliers", {
      method: "POST",
      body: { eleve_id, type_handicap, situation_orpheline, est_edi },
    });
    showToast("Fiche élève mise à jour.");
  } catch (err) {
    showToast(err.message, true);
  }
};
