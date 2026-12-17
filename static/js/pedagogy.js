// ==========================================================================
// BIOLAB NEBULA 7.0 — SECTION 5.3 : ASSISTANT DE CONTRÔLE PÉDAGOGIQUE
// Fidèle à la maquette Page 14 : l'assistant signale les anomalies sans
// jamais modifier les notes d'autorité.
// ==========================================================================

async function renderPedagogicalControlTab(container, classeId, trimestre) {
  container.innerHTML = `<div style="padding:18px;color:#9FB2D4;">Analyse pédagogique en cours…</div>`;
  const rep = await api(`/api/nebula/controle_pedagogique?classe_id=${classeId}&trimestre=${trimestre}`);
  const cl = rep.classe;
  const isReady = rep.statut_global === "Prêt pour conseil";

  const classPills = (STATE.classes || []).map((c) => `
    <button type="button" class="class-pill ${c.id === cl.id ? "active" : ""}" onclick="STATE.selectedClasseId=${c.id};renderNotes(document.getElementById('app-view'))">
      ${esc(c.nom)}
    </button>
  `).join("");

  container.innerHTML = `
    <div class="class-pills-bar">${classPills}</div>

    <!-- Carte signature NEBULA 7.0 fidèle à la maquette Page 14 -->
    <div style="background:#080F20;border:1.5px solid rgba(34,211,238,0.32);border-radius:16px;padding:20px 22px;margin-bottom:18px;box-shadow:0 16px 38px rgba(0,0,0,0.48);">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:8px;">
        <div>
          <div style="font-size:17px;font-weight:900;color:#EAF2FF;">Contrôle pédagogique – Classe de ${esc(cl.nom)} (${trimestre === 1 ? "1er" : trimestre + "e"} Trimestre)</div>
          <div style="font-size:12.5px;color:#9FB2D4;margin-top:2px;">État des saisies sur ${rep.nb_eleves} élève(s) × ${rep.nb_matieres} matière(s)</div>
        </div>
        <span class="badge ${isReady ? "badge-green" : "badge-amber"}" style="font-size:12px;padding:5px 12px;">
          ${isReady ? "✅ Prêt pour le conseil" : "⚠️ À vérifier"}
        </span>
      </div>

      <!-- Barre de progression bicolore Émeraude / Sombre -->
      <div style="width:100%;height:11px;background:rgba(148,163,184,0.16);border-radius:99px;overflow:hidden;margin:14px 0 12px;">
        <div style="width:${rep.pct_complet}%;height:100%;background:linear-gradient(90deg,#10B981,#22D3EE);border-radius:99px;transition:width 500ms ease;"></div>
      </div>

      <div style="display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-bottom:16px;">
        <div>
          <div style="font-size:24px;font-weight:900;color:#10B981;">${rep.pct_complet} %</div>
          <div style="font-size:12px;color:#9FB2D4;">Saisie complète (${rep.matieres_completes}/${rep.nb_matieres} matières complètes)</div>
        </div>
        <div>
          <div style="font-size:24px;font-weight:900;color:#F59E0B;">${rep.pct_a_completer} %</div>
          <div style="font-size:12px;color:#9FB2D4;">À compléter avant clôture</div>
        </div>
      </div>

      <div style="border-top:1px solid rgba(148,163,184,0.16);padding-top:12px;font-size:12.5px;color:#9FB2D4;">
        🛡️ <strong style="color:#EAF2FF;">Règle d'intégrité BIOLAB NEBULA :</strong> L'assistant ne modifie jamais les notes de lui-même. Il signale les anomalies ci-dessous et laisse la décision au Directeur ou au Censeur.
      </div>
    </div>

    <div class="grid-equal control-grid">
      <!-- 1. Notes manquantes par matière -->
      <div class="card">
        <div class="card-header">
          <div>
            <div class="card-title">1. Notes manquantes (${rep.notes_manquantes.length} matière(s))</div>
            <div class="card-subtitle">Cliquez sur une matière pour ouvrir directement sa grille de saisie</div>
          </div>
        </div>
        <div class="card-body">
          ${rep.notes_manquantes.length ? `
            <div class="table-wrap">
              <table class="data-table">
                <thead>
                  <tr><th>Matière</th><th>Professeur</th><th>Avancement</th><th>Action</th></tr>
                </thead>
                <tbody>
                  ${rep.notes_manquantes.map((m) => `
                    <tr>
                      <td><strong>${esc(m.matiere_nom)}</strong><div style="font-size:11px;opacity:0.75;">Manque : ${esc(m.exemples_eleves.join(", "))}${m.manquants > m.exemples_eleves.length ? "…" : ""}</div></td>
                      <td>${esc(m.enseignant_nom)}</td>
                      <td><span class="badge badge-amber">${m.saisis}/${m.attendus}</span></td>
                      <td><button class="btn btn-sm btn-primary" onclick="STATE.selectedMatiereId=${m.matiere_id};STATE.notesSubtab='saisie';renderNotes(document.getElementById('app-view'))">📝 Saisir</button></td>
                    </tr>
                  `).join("")}
                </tbody>
              </table>
            </div>
          ` : `<div class="rule-banner" style="margin:0;border-left-color:#10B981;">✅ Toutes les matières de ${esc(cl.nom)} disposent de leurs notes pour ce trimestre.</div>`}
        </div>
      </div>

      <!-- 2. Contrôles complémentaires : Coefficients, Clôture, Élèves sans moyenne, Écarts -->
      <div class="card">
        <div class="card-header">
          <div>
            <div class="card-title">2. Contrôles de cohérence &amp; Clôture</div>
            <div class="card-subtitle">Coefficients, calculabilité des moyennes et écarts atypiques</div>
          </div>
        </div>
        <div class="card-body" style="display:flex;flex-direction:column;gap:12px;font-size:13px;">
          <div style="padding:10px 12px;border-radius:10px;background:rgba(8,15,32,0.55);border:1px solid rgba(148,163,184,0.18);">
            <strong>• Coefficients &amp; Affectations :</strong>
            ${rep.coefficients_anomalies.length
              ? `<ul style="margin:6px 0 0 18px;color:#FCD34D;">${rep.coefficients_anomalies.map((a) => `<li>${esc(a)}</li>`).join("")}</ul>`
              : `<span style="color:#6EE7B7;"> Aucun problème détecté (${rep.nb_matieres} matières configurées).</span>`}
          </div>

          <div style="padding:10px 12px;border-radius:10px;background:rgba(8,15,32,0.55);border:1px solid rgba(148,163,184,0.18);">
            <strong>• Statut de clôture du trimestre :</strong>
            ${rep.trimestre_cloture
              ? `<span class="badge badge-green" style="margin-left:6px;">Trimestre verrouillé</span>`
              : `<span class="badge badge-amber" style="margin-left:6px;">Non clôturé (${rep.matieres_non_cloturees} matières ouvertes)</span>`}
          </div>

          <div style="padding:10px 12px;border-radius:10px;background:rgba(8,15,32,0.55);border:1px solid rgba(148,163,184,0.18);">
            <strong>• Élèves sans moyenne calculable (${rep.eleves_sans_moyenne.length}) :</strong>
            ${rep.eleves_sans_moyenne.length
              ? `<div style="margin-top:5px;color:#FCA5A5;font-size:12px;">${rep.eleves_sans_moyenne.map((s) => esc(s)).join(" · ")}</div>`
              : `<span style="color:#6EE7B7;"> Tous les élèves inscrits ont une moyenne calculable.</span>`}
          </div>

          <div style="padding:10px 12px;border-radius:10px;background:rgba(8,15,32,0.55);border:1px solid rgba(148,163,184,0.18);">
            <strong>• Écarts importants Devoir / Composition (relecture conseillée) :</strong>
            ${rep.ecarts_atypiques.length
              ? `<ul style="margin:6px 0 0 18px;color:#93C5FD;font-size:12px;">${rep.ecarts_atypiques.map((e) => `<li><strong>${esc(e.eleve)}</strong> (${esc(e.matiere)}) : ${esc(e.detail)}</li>`).join("")}</ul>`
              : `<span style="color:#9FB2D4;"> Aucun écart atypique signalé (&ge; 8,5 pts).</span>`}
          </div>
        </div>
      </div>
    </div>
  `;
}

// ==========================================================================
// ESPACE 03 · PÉDAGOGIE (PDF p. 8) : STATISTIQUES PAR MATIÈRE ET PAR CLASSE
// ==========================================================================
async function renderStatistiquesPedagogiquesTab(container, classeId, trimestre, isProfMode = false) {
  container.innerHTML = `<div style="padding:18px;color:#9FB2D4;">Calcul des statistiques pédagogiques…</div>`;
  const data = await api(`/api/nebula/statistiques_pedagogiques?classe_id=${classeId}&trimestre=${trimestre}`);
  window._lastStatsPedago = data;
  const cl = data.classe || {};
  const syn = data.synthese_classe;
  const rows = data.statistiques_matieres || [];

  const pillsHtml = !isProfMode
    ? `<div class="class-pills-bar">${(STATE.classes || []).map((c) => `
        <button type="button" class="class-pill ${c.id === Number(classeId) ? "active" : ""}" onclick="STATE.selectedClasseId=${c.id};renderNotes(document.getElementById('app-view'))">
          ${esc(c.nom)}
        </button>
      `).join("")}</div>`
    : "";

  container.innerHTML = `
    ${pillsHtml}

    <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:14px;">
      <div>
        <div style="font-size:16px;font-weight:900;color:#EAF2FF;">📊 Statistiques par Matière &amp; par Classe — ${esc(cl.nom || "")} (Trimestre ${trimestre})</div>
        <div style="font-size:12px;color:#9FB2D4;">Taux de réussite (&ge; 10/20) ventilé Filles / Garçons / Total pour le Conseil de classe</div>
      </div>
      <button class="btn btn-emerald btn-sm" onclick="previewStatistiquesPedagoPrint()">🖨️ Imprimer le Bilan Statistique (A4)</button>
    </div>

    ${syn ? `
      <div class="kpi-grid" style="margin-bottom:16px;">
        <div class="kpi-card">
          <div><div class="kpi-label">Moyenne Générale de Classe</div><div class="kpi-value">${syn.moyenne_generale_classe !== null ? syn.moyenne_generale_classe.toFixed(2) + " / 20" : "—"}</div></div>
        </div>
        <div class="kpi-card">
          <div><div class="kpi-label">Taux de Réussite Global (&ge; 10)</div><div class="kpi-value" style="color:#10B981;">${syn.taux_reussite_global} % (${syn.admis_total}/${syn.effectif_classe})</div></div>
        </div>
        <div class="kpi-card">
          <div><div class="kpi-label">Réussite Filles / Garçons</div><div class="kpi-value" style="font-size:17px;">F : ${syn.taux_reussite_filles} % · G : ${syn.taux_reussite_garcons} %</div></div>
        </div>
        <div class="kpi-card">
          <div><div class="kpi-label">Extrêmes de la Classe</div><div class="kpi-value" style="font-size:17px;">Max ${syn.plus_forte_moyenne ?? "—"} · Min ${syn.plus_faible_moyenne ?? "—"}</div></div>
        </div>
      </div>
    ` : ""}

    <div class="table-wrap">
      <table class="data-table">
        <thead>
          <tr>
            <th>Matière (Coef.)</th>
            <th>Enseignant</th>
            <th>Évalués</th>
            <th>Moyenne /20</th>
            <th>Min — Max</th>
            <th>Filles &ge; 10</th>
            <th>Garçons &ge; 10</th>
            <th>Taux Global &ge; 10/20</th>
          </tr>
        </thead>
        <tbody>
          ${rows.map((r) => `
            <tr>
              <td><strong>${esc(r.matiere_nom)}</strong> <span class="badge badge-slate">Coef. ${r.coefficient}</span></td>
              <td>${esc(r.enseignant_nom)}</td>
              <td>${r.evalues_total} (${r.evalues_filles}F / ${r.evalues_garcons}G)</td>
              <td><strong>${r.moyenne_matiere !== null ? r.moyenne_matiere.toFixed(2) : "—"}</strong></td>
              <td style="font-size:12px;">${r.note_min !== null ? `${r.note_min.toFixed(2)} — ${r.note_max.toFixed(2)}` : "—"}</td>
              <td>${r.nb_moyenne_filles}/${r.evalues_filles} (${r.taux_reussite_filles}%)</td>
              <td>${r.nb_moyenne_garcons}/${r.evalues_garcons} (${r.taux_reussite_garcons}%)</td>
              <td style="min-width:155px;">
                <div style="display:flex;align-items:center;gap:8px;">
                  <div style="flex:1;height:8px;background:rgba(148,163,184,0.2);border-radius:99px;overflow:hidden;">
                    <div style="width:${r.taux_reussite_total}%;height:100%;background:${r.taux_reussite_total >= 50 ? '#10B981' : '#F59E0B'};"></div>
                  </div>
                  <strong style="font-size:12px;">${r.taux_reussite_total}%</strong>
                </div>
              </td>
            </tr>
          `).join("")}
        </tbody>
      </table>
    </div>
  `;
}

function previewStatistiquesPedagoPrint() {
  const data = window._lastStatsPedago;
  if (!data) return;
  const cl = data.classe || {};
  const syn = data.synthese_classe;
  const rows = data.statistiques_matieres || [];
  const ville = STATE.parametres.ville || "Diabo";

  document.getElementById("print-modal-title").textContent = `Statistiques Pédagogiques — ${cl.nom} (Trimestre ${data.trimestre})`;
  document.getElementById("print-modal-body").innerHTML = `
    <div class="official-sheet" style="padding:26px;">
      ${renderOfficialHeaderHtml({ showTopDate: false })}
      <div class="official-doc-title" style="margin:18px 0;">
        <h2>ÉTAT STATISTIQUE DES RÉSULTATS PAR MATIÈRE — ${esc(cl.nom || "")} (${data.trimestre === 1 ? "1er" : data.trimestre + "e"} TRIMESTRE)</h2>
      </div>
      ${syn ? `
        <p style="font-size:13px;margin-bottom:12px;">
          Effectif classé : <strong>${syn.effectif_classe}/${syn.effectif_inscrit}</strong> ·
          Moyenne générale de la classe : <strong>${syn.moyenne_generale_classe ?? "—"} / 20</strong> ·
          Taux de réussite global (&ge; 10/20) : <strong>${syn.taux_reussite_global} %</strong> (Filles : ${syn.taux_reussite_filles} % · Garçons : ${syn.taux_reussite_garcons} %).
        </p>
      ` : ""}
      <table class="official-table">
        <thead>
          <tr>
            <th style="text-align:left;">Matière</th>
            <th>Coef.</th>
            <th style="text-align:left;">Enseignant</th>
            <th>Évalués</th>
            <th>Moy. /20</th>
            <th>Min / Max</th>
            <th>Filles &ge;10</th>
            <th>Garçons &ge;10</th>
            <th>Total &ge;10 (%)</th>
          </tr>
        </thead>
        <tbody>
          ${rows.map((r) => `
            <tr>
              <td style="text-align:left;"><strong>${esc(r.matiere_nom)}</strong></td>
              <td>${r.coefficient}</td>
              <td style="text-align:left;">${esc(r.enseignant_nom)}</td>
              <td>${r.evalues_total}</td>
              <td><strong>${r.moyenne_matiere !== null ? r.moyenne_matiere.toFixed(2) : "—"}</strong></td>
              <td>${r.note_min !== null ? `${r.note_min.toFixed(2)} / ${r.note_max.toFixed(2)}` : "—"}</td>
              <td>${r.nb_moyenne_filles}/${r.evalues_filles} (${r.taux_reussite_filles}%)</td>
              <td>${r.nb_moyenne_garcons}/${r.evalues_garcons} (${r.taux_reussite_garcons}%)</td>
              <td><strong>${r.nb_moyenne_total}/${r.evalues_total} (${r.taux_reussite_total}%)</strong></td>
            </tr>
          `).join("")}
        </tbody>
      </table>
      <div style="margin-top:28px;text-align:right;font-size:13px;">
        <div>Fait à ${esc(ville)}, le ${dateFr()}</div>
        <div style="margin-top:6px;font-weight:bold;">Le Censeur / ${esc(STATE.parametres.chef_etablissement_titre || "Le Directeur")}</div>
      </div>
    </div>
  `;
  document.getElementById("print-modal").classList.add("open");
}

// ==========================================================================
// VOLET 4B · CONSEIL DE CLASSE, TABLEAU D'HONNEUR & PALMARÈS ANNUEL (A4)
// ==========================================================================
async function renderConseilEtPalmaresTab(container, classeId, trimestre) {
  container.innerHTML = `<div style="padding:18px;color:#9FB2D4;">Préparation du dossier de Conseil de classe &amp; Palmarès…</div>`;
  const data = await api(`/api/nebula/conseil_palmares?classe_id=${classeId}&trimestre=${trimestre}`);
  window._lastConseilPalmares = data;
  const cl = data.classe || {};
  const b = data.bilan || {};
  const rows = data.eleves || [];
  const laureats = data.laureats_honneur || [];

  const pillsHtml = `<div class="class-pills-bar">${(STATE.classes || []).map((c) => `
    <button type="button" class="class-pill ${c.id === Number(classeId) ? "active" : ""}" onclick="STATE.selectedClasseId=${c.id};renderNotes(document.getElementById('app-view'))">
      ${esc(c.nom)}
    </button>
  `).join("")}</div>`;

  container.innerHTML = `
    ${pillsHtml}

    <div style="background:#080F20;border:1.5px solid rgba(34,211,238,0.32);border-radius:16px;padding:18px 20px;margin-bottom:16px;">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px;">
        <div>
          <div style="font-size:16.5px;font-weight:900;color:#EAF2FF;">🏅 Dossier du Conseil de Classe, Tableau d'Honneur &amp; Palmarès — ${esc(cl.nom || "")}</div>
          <div style="font-size:12.5px;color:#9FB2D4;margin-top:3px;">
            Professeur Principal : <strong>${esc(cl.prof_principal_nom || "—")}</strong> ·
            Moyenne de classe (T${trimestre}) : <strong style="color:#22D3EE;">${b.moyenne_generale_classe !== null ? b.moyenne_generale_classe.toFixed(2) + " / 20" : "—"}</strong> ·
            Lauréats Tableau d'Honneur (&ge; 12/20) : <strong style="color:#10B981;">${laureats.length} élève(s)</strong>
          </div>
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;">
          <button class="btn btn-primary btn-sm" onclick="previewPvConseilClassePrint()">🖨️ PV Conseil de Classe (A4)</button>
          <button class="btn btn-emerald btn-sm" onclick="previewTableauHonneurPrint()">🏅 Attestations Tableau d'Honneur (${laureats.length})</button>
          <button class="btn btn-outline btn-sm" onclick="previewPalmaresAnnuelPrint()">🎓 Récapitulatif Annuel T1-T2-T3 (A4)</button>
        </div>
      </div>
    </div>

    <div class="table-wrap">
      <table class="data-table">
        <thead>
          <tr>
            <th>Rang T${trimestre}</th>
            <th>Matricule</th>
            <th>Nom &amp; Prénom(s)</th>
            <th>Date naiss. / Sexe</th>
            <th>Moy. T1</th>
            <th>Moy. T2</th>
            <th>Moy. T3</th>
            <th>Moy. Annuelle</th>
            <th>Mention T${trimestre}</th>
            <th>Décision Annuelle</th>
          </tr>
        </thead>
        <tbody>
          ${rows.map((r) => `
            <tr>
              <td><strong>${esc(r.rang_trim)}</strong></td>
              <td><code>${esc(r.matricule)}</code></td>
              <td><strong>${esc(r.nom)}</strong> ${esc(r.prenom)}</td>
              <td>${esc(fmtDateNaissance(r.date_naissance))} · ${esc(r.sexe)}</td>
              <td>${r.moy_t1 !== null && r.moy_t1 !== undefined ? Number(r.moy_t1).toFixed(2) : "—"}</td>
              <td>${r.moy_t2 !== null && r.moy_t2 !== undefined ? Number(r.moy_t2).toFixed(2) : "—"}</td>
              <td>${r.moy_t3 !== null && r.moy_t3 !== undefined ? Number(r.moy_t3).toFixed(2) : "—"}</td>
              <td><strong>${r.moyenne_annuelle !== null && r.moyenne_annuelle !== undefined ? Number(r.moyenne_annuelle).toFixed(2) : "—"}</strong></td>
              <td><span class="badge ${r.moyenne_trim >= 12 ? 'badge-green' : r.moyenne_trim >= 10 ? 'badge-blue' : 'badge-amber'}">${esc(r.mention)}</span></td>
              <td style="font-size:12px;"><strong>${esc(r.decision_annuelle)}</strong></td>
            </tr>
          `).join("")}
        </tbody>
      </table>
    </div>
  `;
}

function previewPvConseilClassePrint() {
  const d = window._lastConseilPalmares;
  if (!d) return;
  const cl = d.classe || {};
  const b = d.bilan || {};
  const ville = STATE.parametres.ville || "Diabo";

  document.getElementById("print-modal-title").textContent = `Procès-Verbal du Conseil de Classe — ${cl.nom} (Trimestre ${d.trimestre})`;
  document.getElementById("print-modal-body").innerHTML = `
    <div class="official-sheet" style="padding:24px;">
      ${renderOfficialHeaderHtml({ showTopDate: false })}
      <div class="official-doc-title" style="margin:16px 0;">
        <h2>PROCÈS-VERBAL DE DÉLIBÉRATION DU CONSEIL DE CLASSE</h2>
        <div style="font-size:12px;margin-top:3px;">Classe : <strong>${esc(cl.nom)}</strong> · ${d.trimestre === 1 ? "1er" : d.trimestre + "e"} Trimestre · Année scolaire <strong>${esc(d.annee_scolaire)}</strong> · PP : <strong>${esc(cl.prof_principal_nom)}</strong></div>
      </div>

      <p style="font-size:12.5px;margin-bottom:12px;">
        Effectif inscrit : <strong>${b.effectif_inscrit}</strong> (${b.nb_filles} F / ${b.nb_garcons} G) · Classés : <strong>${b.effectif_classe}</strong> ·
        Moyenne générale : <strong>${b.moyenne_generale_classe ?? "—"} / 20</strong> (Max : ${b.moyenne_max ?? "—"} · Min : ${b.moyenne_min ?? "—"}) ·
        Admis (&ge;10/20) : <strong>${b.nb_admis_trim} (${b.taux_reussite_global}%)</strong> · Tableau d'Honneur : <strong>${b.nb_laureats_honneur}</strong>.
      </p>

      <table class="official-table">
        <thead>
          <tr><th>Rang</th><th>Matricule</th><th style="text-align:left;">Nom et Prénom(s)</th><th>Date de naissance</th><th>Sexe</th><th>Moy. /20</th><th>Conduite</th><th>Mention / Observation</th></tr>
        </thead>
        <tbody>
          ${(d.eleves || []).map((e) => `
            <tr>
              <td><strong>${esc(e.rang_trim)}</strong></td>
              <td>${esc(e.matricule)}</td>
              <td style="text-align:left;"><strong>${esc(e.nom)}</strong> ${esc(e.prenom)}</td>
              <td>${esc(fmtDateNaissance(e.date_naissance))}</td>
              <td>${esc(e.sexe)}</td>
              <td><strong>${e.moyenne_trim !== null ? Number(e.moyenne_trim).toFixed(2) : "—"}</strong></td>
              <td>${esc(e.conduite)}</td>
              <td>${esc(e.mention)}</td>
            </tr>
          `).join("")}
        </tbody>
      </table>

      <div style="display:flex;justify-content:space-between;margin-top:34px;font-size:12.5px;">
        <div style="text-align:center;width:30%;"><strong>Le Professeur Principal</strong><div style="margin-top:46px;">${esc(cl.prof_principal_nom)}</div></div>
        <div style="text-align:center;width:30%;"><strong>Le Censeur</strong><div style="margin-top:46px;">Signature</div></div>
        <div style="text-align:center;width:34%;"><div>Fait à ${esc(ville)}, le ${dateFr()}</div><strong>${esc(STATE.parametres.chef_etablissement_titre || "Le Directeur")}</strong><div style="margin-top:38px;font-weight:bold;">${esc(STATE.parametres.chef_etablissement_nom || "")}</div></div>
      </div>
    </div>
  `;
  document.getElementById("print-modal").classList.add("open");
}

function previewTableauHonneurPrint() {
  const d = window._lastConseilPalmares;
  if (!d) return;
  const laureats = d.laureats_honneur || [];
  if (!laureats.length) {
    return showToast("Aucun élève n'atteint 12,00/20 sur ce trimestre dans cette classe.", true);
  }
  const cl = d.classe || {};
  const ville = STATE.parametres.ville || "Diabo";

  document.getElementById("print-modal-title").textContent = `Attestations de Tableau d'Honneur — ${cl.nom} (${laureats.length} lauréat(s))`;
  document.getElementById("print-modal-body").innerHTML = laureats.map((l) => `
    <div class="official-sheet" style="padding:28px;border:4px double #1b365d;margin-bottom:18px;page-break-after:always;">
      ${renderOfficialHeaderHtml({ showTopDate: false })}
      <div style="text-align:center;margin:22px 0;">
        <div style="font-size:12px;letter-spacing:2px;font-weight:bold;color:#1d4ed8;">DISTINCTION D'EXCELLENCE SCOLAIRE · ANNÉE ${esc(d.annee_scolaire)}</div>
        <h2 style="font-size:22px;margin:8px 0;color:#1b365d;text-transform:uppercase;">${esc(l.distinction)}</h2>
        <div style="font-size:13px;">${d.trimestre === 1 ? "1er" : d.trimestre + "e"} Trimestre</div>
      </div>
      <p style="font-size:14.5px;line-height:1.95;text-align:justify;margin:20px 0;">
        Le Conseil de classe du <strong>${esc(STATE.parametres.nom_etablissement || "COLLÈGE D'ENSEIGNEMENT GÉNÉRAL DE DIABO")}</strong>
        décerne la présente attestation à l'élève <strong>${esc(l.nom)} ${esc(l.prenom)}</strong>
        (Matricule <strong>${esc(l.matricule)}</strong>, né(e) le <strong>${esc(fmtDateNaissance(l.date_naissance))}</strong>),
        inscrit(e) en classe de <strong>${esc(cl.nom)}</strong>, pour son travail soutenu et sa conduite exemplaire
        ayant abouti à la moyenne trimestrielle de <strong>${Number(l.moyenne_trim).toFixed(2)} / 20</strong>
        (Rang : <strong>${esc(l.rang_trim)}</strong> · Conduite : <strong>${esc(l.conduite)}</strong>).
      </p>
      <div style="display:flex;justify-content:space-between;align-items:flex-end;margin-top:34px;">
        <div>${renderQrSvg(`TH-${l.matricule}-T${d.trimestre}-${d.annee_scolaire}`, 68)}</div>
        <div style="text-align:center;font-size:13px;">
          <div>Fait à ${esc(ville)}, le ${dateFr()}</div>
          <strong style="display:block;margin-top:6px;">${esc(STATE.parametres.chef_etablissement_titre || "Le Directeur")}</strong>
          <div style="margin-top:46px;font-weight:bold;">${esc(STATE.parametres.chef_etablissement_nom || "")}</div>
        </div>
      </div>
    </div>
  `).join("");
  document.getElementById("print-modal").classList.add("open");
}

function previewPalmaresAnnuelPrint() {
  const d = window._lastConseilPalmares;
  if (!d) return;
  const cl = d.classe || {};
  const ville = STATE.parametres.ville || "Diabo";

  document.getElementById("print-modal-title").textContent = `Tableau Récapitulatif Annuel — ${cl.nom} (${d.annee_scolaire})`;
  document.getElementById("print-modal-body").innerHTML = `
    <div class="official-sheet" style="padding:24px;">
      ${renderOfficialHeaderHtml({ showTopDate: false })}
      <div class="official-doc-title" style="margin:16px 0;">
        <h2>TABLEAU RÉCAPITULATIF ANNUEL DES RÉSULTATS &amp; DÉCISIONS DE PASSAGE</h2>
        <div style="font-size:12px;margin-top:3px;">Classe : <strong>${esc(cl.nom)}</strong> · Année scolaire <strong>${esc(d.annee_scolaire)}</strong></div>
      </div>

      <table class="official-table">
        <thead>
          <tr>
            <th>Matricule</th>
            <th style="text-align:left;">Nom et Prénom(s)</th>
            <th>Date de naissance</th>
            <th>Sexe</th>
            <th>Moy. T1</th>
            <th>Moy. T2</th>
            <th>Moy. T3</th>
            <th>Moy. Annuelle</th>
            <th>Rang Annuel</th>
            <th>Décision du Conseil</th>
          </tr>
        </thead>
        <tbody>
          ${(d.eleves || []).map((e) => `
            <tr>
              <td>${esc(e.matricule)}</td>
              <td style="text-align:left;"><strong>${esc(e.nom)}</strong> ${esc(e.prenom)}</td>
              <td>${esc(fmtDateNaissance(e.date_naissance))}</td>
              <td>${esc(e.sexe)}</td>
              <td>${e.moy_t1 !== null && e.moy_t1 !== undefined ? Number(e.moy_t1).toFixed(2) : "—"}</td>
              <td>${e.moy_t2 !== null && e.moy_t2 !== undefined ? Number(e.moy_t2).toFixed(2) : "—"}</td>
              <td>${e.moy_t3 !== null && e.moy_t3 !== undefined ? Number(e.moy_t3).toFixed(2) : "—"}</td>
              <td><strong>${e.moyenne_annuelle !== null && e.moyenne_annuelle !== undefined ? Number(e.moyenne_annuelle).toFixed(2) : "—"}</strong></td>
              <td><strong>${esc(e.rang_annuel)}</strong></td>
              <td><strong>${esc(e.decision_annuelle)}</strong></td>
            </tr>
          `).join("")}
        </tbody>
      </table>

      <div style="margin-top:32px;text-align:right;font-size:13px;">
        <div>Fait à ${esc(ville)}, le ${dateFr()}</div>
        <div style="margin-top:6px;font-weight:bold;">${esc(STATE.parametres.chef_etablissement_titre || "Le Directeur")}</div>
        <div style="margin-top:44px;font-weight:bold;">${esc(STATE.parametres.chef_etablissement_nom || "")}</div>
      </div>
    </div>
  `;
  document.getElementById("print-modal").classList.add("open");
}
