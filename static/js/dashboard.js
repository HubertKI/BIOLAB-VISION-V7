// ==========================================================================
// BIOLAB NEBULA 7.0 — ÉTAPE 4 : TABLEAU DE BORD PERSONNALISÉ PAR PROFIL
// Indicateurs dynamiques, jauges radiales SVG, courbes lumineuses & raccourcis
// ==========================================================================

function renderNebulaRadialGauge(pct, colorHex, label, sublabel) {
  const p = Math.max(0, Math.min(100, Number(pct || 0)));
  const r = 38;
  const c = 2 * Math.PI * r;
  const offset = c * (1 - p / 100);
  return `
    <div style="display:flex;align-items:center;gap:14px;padding:12px 14px;background:rgba(8,15,32,0.58);border:1px solid rgba(34,211,238,0.18);border-radius:14px;">
      <svg width="92" height="92" viewBox="0 0 92 92">
        <circle class="nebula-gauge-track" cx="46" cy="46" r="${r}" stroke-width="8"></circle>
        <circle class="nebula-gauge-ring nebula-gauge-bar" cx="46" cy="46" r="${r}" stroke="${colorHex}" stroke-width="8" stroke-dasharray="${c.toFixed(1)}" stroke-dashoffset="${offset.toFixed(1)}"></circle>
        <text x="46" y="51" text-anchor="middle" fill="#EAF2FF" font-size="16" font-weight="900">${p.toFixed(0)}%</text>
      </svg>
      <div>
        <div style="font-size:13.5px;font-weight:800;color:#EAF2FF;">${esc(label)}</div>
        <div style="font-size:12px;color:#9FB2D4;margin-top:3px;">${esc(sublabel)}</div>
      </div>
    </div>
  `;
}

async function renderNebulaDashboard(view) {
  const role = STATE.user?.role || "DIRECTEUR";
  window._lastDashboardData = null;

  // ------------------------------------------------------------------------
  // 1. VUE DIRECTEUR — CENTRE DE PILOTAGE STRATÉGIQUE COMPLET
  // ------------------------------------------------------------------------
  if (role === "DIRECTEUR") {
    const d = await api("/api/dashboard");
    window._lastDashboardData = d;
    const k = d.kpis || {};
    const bilan = d.bilan_classes || [];
    const paiements = d.derniers_paiements || [];
    const courbe = d.courbe_mois || [];

    const pctFilles = k.total_eleves ? (k.filles * 100) / k.total_eleves : 0;
    const totalAttendu = (k.encaisse_total || 0) + (k.reste_a_recouvrer || 0);
    const maxMonth = Math.max(...courbe.map((m) => m.total || 0), 10000);

    const barsSvg = courbe.length
      ? `<svg viewBox="0 0 460 170" width="100%" height="170">
          <defs>
            <linearGradient id="nebBarGrad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stop-color="#22D3EE"/>
              <stop offset="100%" stop-color="#2563EB"/>
            </linearGradient>
          </defs>
          <line x1="34" y1="138" x2="442" y2="138" stroke="rgba(148,163,184,0.28)" stroke-width="1.2"/>
          ${courbe.map((m, idx) => {
            const bw = 50;
            const gap = Math.min(82, 360 / Math.max(1, courbe.length));
            const x = 58 + idx * gap;
            const h = Math.max(8, Math.round(((m.total || 0) / maxMonth) * 104));
            const y = 138 - h;
            return `
              <rect x="${x}" y="${y}" width="${bw}" height="${h}" rx="7" fill="url(#nebBarGrad)"/>
              <text x="${x + bw / 2}" y="${y - 6}" text-anchor="middle" font-size="10.5" font-weight="800" fill="#22D3EE">${Math.round((m.total || 0) / 1000)}k</text>
              <text x="${x + bw / 2}" y="156" text-anchor="middle" font-size="11" fill="#9FB2D4">${esc(m.mois)}</text>
            `;
          }).join("")}
        </svg>`
      : `<p style="color:#9FB2D4;padding:18px;">Aucun encaissement enregistré.</p>`;

    view.innerHTML = `
      <div class="kpi-grid">
        <div class="kpi-card">
          <div>
            <div class="kpi-label">Effectif Élèves Actifs</div>
            <div class="kpi-value"><span class="nebula-counter" data-target="${k.total_eleves || 0}">0</span></div>
            <div class="kpi-sub">Filles : <strong>${k.filles || 0}</strong> · Garçons : <strong>${k.garcons || 0}</strong> · EDI : <strong>${k.edi || 0}</strong></div>
          </div>
          <div class="kpi-icon">🎓</div>
        </div>
        <div class="kpi-card kpi-violet">
          <div>
            <div class="kpi-label">Classes &amp; Corps Enseignant</div>
            <div class="kpi-value"><span class="nebula-counter" data-target="${k.nb_classes || 0}">0</span> salles</div>
            <div class="kpi-sub"><strong>${k.nb_profs || 0}</strong> enseignants · dont <strong>${k.nb_vacataires || 0}</strong> vacataires</div>
          </div>
          <div class="kpi-icon" style="color:#C4B5FD;border-color:rgba(139,92,246,0.4);background:rgba(139,92,246,0.15);">🏫</div>
        </div>
        <div class="kpi-card kpi-emerald">
          <div>
            <div class="kpi-label">Encaissements Totaux</div>
            <div class="kpi-value" style="font-size:21px;"><span class="nebula-counter" data-target="${k.encaisse_total || 0}" data-fcfa="1">0 FCFA</span></div>
            <div class="kpi-sub">Recouvrement : <strong>${fmtNote(k.taux_recouvrement || 0)}%</strong> · Reste : ${fmtFCFA(k.reste_a_recouvrer || 0)}</div>
          </div>
          <div class="kpi-icon" style="color:#6EE7B7;border-color:rgba(16,185,129,0.4);background:rgba(16,185,129,0.15);">💎</div>
        </div>
        <div class="kpi-card kpi-amber">
          <div>
            <div class="kpi-label">Solde Net en Caisse</div>
            <div class="kpi-value" style="font-size:21px;"><span class="nebula-counter" data-target="${k.solde_caisse || 0}" data-fcfa="1">0 FCFA</span></div>
            <div class="kpi-sub">Dépenses : <strong>${fmtFCFA(k.depenses_total || 0)}</strong></div>
          </div>
          <div class="kpi-icon" style="color:#FCD34D;border-color:rgba(245,158,11,0.4);background:rgba(245,158,11,0.15);">⚡</div>
        </div>
      </div>

      <!-- Jauges radiales dynamiques NEBULA 7.0 -->
      <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(270px,1fr));gap:14px;margin-bottom:18px;">
        ${renderNebulaRadialGauge(k.taux_recouvrement || 0, "#10B981", "Taux de Recouvrement Financier", `${fmtFCFA(k.encaisse_total || 0)} sur ${fmtFCFA(totalAttendu)}`)}
        ${renderNebulaRadialGauge(pctFilles, "#22D3EE", "Parité Filles / Effectif Global", `${k.filles || 0} Filles · ${k.garcons || 0} Garçons`)}
        ${renderNebulaRadialGauge(
          NEBULA_NAV_STATE.badges?.eleves ? Math.max(0, 100 - Math.min(100, (NEBULA_NAV_STATE.badges.notes_attente || 0))) : 75,
          "#8B5CF6",
          "Suivi Pédagogique & Synchronisation",
          `6e → Terminale · Calcul Diabo actif`
        )}
      </div>

      <div class="quick-hub">
        <button class="hub-btn" onclick="openInscriptionModal()"><span>➕</span><span>Nouvelle Inscription</span></button>
        <button class="hub-btn" onclick="navigateTo('listes')"><span>📋</span><span>Fiches Alphabétiques</span></button>
        <button class="hub-btn" onclick="STATE.notesSubtab='bulletins';navigateTo('notes')"><span>🎓</span><span>Éditer les Bulletins</span></button>
        <button class="hub-btn" onclick="navigateTo('caisse')"><span>💳</span><span>Encaisser &amp; Reçus QR</span></button>
        <button class="hub-btn" onclick="navigateTo('sync')"><span>🔄</span><span>Synchro Domicile ↔ Collège</span></button>
      </div>

      <div class="grid-2">
        <div class="card">
          <div class="card-header">
            <div>
              <div class="card-title">Bilan par Classe &amp; Accès Direct (6e → Terminale)</div>
              <div class="card-subtitle">Accédez en 1 clic à la Fiche alphabétique (avec dates de naissance) ou aux Bulletins</div>
            </div>
          </div>
          <div class="table-wrap">
            <table class="data-table">
              <thead>
                <tr>
                  <th>Classe</th>
                  <th>Inscrits (F / G)</th>
                  <th>Encaissé / Attendu</th>
                  <th>Accès rapide</th>
                </tr>
              </thead>
              <tbody>
                ${bilan.map((c) => `
                  <tr>
                    <td><strong>${esc(c.nom)}</strong><div style="font-size:11px;opacity:0.75;">${esc(c.serie)}</div></td>
                    <td><strong>${c.inscrits}</strong> <span style="font-size:12px;opacity:0.8;">(${c.filles || 0}F / ${c.garcons || 0}G)</span></td>
                    <td><strong style="color:#10B981;">${fmtFCFA(c.paye)}</strong> <span style="font-size:11.5px;opacity:0.75;">/ ${fmtFCFA(c.attendu)}</span></td>
                    <td style="white-space:nowrap;">
                      <button class="btn btn-sm btn-outline" onclick="openListeVerificationClasse(${c.id})">📋 Liste</button>
                      <button class="btn btn-sm btn-primary" onclick="STATE.selectedClasseId=${c.id};STATE.notesSubtab='bulletins';navigateTo('notes')">🎓 Bulletins</button>
                    </td>
                  </tr>
                `).join("")}
              </tbody>
            </table>
          </div>
        </div>

        <div style="display:flex;flex-direction:column;gap:18px;">
          <div class="card" style="margin-bottom:0;">
            <div class="card-header">
              <div>
                <div class="card-title">Courbe Lumineuse des Encaissements Mensuels</div>
                <div class="card-subtitle">Évolution des recettes en FCFA</div>
              </div>
            </div>
            <div class="card-body">${barsSvg}</div>
          </div>

          <div class="card" style="margin-bottom:0;">
            <div class="card-header">
              <div>
                <div class="card-title">Derniers Reçus Officiels Émis</div>
                <div class="card-subtitle">Réimpression instantanée avec QR Code</div>
              </div>
            </div>
            <div class="table-wrap">
              <table class="data-table">
                <thead>
                  <tr><th>N° Reçu</th><th>Élève</th><th>Montant</th><th>Reçu</th></tr>
                </thead>
                <tbody>
                  ${paiements.slice(0, 5).map((p) => `
                    <tr>
                      <td><span class="badge badge-blue">${esc(p.numero_recu)}</span></td>
                      <td><strong>${esc(p.nom)} ${esc(p.prenom)}</strong><br/><span style="font-size:11px;opacity:0.75;">${esc(p.classe_nom)}</span></td>
                      <td><strong style="color:#10B981;">${fmtFCFA(p.montant)}</strong></td>
                      <td><button class="btn btn-sm btn-outline" onclick="previewRecuById(${p.id})">🖨️</button></td>
                    </tr>
                  `).join("")}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      </div>
    `;
    animateNebulaNumbers(view);
    return;
  }

  // ------------------------------------------------------------------------
  // 2. VUE CENSEUR — PILOTAGE PÉDAGOGIQUE & SCOLARITÉ (SANS FINANCES)
  // ------------------------------------------------------------------------
  if (role === "CENSEUR") {
    const [elRes, syncRes] = await Promise.all([
      api("/api/eleves"),
      api("/api/sync/infos"),
    ]);
    const classes = STATE.classes || [];
    const eleves = (elRes.eleves || []).filter((e) => e.statut_actif === "Actif");
    const filles = eleves.filter((e) => e.sexe === "F").length;
    const garcons = eleves.length - filles;
    const enseignants = STATE.enseignants || [];
    const nbPendingNotes = NEBULA_NAV_STATE.badges?.notes_attente || 0;

    view.innerHTML = `
      <div class="kpi-grid">
        <div class="kpi-card">
          <div>
            <div class="kpi-label">Élèves Actifs (Censorat)</div>
            <div class="kpi-value"><span class="nebula-counter" data-target="${eleves.length}">0</span></div>
            <div class="kpi-sub">Filles : <strong>${filles}</strong> · Garçons : <strong>${garcons}</strong></div>
          </div>
          <div class="kpi-icon">🎓</div>
        </div>
        <div class="kpi-card kpi-violet">
          <div>
            <div class="kpi-label">Classes &amp; Séries</div>
            <div class="kpi-value"><span class="nebula-counter" data-target="${classes.length}">0</span></div>
            <div class="kpi-sub">De la 6ème à la Terminale</div>
          </div>
          <div class="kpi-icon">🏫</div>
        </div>
        <div class="kpi-card kpi-emerald">
          <div>
            <div class="kpi-label">Professeurs &amp; Codes Actifs</div>
            <div class="kpi-value"><span class="nebula-counter" data-target="${enseignants.length}">0</span></div>
            <div class="kpi-sub">1 ou 2 disciplines attribuées</div>
          </div>
          <div class="kpi-icon">👨‍🏫</div>
        </div>
        <div class="kpi-card kpi-amber">
          <div>
            <div class="kpi-label">Lignes de Notes à Compléter</div>
            <div class="kpi-value"><span class="nebula-counter" data-target="${nbPendingNotes}">0</span></div>
            <div class="kpi-sub">${(syncRes.historique || []).length} synchro(s) reçue(s)</div>
          </div>
          <div class="kpi-icon">📝</div>
        </div>
      </div>

      <div class="quick-hub">
        <button class="hub-btn" onclick="navigateTo('eleves')"><span>🎓</span><span>Dossiers des Élèves</span></button>
        <button class="hub-btn" onclick="navigateTo('enseignants')"><span>👨‍🏫</span><span>Codes Profs &amp; Emplois du Temps</span></button>
        <button class="hub-btn" onclick="navigateTo('listes')"><span>📋</span><span>Fiches Alphabétiques (Dates naiss.)</span></button>
        <button class="hub-btn" onclick="navigateTo('notes')"><span>📑</span><span>Saisie Notes &amp; Bulletins</span></button>
        <button class="hub-btn" onclick="navigateTo('sync')"><span>🔄</span><span>Fusionner Notes des Profs (.biolab)</span></button>
      </div>
    `;
    animateNebulaNumbers(view);
    return;
  }

  // ------------------------------------------------------------------------
  // 3. VUE INTENDANT — PILOTAGE TRÉSORERIE & RECOUVREMENT UNIQUEMENT
  // ------------------------------------------------------------------------
  if (role === "INTENDANT") {
    const [caisseRes, elRes] = await Promise.all([api("/api/caisse"), api("/api/eleves")]);
    const paiements = (caisseRes.paiements || []).filter((p) => !p.annule);
    const depenses = (caisseRes.depenses || []).filter((d) => !d.annule);
    const elevesActifs = (elRes.eleves || []).filter((e) => e.statut_actif === "Actif");

    const totalEncaisse = paiements.reduce((s, p) => s + (p.montant || 0), 0);
    const totalDepenses = depenses.reduce((s, d) => s + (d.montant || 0), 0);
    const reste = elevesActifs.reduce((s, e) => s + Math.max(0, e.reste_a_payer || 0), 0);
    const attendu = totalEncaisse + reste;
    const pct = attendu ? (totalEncaisse * 100) / attendu : 0;
    const nbImpayes = elevesActifs.filter((e) => (e.reste_a_payer || 0) > 0).length;

    view.innerHTML = `
      <div class="kpi-grid">
        <div class="kpi-card kpi-emerald">
          <div>
            <div class="kpi-label">Total Encaissé Validé</div>
            <div class="kpi-value" style="font-size:21px;"><span class="nebula-counter" data-target="${totalEncaisse}" data-fcfa="1">0 FCFA</span></div>
            <div class="kpi-sub">Attendu : ${fmtFCFA(attendu)}</div>
          </div>
          <div class="kpi-icon">💳</div>
        </div>
        <div class="kpi-card kpi-amber">
          <div>
            <div class="kpi-label">Reste à Recouvrer</div>
            <div class="kpi-value" style="font-size:21px;"><span class="nebula-counter" data-target="${reste}" data-fcfa="1">0 FCFA</span></div>
            <div class="kpi-sub">${nbImpayes} élève(s) avec reste à payer</div>
          </div>
          <div class="kpi-icon">⏳</div>
        </div>
        <div class="kpi-card">
          <div>
            <div class="kpi-label">Solde Net de Caisse</div>
            <div class="kpi-value" style="font-size:21px;"><span class="nebula-counter" data-target="${totalEncaisse - totalDepenses}" data-fcfa="1">0 FCFA</span></div>
            <div class="kpi-sub">Dépenses : ${fmtFCFA(totalDepenses)}</div>
          </div>
          <div class="kpi-icon">🏦</div>
        </div>
      </div>

      <div style="margin-bottom:18px;">
        ${renderNebulaRadialGauge(pct, "#10B981", "Progression du Recouvrement des Frais Scolaires", `${paiements.length} reçu(s) actif(s) · ${nbImpayes} dossier(s) non soldé(s)`)}
      </div>

      <div class="quick-hub">
        <button class="hub-btn" onclick="navigateTo('caisse')"><span>💳</span><span>Ouvrir la Caisse &amp; Émettre un Reçu</span></button>
        <button class="hub-btn" onclick="navigateTo('eleves')"><span>🎓</span><span>Liste des Élèves À jour / Non à jour</span></button>
        <button class="hub-btn" onclick="navigateTo('sync')"><span>🔄</span><span>Synchroniser avec le Directeur (.biolab)</span></button>
      </div>
    `;
    animateNebulaNumbers(view);
    return;
  }

  // ------------------------------------------------------------------------
  // 4. VUE PROFESSEUR — PILOTAGE PERSONNEL DE SES SEULES SALLES & MATIÈRES
  // ------------------------------------------------------------------------
  const pData = await api("/api/prof/mon_espace");
  const prof = pData.professeur || {};
  const affs = pData.affectations || [];
  const edt = pData.emploi_du_temps || [];
  const totalEl = affs.reduce((acc, a) => acc + (a.nb_participants || 0), 0);

  view.innerHTML = `
    <div class="kpi-grid">
      <div class="kpi-card">
        <div>
          <div class="kpi-label">Mes Salles Attribuées</div>
          <div class="kpi-value"><span class="nebula-counter" data-target="${affs.length}">0</span></div>
          <div class="kpi-sub">${esc([prof.matiere_1_nom, prof.matiere_2_nom].filter(Boolean).join(" & ") || prof.specialite || "")}</div>
        </div>
        <div class="kpi-icon">🏫</div>
      </div>
      <div class="kpi-card kpi-emerald">
        <div>
          <div class="kpi-label">Élèves Suivis dans mes Salles</div>
          <div class="kpi-value"><span class="nebula-counter" data-target="${totalEl}">0</span></div>
          <div class="kpi-sub">Uniquement les participants à ma discipline</div>
        </div>
        <div class="kpi-icon">👥</div>
      </div>
      <div class="kpi-card kpi-violet">
        <div>
          <div class="kpi-label">Créneaux d'Emploi du Temps</div>
          <div class="kpi-value"><span class="nebula-counter" data-target="${edt.length}">0</span></div>
          <div class="kpi-sub">Programmation hebdomadaire</div>
        </div>
        <div class="kpi-icon">🗓️</div>
      </div>
    </div>

    <div class="quick-hub">
      <button class="hub-btn" onclick="openNebulaNavItem('espace_prof','saisie')"><span>📝</span><span>Saisir les Notes de mes Salles</span></button>
      <button class="hub-btn" onclick="openNebulaNavItem('espace_prof','edt')"><span>🗓️</span><span>Consulter mon Emploi du Temps</span></button>
      <button class="hub-btn" onclick="openNebulaNavItem('espace_prof','sync')"><span>🔄</span><span>Actualiser mon Travail vers le Collège</span></button>
    </div>
  `;
  animateNebulaNumbers(view);
}
