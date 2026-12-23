// ==========================================================================
// BIOLAB NEBULA 7.0 — SECTIONS 5.4 & 6 : CLÔTURE ANNUELLE EN 7 ÉTAPES,
// CONSULTATION D'ARCHIVES EN LECTURE SEULE, SESSIONS ACTIVES & INTÉGRITÉ DB
// ==========================================================================

window.NEBULA_ANNUAL_STEP_BACKUP_DONE = false;

window.renderParametres = async function renderNebulaParametres(view) {
  const p = STATE.parametres;
  const tab = STATE.paramSubtab || "timbre";

  view.innerHTML = `
    <div class="card">
      <div class="subtabs">
        <div class="subtab ${tab === 'timbre' ? 'active' : ''}" onclick="STATE.paramSubtab='timbre';renderParametres(document.getElementById('app-view'))">🏛️ 1. Timbre, Logo &amp; Éco-Papier</div>
        <div class="subtab ${tab === 'comptes' ? 'active' : ''}" onclick="STATE.paramSubtab='comptes';renderParametres(document.getElementById('app-view'))">👥 2. Comptes &amp; Profils</div>
        <div class="subtab ${tab === 'passage' ? 'active' : ''}" onclick="STATE.paramSubtab='passage';renderParametres(document.getElementById('app-view'))">🎓 3. Clôture Annuelle (7 étapes)</div>
        <div class="subtab ${tab === 'sauvegarde' ? 'active' : ''}" onclick="STATE.paramSubtab='sauvegarde';renderParametres(document.getElementById('app-view'))">💾 4. Sauvegardes, Intégrité &amp; Archives</div>
        <div class="subtab ${tab === 'securite' ? 'active' : ''}" onclick="STATE.paramSubtab='securite';renderParametres(document.getElementById('app-view'))">🛡️ 5. Sécurité, Réseau &amp; Sessions</div>
        <div class="subtab ${tab === 'diagnostic' ? 'active' : ''}" onclick="STATE.paramSubtab='diagnostic';renderParametres(document.getElementById('app-view'))">🔬 6. Audit &amp; État Technique</div>
        <div class="subtab ${tab === 'mise_en_service' ? 'active' : ''}" onclick="STATE.paramSubtab='mise_en_service';renderParametres(document.getElementById('app-view'))">🚀 7. Mise en Service Réelle (Pré-Rentrée)</div>
        <div class="subtab ${tab === 'edition' ? 'active' : ''}" onclick="STATE.paramSubtab='edition';renderParametres(document.getElementById('app-view'))">🔐 8. Centre d'édition sécurisée</div>
        <div class="subtab ${tab === 'apropos' ? 'active' : ''}" onclick="STATE.paramSubtab='apropos';renderParametres(document.getElementById('app-view'))">ℹ️ 9. À propos / Concepteur</div>
      </div>
      <div class="card-body" id="param-inner-body">Chargement…</div>
    </div>
  `;

  const inner = document.getElementById("param-inner-body");

  // v7.5 « Les Petits Plus »
  if (tab === "edition" && typeof ppRenderCentreEdition === "function") {
    await ppRenderCentreEdition(inner);
    return;
  }
  if (tab === "apropos" && typeof ppRenderAPropos === "function") {
    await ppRenderAPropos(inner);
    return;
  }

  if (tab === "timbre") {
    const currentLogo = (p.logo_etablissement_data_uri || "").trim();
    window._pendingLogoDataUri = currentLogo;
    inner.innerHTML = `
      <div class="form-grid">
        <div class="form-group" style="grid-column:1/-1;padding:14px;border-radius:11px;background:rgba(8,15,32,0.55);border:1px solid rgba(34,211,238,0.28);">
          <label style="font-size:13px;font-weight:900;color:#22D3EE;margin-bottom:8px;display:block;">🛡️ Emblème / Armoiries Officielles sur tous les Imprimés A4 (Bulletins, Reçus, Certificats, PV)</label>
          <div style="display:flex;align-items:center;gap:16px;flex-wrap:wrap;">
            <div id="prm-logo-preview-box" style="width:84px;height:84px;border-radius:10px;background:#FFFFFF;border:1px solid #cbd5e1;display:flex;align-items:center;justify-content:center;overflow:hidden;">
              ${currentLogo ? `<img src="${currentLogo}" alt="Logo" style="width:76px;height:76px;object-fit:contain;" />` : `<span style="font-size:11px;color:#64748b;text-align:center;padding:4px;">Aucun logo</span>`}
            </div>
            <div style="display:flex;flex-direction:column;gap:8px;">
              <div style="display:flex;gap:8px;flex-wrap:wrap;">
                <label class="btn btn-outline btn-sm" style="cursor:pointer;">
                  📂 Charger un fichier image (PNG/JPG)
                  <input type="file" accept="image/*" style="display:none;" onchange="handleSchoolLogoUpload(event)" />
                </label>
                <button type="button" class="btn btn-emerald btn-sm" onclick="applyGeneratedSchoolCrest()">⭐ Générer le Blason Officiel CEG de Diabo en 1 clic</button>
                <button type="button" class="btn btn-danger-soft btn-sm" onclick="clearSchoolLogoSelection()">🗑️ Retirer</button>
              </div>
              <div style="display:flex;gap:18px;flex-wrap:wrap;margin-top:2px;">
                <label style="display:flex;align-items:center;gap:7px;cursor:pointer;font-size:12.5px;">
                  <input type="checkbox" id="prm-filigrane" ${p.filigrane_actif === "1" ? "checked" : ""} />
                  <span>Afficher aussi en filigrane discret au centre des pages A4</span>
                </label>
                <label style="display:flex;align-items:center;gap:7px;cursor:pointer;font-size:12.5px;">
                  <input type="checkbox" id="prm-eco-papier" ${p.mode_eco_papier === "1" ? "checked" : ""} />
                  <span>🍃 Activer les impressions Éco-Papier (2 reçus / billets A5 par feuille A4)</span>
                </label>
              </div>
            </div>
          </div>
        </div>
        <div class="form-group" style="grid-column:1/-1;">
          <label>Ministère de tutelle</label>
          <input type="text" id="prm-min" class="input" value="${esc(p.timbre_ligne1)}" />
        </div>
        <div class="form-group">
          <label>Région</label>
          <input type="text" id="prm-reg" class="input" value="${esc(p.timbre_region)}" />
        </div>
        <div class="form-group">
          <label>Direction Provinciale</label>
          <input type="text" id="prm-prov" class="input" value="${esc(p.timbre_direction_provinciale)}" />
        </div>
        <div class="form-group" style="grid-column:1/-1;">
          <label>Direction Régionale</label>
          <input type="text" id="prm-dreg" class="input" value="${esc(p.timbre_direction_regionale)}" />
        </div>
        <div class="form-group" style="grid-column:1/-1;">
          <label>Nom officiel de l'établissement</label>
          <input type="text" id="prm-nom" class="input" value="${esc(p.nom_etablissement)}" />
        </div>
        <div class="form-group">
          <label>Devise nationale</label>
          <input type="text" id="prm-devise" class="input" value="${esc(p.devise_pays)}" />
        </div>
        <div class="form-group">
          <label>Localité d'édition (affichée en bas où signe le Directeur)</label>
          <input type="text" id="prm-ville" class="input" value="${esc(p.ville)}" />
        </div>
        <div class="form-group">
          <label>Titre du signataire</label>
          <input type="text" id="prm-titre-chef" class="input" value="${esc(p.chef_etablissement_titre)}" />
        </div>
        <div class="form-group">
          <label>Nom &amp; Prénom du Directeur (optionnel sous la signature)</label>
          <input type="text" id="prm-nom-chef" class="input" value="${esc(p.chef_etablissement_nom)}" placeholder="Laisser vide ou saisir le nom..." />
        </div>
        <div class="form-group" style="grid-column:1/-1;">
          <label>Formule de calcul de la Moyenne Annuelle (réglée par défaut sur (T1 + T2 + T3) / 3)</label>
          <select id="prm-formule-ann" class="input">
            <option value="SOMME_DIV_3" ${p.formule_annuelle !== "POND_T3_DOUBLE" ? "selected" : ""}>(T1 + T2 + T3) / 3 — Moyenne des 3 trimestres (Par défaut)</option>
            <option value="POND_T3_DOUBLE" ${p.formule_annuelle === "POND_T3_DOUBLE" ? "selected" : ""}>(T1 + T2 + 2 × T3) / 4 — Pondération double du 3e trimestre</option>
          </select>
        </div>
        <div class="form-group" style="grid-column:1/-1;margin-top:4px;">
          <label style="display:flex;align-items:center;gap:9px;cursor:pointer;color:#EAF2FF;">
            <input type="checkbox" id="prm-aide-login" ${p.afficher_aide_connexion !== "0" ? "checked" : ""} />
            <span>Mode Essais : afficher le bouton discret « 🔑 Aide essais » sur l'écran de connexion (décochez en exploitation réelle)</span>
          </label>
        </div>
      </div>
      <button class="btn btn-primary" style="margin-top:16px;" onclick="saveParametres()">💾 Enregistrer les paramètres</button>
    `;
    return;
  }

  if (tab === "comptes") {
    const uRes = await api("/api/utilisateurs");
    inner.innerHTML = `
      <div class="rule-banner">
        <strong>Séparation stricte des 4 profils BIOLAB_VISION :</strong>
        • <strong>DIRECTEUR</strong> : accès complet · <strong>CENSEUR</strong> : Censorat &amp; Scolarité · <strong>INTENDANT</strong> : Caisse &amp; Élèves à jour · <strong>PROFESSEUR</strong> : Volet codé limité à ses salles &amp; matières.
      </div>
      <div class="form-grid" style="margin-bottom:16px;align-items:end;background:rgba(8,15,32,0.55);padding:14px;border-radius:11px;border:1px solid rgba(148,163,184,0.2);">
        <div class="form-group"><label>Nom d'utilisateur *</label><input type="text" id="nu-ident" class="input" placeholder="Ex: Censeur Adjoint" /></div>
        <div class="form-group"><label>Nom complet / Fonction *</label><input type="text" id="nu-nom" class="input" placeholder="Ex: M. YONLI — Censeur Adjoint" /></div>
        <div class="form-group">
          <label>Profil d'accès *</label>
          <select id="nu-role" class="input">
            <option value="CENSEUR">CENSEUR (Scolarité &amp; Notes)</option>
            <option value="INTENDANT">INTENDANT (Caisse uniquement)</option>
            <option value="DIRECTEUR">DIRECTEUR (Accès complet)</option>
          </select>
        </div>
        <div class="form-group"><label>Mot de passe initial *</label><input type="password" id="nu-pwd" class="input" placeholder="Provisoire, min. 8 caractères" /></div>
        <div><button class="btn btn-emerald" onclick="createNewUserAccount()">➕ Créer le compte</button></div>
      </div>

      <div class="table-wrap">
        <table class="data-table">
          <thead><tr><th>Identifiant</th><th>Nom complet</th><th>Profil</th><th>Statut</th><th>Nouveau mot de passe</th><th>Action</th></tr></thead>
          <tbody>
            ${(uRes.utilisateurs || []).map((u) => `
              <tr>
                <td><code>${esc(u.identifiant)}</code></td>
                <td><input type="text" class="input" id="unom-${u.id}" value="${esc(u.nom_complet)}" /></td>
                <td>
                  <select class="input" id="urole-${u.id}">
                    <option value="DIRECTEUR" ${u.role === "DIRECTEUR" ? "selected" : ""}>DIRECTEUR</option>
                    <option value="CENSEUR" ${u.role === "CENSEUR" || u.role === "SCOLARITE" ? "selected" : ""}>CENSEUR</option>
                    <option value="INTENDANT" ${u.role === "INTENDANT" ? "selected" : ""}>INTENDANT</option>
                    <option value="PROFESSEUR" ${u.role === "PROFESSEUR" ? "selected" : ""}>PROFESSEUR (Codé)</option>
                  </select>
                </td>
                <td><label style="display:flex;align-items:center;gap:6px;"><input type="checkbox" id="uact-${u.id}" ${u.actif ? "checked" : ""} /><span>Actif</span></label></td>
                <td><input type="password" class="input" id="upwd-${u.id}" placeholder="Laisser vide si inchangé" /></td>
                <td><button class="btn btn-sm btn-primary" onclick="saveUserAccount(${u.id})">💾 Enregistrer</button></td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      </div>
    `;
    return;
  }

  // ------------------------------------------------------------------------
  // 5.4 GESTION ANNUELLE GUIDÉE EN 7 ÉTAPES + ARCHIVES EN LECTURE SEULE
  // ------------------------------------------------------------------------
  if (tab === "passage") {
    const [sim, badgesRes] = await Promise.all([api("/api/cloture_annee/simulation"), api("/api/nebula/badges")]);
    const curYr = parseInt(String(p.annee_scolaire || "2026-2027").slice(0, 4), 10) || 2026;
    const nextAnnee = `${curYr + 1}-${curYr + 2}`;
    const notesAtt = badgesRes.badges?.notes_attente || 0;

    const sevenSteps = [
      ["1. Vérification complétude", notesAtt === 0 ? "✅ Notes complètes" : `⚠️ ${notesAtt} note(s) ouverte(s)`],
      ["2. Simulation clôture", `✅ ${sim.recap_classes.length} classes simulées`],
      ["3. Sauvegarde obligatoire", window.NEBULA_ANNUAL_STEP_BACKUP_DONE ? "✅ Sauvegarde vérifiée" : "⏳ Requise ci-dessous"],
      ["4. Confirmation Directeur", "Validation explicite"],
      ["5. Archivage année terminée", "Copie figée en lecture seule"],
      ["6. Préparation nouvelle année", `Bascule vers ${nextAnnee}`],
      ["7. Contrôle classes & profs", "Affectations conservées"],
    ];

    inner.innerHTML = `
      <div class="rule-banner">
        <strong>Protocole sécurisé de Passage d'Année en 7 étapes (Section 5.4) :</strong>
        L'année terminée est systématiquement archivée dans un fichier SQLite horodaté consultable à tout moment en <strong>lecture seule stricte</strong> (aucune modification accidentelle possible).
      </div>

      <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(175px,1fr));gap:8px;margin-bottom:16px;">
        ${sevenSteps.map(([st, desc]) => `
          <div style="padding:9px 11px;border-radius:10px;background:rgba(8,15,32,0.6);border:1px solid rgba(34,211,238,0.22);">
            <div style="font-size:12px;font-weight:800;color:#22D3EE;">${esc(st)}</div>
            <div style="font-size:11.5px;color:#EAF2FF;margin-top:3px;">${esc(desc)}</div>
          </div>
        `).join("")}
      </div>

      <div style="display:flex;justify-content:space-between;align-items:end;flex-wrap:wrap;gap:12px;margin-bottom:16px;padding:12px 14px;background:rgba(8,15,32,0.55);border-radius:12px;border:1px solid rgba(148,163,184,0.2);">
        <div style="display:flex;gap:12px;align-items:end;flex-wrap:wrap;">
          <button class="btn ${window.NEBULA_ANNUAL_STEP_BACKUP_DONE ? 'btn-outline' : 'btn-primary'}" onclick="runMandatoryPreClosureBackup()">
            🛡️ Étape 3 · Générer &amp; Vérifier la sauvegarde obligatoire maintenant
          </button>
          <div class="form-group">
            <label>Nouvelle année scolaire cible (Étape 6)</label>
            <input type="text" id="cloture-next-annee" class="input" value="${esc(nextAnnee)}" style="width:170px;" />
          </div>
        </div>
        <button class="btn btn-emerald" onclick="executerPassageAnneeGuidé()">
          🎓 Étape 4 → 7 · Confirmer l'archivage &amp; Basculer vers ${esc(nextAnnee)}
        </button>
      </div>

      <div class="table-wrap">
        <table class="data-table">
          <thead>
            <tr><th>Classe Actuelle</th><th>Effectif</th><th>Admis (≥ 10/20)</th><th>Redoublants (7–9,99)</th><th>Exclus (&lt; 7/20)</th><th>Classe Supérieure Cible</th></tr>
          </thead>
          <tbody>
            ${sim.recap_classes.map((r) => `
              <tr>
                <td><strong>${esc(r.classe_nom)}</strong></td>
                <td>${r.effectif}</td>
                <td><span class="badge badge-green">${r.admis}</span></td>
                <td><span class="badge badge-amber">${r.redoublants}</span></td>
                <td><span class="badge badge-red">${r.exclus}</span></td>
                <td><strong>${esc(r.classe_cible)}</strong></td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      </div>
    `;
    return;
  }

  // ------------------------------------------------------------------------
  // 4. SAUVEGARDES AVEC CONTRÔLE D'INTÉGRITÉ, RESTAURATION & ARCHIVES RO
  // ------------------------------------------------------------------------
  if (tab === "sauvegarde") {
    const archRes = await api("/api/nebula/archives");
    const archives = archRes.archives || [];
    const ds = archRes.derniere_sauvegarde;
    const dsEtat = !ds ? "rouge" : ds.jours >= 7 ? "rouge" : ds.jours >= 2 ? "ambre" : "vert";
    const dsPhrase = !ds
      ? "Aucune sauvegarde locale trouvée. Créez-en une maintenant."
      : ds.jours <= 0 ? `Dernière sauvegarde aujourd'hui (${esc(ds.filename)}).`
      : ds.jours === 1 ? `Dernière sauvegarde hier (${esc(ds.filename)}).`
      : `Dernière sauvegarde il y a ${ds.jours} jours (${esc(ds.filename)}).`;

    const chiffAuto = Boolean(archRes.chiffrement_auto_actif);

    inner.innerHTML = `
      <div class="pl-alert-card ${dsEtat}" style="margin-bottom:14px;">${dsEtat === "vert" ? "✅" : "⚠️"} <div><strong>${dsPhrase}</strong></div></div>
      <div style="display:flex;gap:10px;flex-wrap:wrap;margin-bottom:16px;">
        <button class="btn btn-emerald" onclick="downloadProtectedFile('/api/backup/ceg_diabo.db', 'Sauvegarde_CEG_Diabo.db')">💾 Télécharger sur Clé USB (.db)</button>
        <button class="btn btn-primary" onclick="createVerifiedBackupNow()">🛡️ Créer une sauvegarde locale vérifiée (SHA-256)</button>
        <button class="btn btn-outline" onclick="verifyLiveDatabaseNow()">🔍 Tester l'intégrité de la base active</button>
        <button class="btn btn-outline" onclick="downloadProtectedFile('/api/export/eleves.xlsx', 'Eleves_CEG_Diabo.xlsx')">📤 Export Excel (.xlsx)</button>
        <button class="btn btn-danger-soft" onclick="resetViergeConfirm()">🧹 Base vierge (Production)</button>
      </div>

      <div style="margin-bottom:14px;padding:10px 14px;border-radius:10px;background:rgba(34,211,238,0.08);border:1px solid rgba(34,211,238,0.35);font-size:13px;line-height:1.5;">
        <strong>🔌 Copie automatique sur clé USB (v7.7) :</strong> créez une seule fois un dossier nommé <code>BIOLAB_SAUVEGARDES</code> à la racine de la clé USB dédiée. Tant que cette clé est branchée sur ce poste, la sauvegarde quotidienne y est recopiée automatiquement (14 dernières copies conservées). Les autres clés ne sont jamais modifiées.
      </div>

      <div class="card" style="margin-bottom:16px;">
        <div class="card-header">
          <div>
            <div class="card-title">💻 Migration vers un nouveau PC</div>
            <div class="card-subtitle">Changement de matériel : transférer toutes les données en 2 étapes</div>
          </div>
        </div>
        <div class="card-body" style="font-size:13px;line-height:1.7;">
          <strong>1. Sur l'ancien poste :</strong> cliquez sur « 💾 Télécharger sur Clé USB (.db) » ci-dessus, et copiez le fichier sur une clé USB.<br/>
          <strong>2. Sur le nouveau poste :</strong> installez BIOLAB_VISION normalement, terminez l'Assistant de Premier Lancement, puis revenez sur cette page et importez le fichier ci-dessous :
          <div style="display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-top:10px;">
            <input type="file" id="migration-file-input" accept=".db,.biolab_enc" class="input" style="max-width:360px;" />
            <button class="btn btn-primary" onclick="importerFichierMigration()">📥 Importer ce fichier</button>
          </div>
          <div id="migration-import-result" style="margin-top:10px;"></div>
        </div>
      </div>

      <div class="pl-alert-card ${chiffAuto ? "vert" : "ambre"}" style="align-items:flex-start;flex-direction:column;gap:10px;">
        <div style="display:flex;gap:12px;align-items:center;">
          <span style="font-size:20px;">${chiffAuto ? "🔒" : "🔓"}</span>
          <div>
            <strong>${chiffAuto ? "Chiffrement automatique des sauvegardes : activé." : "Chiffrement automatique des sauvegardes : non activé."}</strong>
            <div style="font-size:12px;color:#9FB2D4;margin-top:3px;">
              Une fois activée, cette phrase chiffre automatiquement la sauvegarde quotidienne, sa copie sur clé USB, et toute
              sauvegarde locale (manuelle, avant clôture d'année, avant remise à neuf, de secours avant restauration).
              <strong>Portée réelle :</strong> cela protège une clé USB ou un fichier perdu/volé — pas un poste déjà compromis,
              où la base de données est de toute façon accessible.
            </div>
          </div>
        </div>
        <div id="backup-passphrase-form" style="display:${chiffAuto ? "none" : "flex"};gap:8px;flex-wrap:wrap;width:100%;">
          <input type="password" id="bp-phrase1" class="input" placeholder="Nouvelle phrase secrète (min. 8 caractères)" style="max-width:280px;" autocomplete="new-password" />
          <input type="password" id="bp-phrase2" class="input" placeholder="Confirmez la phrase" style="max-width:280px;" autocomplete="new-password" />
          <button class="btn btn-primary btn-sm" onclick="activerChiffrementAutoSauvegardes()">🔒 Activer le chiffrement automatique</button>
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;">
          ${chiffAuto
            ? `<button class="btn btn-outline btn-sm" onclick="document.getElementById('backup-passphrase-form').style.display='flex'">✏️ Modifier la phrase</button>
               <button class="btn btn-danger-soft btn-sm" onclick="desactiverChiffrementAutoSauvegardes()">🔓 Désactiver</button>`
            : ""}
        </div>
      </div>

      <div id="integrity-report-banner" style="display:none;margin:14px 0;"></div>

      <div class="table-wrap" style="margin-top:14px;">
        <table class="data-table">
          <thead>
            <tr>
              <th>Fichier Sauvegarde / Archive</th>
              <th>Année</th>
              <th>Date</th>
              <th>Contenu</th>
              <th>Intégrité SQLite &amp; SHA-256</th>
              <th>Actions (Lecture seule / Restauration)</th>
            </tr>
          </thead>
          <tbody>
            ${archives.length ? archives.map((a) => `
              <tr>
                <td><code>${esc(a.filename)}</code>${a.encrypted ? ` <span class="badge badge-sky" title="Fichier chiffré">🔒</span>` : ""}</td>
                <td><span class="badge badge-blue">${esc(a.annee_scolaire)}</span></td>
                <td style="font-size:12px;">${esc(a.date)} (${a.size_kb} Ko)</td>
                <td style="font-size:12px;">${a.nb_eleves} élèves · ${a.nb_notes} notes</td>
                <td>
                  ${a.integrity_ok
                    ? `<span class="badge badge-green" title="SHA-256: ${esc(a.sha256_short)}">✅ Intègre (${esc(a.sha256_short.slice(0, 8))}…)</span>`
                    : `<span class="badge badge-red">❌ Corrompue ou phrase manquante</span>`}
                </td>
                <td style="white-space:nowrap;">
                  <button class="btn btn-sm btn-outline" onclick="openReadonlyArchiveModal('${esc(a.filename)}')">👁️ Consulter (Lecture seule)</button>
                  <button class="btn btn-sm btn-primary" onclick="restoreVerifiedBackupConfirm('${esc(a.filename)}')">♻️ Restaurer</button>
                </td>
              </tr>
            `).join("") : `<tr><td colspan="6" style="text-align:center;padding:20px;">Aucune sauvegarde locale enregistrée. Cliquez sur « Créer une sauvegarde locale vérifiée ».</td></tr>`}
          </tbody>
        </table>
      </div>
    `;
    return;
  }

  // ------------------------------------------------------------------------
  // 6. ESPACE 06 · SYSTÈME : HISTORIQUE DES OPÉRATIONS & ÉTAT TECHNIQUE
  // ------------------------------------------------------------------------
  if (tab === "diagnostic") {
    const qAud = window._sysAuditQ || "";
    const actAud = window._sysAuditAct || "";
    const diag = await api(`/api/nebula/audit_et_etat?q=${encodeURIComponent(qAud)}&action=${encodeURIComponent(actAud)}`);
    const et = diag.etat_technique;
    const evs = diag.audit?.events || [];
    const acts = diag.audit?.actions || [];

    inner.innerHTML = `
      <div class="grid-equal" style="margin-bottom:18px;">
        <div class="card" style="margin-bottom:0;">
          <div class="card-header">
            <div>
              <div class="card-title">🔬 État Technique du Logiciel &amp; Base SQLite</div>
              <div class="card-subtitle">${esc(et.software_version)}</div>
            </div>
            <span class="badge ${et.quick_check === 'ok' && et.v6_17_tables_preserved && !et.disk_low ? 'badge-green' : 'badge-red'}">
              ${et.quick_check === 'ok' && !et.disk_low ? '✅ Système Sain' : '⚠️ Vérifier'}
            </span>
          </div>
          <div class="card-body" style="font-size:13px;line-height:1.75;">
            • Moteur Python : <strong>${esc(et.python_version)}</strong> · SQLite : <strong>${esc(et.sqlite_version)}</strong> (Mode <code>${esc(et.journal_mode)}</code>)<br/>
            • Plateforme : <strong>${esc(et.os_platform)}</strong> · Bibliothèque Excel hors-ligne : <strong>${et.offline_openpyxl_bundled ? "Embarquée (vendor/openpyxl)" : "Absente"}</strong><br/>
            • Base active : <strong>${et.db_size_kb} Ko</strong> · <strong>${et.tables_total} tables</strong> (dont les <strong>17 tables v6.0 préservées : ${et.v6_17_tables_preserved ? "OUI" : "NON"}</strong>)<br/>
            • Espace disque disponible : <strong style="${et.disk_low ? "color:#dc2626;" : ""}">${et.disk_free_mb !== null ? `${(et.disk_free_mb / 1024).toFixed(1)} Go sur ${(et.disk_total_mb / 1024).toFixed(1)} Go (${et.disk_free_pct}%)` : "Inconnu"}</strong>${et.disk_low ? ' <span class="badge badge-red">⚠️ Faible — libérez de la place</span>' : ""}<br/>
            • Sauvegardes locales : <strong>${et.backups_count}</strong> (dernière : ${esc(et.latest_backup)}) · Migrations appliquées : <strong>${(et.migrations || []).map((m) => m.version).join(", ") || "Base initiale"}</strong>
          </div>
        </div>

        <div class="card" style="margin-bottom:0;">
          <div class="card-header">
            <div>
              <div class="card-title">📦 Volumétrie des Enregistrements Actifs</div>
              <div class="card-subtitle">Synthèse instantanée de la base locale</div>
            </div>
          </div>
          <div class="card-body" style="display:grid;grid-template-columns:repeat(2,1fr);gap:8px;font-size:12.5px;">
            <div>👥 Élèves actifs : <strong>${et.counts.eleves_actifs}</strong></div>
            <div>👨‍🏫 Enseignants : <strong>${et.counts.enseignants}</strong></div>
            <div>🏫 Classes : <strong>${et.counts.classes}</strong></div>
            <div>📝 Notes saisies : <strong>${et.counts.notes}</strong></div>
            <div>💳 Reçus valides : <strong>${et.counts.paiements}</strong></div>
            <div>🔒 Clôtures caisse : <strong>${et.counts.clotures_financieres}</strong></div>
            <div>🗄️ Docs archivés : <strong>${et.counts.archives_documentaires}</strong></div>
            <div>🔄 Synchros .biolab : <strong>${et.counts.synchronisations}</strong></div>
          </div>
        </div>
      </div>

      <div class="card" style="margin-bottom:0;">
        <div class="card-header">
          <div>
            <div class="card-title">📜 Historique Général des Opérations (${evs.length})</div>
            <div class="card-subtitle">Traçabilité horodatée de toutes les opérations sensibles</div>
          </div>
        </div>
        <div class="card-body" style="padding-bottom:8px;">
          <div class="form-grid">
            <div class="form-group">
              <label>Rechercher dans le journal</label>
              <input type="text" id="sys-aud-q" class="input" value="${esc(qAud)}" placeholder="Utilisateur, action, détail..." onkeydown="if(event.key==='Enter'){window._sysAuditQ=this.value;renderParametres(document.getElementById('app-view'));}" />
            </div>
            <div class="form-group">
              <label>Catégorie d'opération</label>
              <select id="sys-aud-act" class="input" onchange="window._sysAuditAct=this.value;renderParametres(document.getElementById('app-view'));">
                <option value="">Toutes les opérations</option>
                ${acts.map((a) => `<option value="${esc(a)}" ${a === actAud ? "selected" : ""}>${esc(a)}</option>`).join("")}
              </select>
            </div>
            <div style="display:flex;align-items:end;">
              <button class="btn btn-primary" onclick="window._sysAuditQ=document.getElementById('sys-aud-q').value;renderParametres(document.getElementById('app-view'));">🔎 Filtrer</button>
            </div>
          </div>
        </div>
        <div class="table-wrap">
          <table class="data-table">
            <thead><tr><th>Horodatage</th><th>Utilisateur</th><th>Action</th><th>Détails</th></tr></thead>
            <tbody>
              ${evs.map((e) => `
                <tr>
                  <td style="font-size:12px;white-space:nowrap;">${esc(e.horodatage)}</td>
                  <td><strong>${esc(e.utilisateur)}</strong></td>
                  <td><span class="badge badge-blue">${esc(e.action)}</span></td>
                  <td>${esc(e.details)}</td>
                </tr>
              `).join("")}
            </tbody>
          </table>
        </div>
      </div>
    `;
    return;
  }

  // ------------------------------------------------------------------------
  // 5. SECTION 6 : SÉCURITÉ, CONTRÔLE RÉSEAU LOCAL & SESSIONS ACTIVES
  // ------------------------------------------------------------------------
  if (tab === "securite") {
  const sec = await api("/api/nebula/sessions");
  const sessions = sec.sessions || [];
  inner.innerHTML = `
    <div class="grid-equal">
      <div class="card" style="margin-bottom:0;">
        <div class="card-header">
          <div>
            <div class="card-title">🌐 Contrôle des Interfaces &amp; Postes Autorisés</div>
            <div class="card-subtitle">Maîtrisez l'ouverture du serveur local aux postes Wi-Fi du collège</div>
          </div>
        </div>
        <div class="card-body">
          <label style="display:flex;align-items:flex-start;gap:10px;cursor:pointer;margin-bottom:14px;">
            <input type="checkbox" id="sec-lan-toggle" ${sec.reseau_local_autorise ? "checked" : ""} onchange="toggleLanAccessPolicy(this.checked)" style="margin-top:3px;" />
            <div>
              <strong style="color:#EAF2FF;">Autoriser les connexions Wi-Fi du réseau local du Collège</strong>
              <div style="font-size:12px;color:#9FB2D4;margin-top:3px;">
                Activé : les professeurs sur le même Wi-Fi local (${esc((sec.ips_locales || []).join(", ") || "LAN")}) peuvent synchroniser en 1 clic.<br/>
                Désactivé : <strong>mode poste isolé strict (127.0.0.1 uniquement)</strong>.
              </div>
            </div>
          </label>
          <div class="rule-banner" style="margin:0;">
            <strong>Protections actives BIOLAB NEBULA 7.0 :</strong><br/>
            • Cookies de session <code>HttpOnly</code> + <code>SameSite=Lax</code> (expiration 24h)<br/>
            • Transmission de jeton dans l'URL désactivée<br/>
            • Protection anti-CSRF et filtrage d'origine locale actifs
          </div>
        </div>
      </div>

      <div class="card" style="margin-bottom:0;">
        <div class="card-header">
          <div>
            <div class="card-title">🔐 Sessions &amp; Appareils Connectés (${sessions.length})</div>
            <div class="card-subtitle">Révocation immédiate à distance en cas d'oubli de fermeture</div>
          </div>
          <button class="btn btn-sm btn-danger-soft" onclick="revokeOtherSessionsNow()">Révoquer les autres appareils</button>
        </div>
        <div class="table-wrap">
          <table class="data-table">
            <thead><tr><th>Utilisateur</th><th>Profil</th><th>Expire le</th><th>Action</th></tr></thead>
            <tbody>
              ${sessions.map((s) => `
                <tr>
                  <td><strong>${esc(s.nom_complet)}</strong> ${s.is_current ? `<span class="badge badge-green">Cet écran</span>` : ""}</td>
                  <td><span class="badge badge-blue">${esc(s.role)}</span></td>
                  <td style="font-size:11.5px;">${esc(s.expires_at)}</td>
                  <td>
                    ${s.is_current
                      ? `<span style="font-size:11px;opacity:0.7;">Active</span>`
                      : `<button class="btn btn-sm btn-danger-soft" onclick="revokeSingleSession('${esc(s.session_id)}')">Révoquer</button>`}
                  </td>
                </tr>
              `).join("")}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  `;
    return;
  }

  if (tab === "mise_en_service") {
    const diag = await api("/api/nebula/diagnostic_mise_en_service");
    inner.innerHTML = `
      <div class="rule-banner">
        <strong>🚀 Assistant de Mise en Service Réelle &amp; Pré-Rentrée — CEG de Diabo :</strong>
        Vérifiez les <strong>8 points de conformité</strong> avant le démarrage officiel de l'année scolaire, téléchargez le <strong>Classeur Excel Multi-Onglets de Rentrée</strong> et basculez si souhaité vers une <strong>Base Vierge Prête à Saisir</strong> (une sauvegarde complète restaurable du jeu d'essai est créée automatiquement).
      </div>

      <div class="grid-equal" style="margin-bottom:16px;">
        <div class="card" style="margin-bottom:0;">
          <div class="card-header">
            <div>
              <div class="card-title">✅ Checklist de Conformité Pré-Rentrée (${diag.score_pret}/${diag.total_controles})</div>
              <div class="card-subtitle">État de préparation de l'établissement</div>
            </div>
          </div>
          <div class="card-body" style="padding-top:8px;">
            ${diag.controles.map((c) => `
              <div style="display:flex;justify-content:space-between;align-items:center;padding:8px 0;border-bottom:1px solid rgba(148,163,184,0.14);gap:10px;">
                <div>
                  <div style="font-weight:700;font-size:13px;">${c.ok ? "✅" : "🟠"} ${esc(c.titre)}</div>
                  <div style="font-size:11.5px;color:#9FB2D4;">${esc(c.detail)}</div>
                </div>
                <span class="badge ${c.ok ? "badge-green" : "badge-amber"}">${c.ok ? "Prêt" : "À vérifier"}</span>
              </div>
            `).join("")}
          </div>
        </div>

        <div class="card" style="margin-bottom:0;">
          <div class="card-header">
            <div>
              <div class="card-title">📦 Kit de Rentrée &amp; Bascule en Base Vierge</div>
              <div class="card-subtitle">Transition guidée sans perte de structure</div>
            </div>
          </div>
          <div class="card-body" style="display:flex;flex-direction:column;gap:12px;">
            <button class="btn btn-primary" onclick="downloadProtectedFile('/api/export/modele_rentree_complet.xlsx', 'Modele_Rentree_Complet_CEG_Diabo.xlsx')">
              📥 1. Télécharger le Classeur Excel Multi-Onglets de Rentrée (.xlsx)
            </button>
            <button class="btn btn-outline" onclick="navigateTo('eleves')">
              📤 2. Aller dans « Élèves &amp; Scolarité » pour importer votre liste Excel
            </button>

            <div style="margin-top:8px;padding:12px;border-radius:10px;background:rgba(245,158,11,0.1);border:1px solid rgba(245,158,11,0.35);">
              <div style="font-weight:800;margin-bottom:8px;">🧹 3. Initialiser une Base Vierge pour la Rentrée Réelle</div>
              <div class="form-group" style="margin-bottom:8px;">
                <label>Année scolaire officielle à ouvrir</label>
                <input type="text" id="mes-annee" class="input" value="${esc(diag.annee_scolaire)}" />
              </div>
              <label style="display:flex;align-items:center;gap:8px;font-size:12px;margin-bottom:10px;cursor:pointer;">
                <input type="checkbox" id="mes-hide-demo" checked />
                <span>Masquer automatiquement « Aide essais » sur l'écran de connexion</span>
              </label>
              <button class="btn btn-danger-soft" onclick="executeBasculeBaseViergeGui()">
                🚀 Créer une Sauvegarde Restaurable &amp; Basculer en Base Vierge
              </button>
              <div style="font-size:11px;color:#9FB2D4;margin-top:6px;">
                Note : les classes, matières, coefficients, enseignants et le timbre du CEG de Diabo sont conservés. Vous pouvez revenir aux données d'essai à tout moment via l'onglet « 4. Sauvegardes ».
              </div>
            </div>
          </div>
        </div>
      </div>
    `;
  }
};

window.handleSchoolLogoUpload = function handleSchoolLogoUpload(ev) {
  const file = ev.target.files?.[0];
  if (!file) return;
  const reader = new FileReader();
  reader.onload = () => {
    const img = new Image();
    img.onload = () => {
      const cv = document.createElement("canvas");
      cv.width = 160;
      cv.height = 160;
      const ctx = cv.getContext("2d");
      ctx.clearRect(0, 0, 160, 160);
      const ratio = Math.min(160 / img.width, 160 / img.height);
      const w = img.width * ratio;
      const h = img.height * ratio;
      ctx.drawImage(img, (160 - w) / 2, (160 - h) / 2, w, h);
      window._pendingLogoDataUri = cv.toDataURL("image/png");
      const box = document.getElementById("prm-logo-preview-box");
      if (box) box.innerHTML = `<img src="${window._pendingLogoDataUri}" alt="Logo" style="width:76px;height:76px;object-fit:contain;" />`;
      showToast("Logo redimensionné hors-ligne ! Cliquez sur « Enregistrer les paramètres ».");
    };
    img.src = reader.result;
  };
  reader.readAsDataURL(file);
};

window.applyGeneratedSchoolCrest = function applyGeneratedSchoolCrest() {
  if (typeof generateDefaultSchoolEmblemDataUri !== "function") return;
  window._pendingLogoDataUri = generateDefaultSchoolEmblemDataUri();
  const box = document.getElementById("prm-logo-preview-box");
  if (box) box.innerHTML = `<img src="${window._pendingLogoDataUri}" alt="Logo" style="width:76px;height:76px;object-fit:contain;" />`;
  showToast("Blason officiel CEG de Diabo généré ! Cliquez sur « Enregistrer les paramètres ».");
};

window.clearSchoolLogoSelection = function clearSchoolLogoSelection() {
  window._pendingLogoDataUri = "";
  const box = document.getElementById("prm-logo-preview-box");
  if (box) box.innerHTML = `<span style="font-size:11px;color:#64748b;text-align:center;padding:4px;">Aucun logo</span>`;
};

window.saveParametres = async function saveNebulaParametres() {
  await api("/api/parametres", {
    method: "POST",
    body: {
      timbre_ligne1: document.getElementById("prm-min").value,
      timbre_region: document.getElementById("prm-reg").value,
      timbre_direction_provinciale: document.getElementById("prm-prov").value,
      timbre_direction_regionale: document.getElementById("prm-dreg").value,
      nom_etablissement: document.getElementById("prm-nom").value,
      devise_pays: document.getElementById("prm-devise").value,
      ville: document.getElementById("prm-ville").value,
      chef_etablissement_titre: document.getElementById("prm-titre-chef").value,
      chef_etablissement_nom: document.getElementById("prm-nom-chef").value,
      formule_annuelle: document.getElementById("prm-formule-ann").value,
      afficher_aide_connexion: document.getElementById("prm-aide-login")?.checked ? "1" : "0",
      logo_etablissement_data_uri: window._pendingLogoDataUri !== undefined ? window._pendingLogoDataUri : (STATE.parametres.logo_etablissement_data_uri || ""),
      filigrane_actif: document.getElementById("prm-filigrane")?.checked ? "1" : "0",
      mode_eco_papier: document.getElementById("prm-eco-papier")?.checked ? "1" : "0",
    },
  });
  await bootstrapApp();
  showToast("Paramètres, Logo officiel A4 et options Éco-Papier enregistrés !");
  renderParametres(document.getElementById("app-view"));
};

window.executeBasculeBaseViergeGui = async function executeBasculeBaseViergeGui() {
  const annee_scolaire = document.getElementById("mes-annee")?.value.trim() || "2026-2027";
  const masquer_aide_connexion = Boolean(document.getElementById("mes-hide-demo")?.checked);
  // v7.7 : saisie du mot EFFACER (vérifié aussi par le serveur) ; en cas d'échec, tout est annulé
  const mot = prompt(`BASE VIERGE pour l'année ${annee_scolaire} — opération irréversible.\n\nÉlèves, notes, paiements, dépenses, clôtures, archives et photos seront effacés (classes, matières et enseignants conservés). Une archive vérifiée (SHA-256) est enregistrée avant dans data/backups/.\n\nPour confirmer, tapez le mot : EFFACER`);
  if (mot === null) return;
  if (String(mot).trim().toUpperCase() !== "EFFACER") {
    showToast("Confirmation incorrecte : rien n'a été effacé.", true);
    return;
  }
  try {
    const res = await api("/api/nebula/basculer_base_vierge_production", {
      method: "POST",
      body: { annee_scolaire, masquer_aide_connexion, confirmation: "EFFACER" },
    });
    await bootstrapApp();
    showToast(`Base vierge prête pour ${res.annee_scolaire} (Archive créée : ${res.backup_filename}) !`);
    renderParametres(document.getElementById("app-view"));
  } catch (err) {
    showToast(err.message, true);
  }
};

async function runMandatoryPreClosureBackup() {
  await api("/api/backups/creer", { method: "POST", body: {} });
  window.NEBULA_ANNUAL_STEP_BACKUP_DONE = true;
  showToast("Sauvegarde obligatoire créée et vérifiée (Étape 3 validée) !");
  renderParametres(document.getElementById("app-view"));
}

async function executerPassageAnneeGuidé() {
  if (!window.NEBULA_ANNUAL_STEP_BACKUP_DONE) {
    return showToast("Veuillez d'abord cliquer sur l'Étape 3 (Sauvegarde obligatoire) avant de confirmer la bascule.", true);
  }
  await executerPassageAnnee();
}

async function createVerifiedBackupNow() {
  await api("/api/backups/creer", { method: "POST", body: {} });
  if (typeof refreshNebulaNotificationCenter === "function") refreshNebulaNotificationCenter();
  showToast("Point de sauvegarde créé et vérifié par PRAGMA integrity_check + SHA-256 !");
  renderParametres(document.getElementById("app-view"));
}

function _readFileAsBase64(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      const result = reader.result || "";
      const commaIdx = result.indexOf(",");
      resolve(commaIdx >= 0 ? result.slice(commaIdx + 1) : result);
    };
    reader.onerror = () => reject(new Error("Impossible de lire ce fichier."));
    reader.readAsDataURL(file);
  });
}

async function importerFichierMigration() {
  const input = document.getElementById("migration-file-input");
  const file = input?.files?.[0];
  const resultZone = document.getElementById("migration-import-result");
  if (!file) return showToast("Choisissez d'abord un fichier .db ou .biolab_enc.", true);
  if (file.size > 60 * 1024 * 1024) return showToast("Ce fichier dépasse 60 Mo : vérifiez qu'il s'agit bien d'une sauvegarde BIOLAB_VISION.", true);
  try {
    if (resultZone) resultZone.innerHTML = `<span style="color:#9FB2D4;">Import et vérification en cours…</span>`;
    const contenu_base64 = await _readFileAsBase64(file);
    const res = await api("/api/nebula/backups/importer_fichier", {
      method: "POST",
      body: { filename: file.name, contenu_base64 },
    });
    if (resultZone) {
      resultZone.innerHTML = `
        <div class="pl-alert-card vert">✅ <div>
          <strong>Fichier importé et vérifié (${res.nb_eleves} élève(s), ${res.nb_notes} note(s)).</strong>
          <div style="margin-top:6px;"><button class="btn btn-sm btn-primary" onclick="restoreVerifiedBackupConfirm('${esc(res.filename)}')">♻️ Restaurer maintenant</button></div>
        </div></div>
      `;
    }
    showToast("Fichier importé avec succès. Vous pouvez maintenant le restaurer.");
  } catch (err) {
    if (resultZone) resultZone.innerHTML = `<div class="pl-alert-card rouge">❌ ${esc(err.message)}</div>`;
    showToast(err.message, true);
  }
}

async function activerChiffrementAutoSauvegardes() {
  const p1 = document.getElementById("bp-phrase1")?.value || "";
  const p2 = document.getElementById("bp-phrase2")?.value || "";
  if (p1.length < 8) return showToast("La phrase secrète doit comporter au moins 8 caractères.", true);
  if (p1 !== p2) return showToast("Les deux phrases saisies ne correspondent pas.", true);
  try {
    await api("/api/nebula/backups/phrase_auto", { method: "POST", body: { action: "definir", passphrase: p1 } });
    showToast("🔒 Chiffrement automatique activé : les prochaines sauvegardes seront chiffrées.");
    renderParametres(document.getElementById("app-view"));
  } catch (err) {
    showToast(err.message, true);
  }
}

async function desactiverChiffrementAutoSauvegardes() {
  if (!confirm("Désactiver le chiffrement automatique ?\n\nLes prochaines sauvegardes seront créées en clair. Les sauvegardes déjà chiffrées restent protégées et consultables tant que vous ne perdez pas cette phrase.")) return;
  try {
    await api("/api/nebula/backups/phrase_auto", { method: "POST", body: { action: "desactiver" } });
    showToast("🔓 Chiffrement automatique désactivé pour les prochaines sauvegardes.");
    renderParametres(document.getElementById("app-view"));
  } catch (err) {
    showToast(err.message, true);
  }
}

async function verifyLiveDatabaseNow() {
  const ver = await api("/api/nebula/backups/verifier", { method: "POST", body: { filename: "" } });
  const box = document.getElementById("integrity-report-banner");
  if (box) {
    box.style.display = "block";
    box.innerHTML = `
      <div class="rule-banner" style="border-left-color:#10B981;margin:0;">
        ✅ <strong>Contrôle d'intégrité réussi :</strong> <code>PRAGMA integrity_check = ${esc(ver.integrity)}</code> · Simulation de restauration en mémoire = <code>${esc(ver.restore_simulation)}</code> · ${ver.tables_count} tables (${ver.nb_eleves} élèves, ${ver.nb_notes} notes) · SHA-256 : <code>${esc(ver.sha256.slice(0, 24))}…</code>
      </div>
    `;
  }
}

async function openReadonlyArchiveModal(filename) {
  try {
    const data = await api(`/api/nebula/archives/consulter?filename=${encodeURIComponent(filename)}`);
    document.getElementById("form-modal-title").textContent = `👁️ Archive en Lecture Seule — Année ${data.annee_scolaire} (${data.filename})`;
    document.getElementById("form-modal-body").innerHTML = `
      <div class="rule-banner">
        🔒 <strong>Mode Lecture Seule Stricte (SQLite Read-Only) :</strong> Vous consultez cette archive sans aucun risque de modifier ses données.
        Recettes archivées : <strong>${fmtFCFA(data.finances.encaisse)}</strong> · Solde : <strong>${fmtFCFA(data.finances.solde)}</strong>.
      </div>
      <div class="table-wrap">
        <table class="data-table">
          <thead><tr><th>Classe</th><th>Cycle</th><th>Filles</th><th>Garçons</th><th>Total Élèves</th></tr></thead>
          <tbody>
            ${(data.classes || []).map((c) => `
              <tr>
                <td><strong>${esc(c.nom)}</strong></td>
                <td>${esc(c.cycle)}</td>
                <td>${c.filles || 0}</td>
                <td>${c.garcons || 0}</td>
                <td><strong>${c.nb_eleves || 0}</strong></td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      </div>
    `;
    document.getElementById("form-modal-footer").innerHTML = `<button class="btn btn-outline" onclick="closeFormModal()">Fermer la consultation</button>`;
    document.getElementById("form-modal").classList.add("open");
  } catch (err) {
    showToast(err.message, true);
  }
}

async function restoreVerifiedBackupConfirm(filename) {
  if (!confirm(`Restaurer la base depuis « ${filename} » ?\nUne sauvegarde de secours de l'état actuel sera créée automatiquement avant la restauration.`)) return;
  try {
    const res = await api("/api/nebula/backups/restaurer", { method: "POST", body: { filename } });
    await bootstrapApp();
    showToast(`Base restaurée avec succès depuis ${res.restored_from} !`);
    renderParametres(document.getElementById("app-view"));
  } catch (err) {
    showToast(err.message, true);
  }
}

async function toggleLanAccessPolicy(allowed) {
  await api("/api/parametres", { method: "POST", body: { reseau_local_autorise: allowed ? "1" : "0" } });
  await bootstrapApp();
  showToast(allowed
    ? "Réseau local autorisé (sous-réseaux privés uniquement). Redémarrez BIOLAB_VISION pour ouvrir l'écoute Wi-Fi."
    : "Mode Poste Isolé (127.0.0.1 uniquement) activé. Redémarrez BIOLAB_VISION pour fermer l'écoute réseau.");
}

async function revokeSingleSession(sid) {
  await api("/api/nebula/sessions/revoquer", { method: "POST", body: { session_id: sid } });
  showToast("Session révoquée.");
  renderParametres(document.getElementById("app-view"));
}

async function revokeOtherSessionsNow() {
  const res = await api("/api/nebula/sessions/revoquer", { method: "POST", body: { revoke_others_only: true } });
  showToast(`${res.revoked} autre(s) session(s) révoquée(s).`);
  renderParametres(document.getElementById("app-view"));
}
