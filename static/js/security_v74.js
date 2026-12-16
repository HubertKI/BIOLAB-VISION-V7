/* ==========================================================================
   BIOLAB NEBULA 7.0 — v7.4 Hardened : Sécurité & Confort (Priorités 1 à 3)
   - Assistant de Premier Lancement (création du Directeur, mot de passe >= 8)
   - Changement obligatoire du mot de passe à la première connexion
   - Activation locale d'un compte enseignant sur PC personnel (Pack École)
   - Pack École personnel par professeur (clé de signature individuelle)
   - Navigation clavier complète dans les grilles de notes (← ↑ → ↓ / Entrée)
   - Brouillon hors-ligne des notes (reprise après coupure) + renvoi en 1 clic
   - Alertes de sécurité Directeur, sauvegarde chiffrée pour clé USB
   - Tableau de complétude des notes par professeur
   Aucun jeton de session n'est manipulé en JavaScript (cookie HttpOnly).
   ========================================================================== */

(function () {
  "use strict";

  const MIN_PWD = 8;
  const SEC_HDR = { "X-Requested-With": "BIOLAB-NEBULA" };

  function h(s) {
    return String(s ?? "")
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#39;").replace(/`/g, "&#96;");
  }

  async function postJson(url, body) {
    const res = await fetch(url, {
      method: "POST",
      credentials: "same-origin",
      cache: "no-store",
      headers: { "Content-Type": "application/json", ...SEC_HDR },
      body: JSON.stringify(body || {}),
    });
    let data = {};
    try { data = await res.json(); } catch (_) {}
    if (!res.ok || data.ok === false) throw new Error(data.error || `Erreur ${res.status}`);
    return data;
  }

  // ------------------------------------------------------------------
  // Superposition plein écran réutilisable (au-dessus de l'écran de connexion)
  // ------------------------------------------------------------------
  function openSecOverlay(innerHtml) {
    closeSecOverlay();
    const ov = document.createElement("div");
    ov.id = "sec-v74-overlay";
    ov.className = "no-print";
    ov.style.cssText = "position:fixed;inset:0;z-index:6000;background:rgba(4,8,18,0.86);backdrop-filter:blur(10px);display:flex;align-items:center;justify-content:center;padding:18px;";
    ov.innerHTML = `<div style="width:100%;max-width:520px;background:#0D162A;border:1.5px solid rgba(34,211,238,0.38);border-radius:18px;box-shadow:0 30px 80px rgba(0,0,0,0.7);padding:24px 24px 20px;color:#EAF2FF;font-size:13.5px;line-height:1.5;">${innerHtml}</div>`;
    document.body.appendChild(ov);
    const first = ov.querySelector("input");
    if (first) setTimeout(() => first.focus(), 60);
    return ov;
  }
  function closeSecOverlay() {
    document.getElementById("sec-v74-overlay")?.remove();
  }
  const inputCss = "width:100%;padding:10px 12px;border-radius:10px;border:1px solid rgba(148,163,184,0.35);background:#080F20;color:#EAF2FF;font-size:13.5px;margin-top:4px;";
  const labelCss = "display:block;font-size:12px;color:#9FB2D4;margin-top:12px;font-weight:700;";
  const errBox = `<div id="sec-v74-err" style="display:none;margin-top:12px;background:rgba(239,68,68,0.18);color:#FCA5A5;border:1px solid rgba(248,113,113,0.45);padding:9px 12px;border-radius:9px;font-size:12.5px;font-weight:600;"></div>`;
  function showErr(msg) {
    const b = document.getElementById("sec-v74-err");
    if (b) { b.textContent = msg; b.style.display = "block"; }
  }

  function passwordStrengthHint(pwd) {
    let score = 0;
    if (pwd.length >= MIN_PWD) score++;
    if (pwd.length >= 12) score++;
    if (/[A-Z]/.test(pwd) && /[a-z]/.test(pwd)) score++;
    if (/\d/.test(pwd)) score++;
    if (/[^A-Za-z0-9]/.test(pwd)) score++;
    return ["Trop court", "Faible", "Moyen", "Bon", "Solide", "Excellent"][score];
  }
  window.secPwdMeter = function (inp, targetId) {
    const t = document.getElementById(targetId);
    if (t) t.textContent = inp.value ? `Robustesse : ${passwordStrengthHint(inp.value)}` : "";
  };

  // ------------------------------------------------------------------
  // 1. Écran de connexion : premier lancement / poste domicile
  // ------------------------------------------------------------------
  window.onBiolabPublicInfo = function (info) {
    const btnAct = document.getElementById("btn-activate-local");
    if (btnAct) btnAct.style.display = info.home_mode ? "inline-flex" : "none";
    if (info.setup_required) openFirstRunWizard(info);
  };

  function openFirstRunWizard(info) {
    openSecOverlay(`
      <div style="font-size:19px;font-weight:900;">🚀 Premier lancement de BIOLAB_VISION</div>
      <div style="color:#9FB2D4;font-size:12.5px;margin-top:4px;">Cette installation est vierge : aucun compte n'existe encore. Créez le compte du Directeur (administrateur principal).</div>
      <label style="${labelCss}">Nom de l'établissement</label>
      <input id="fr-etab" style="${inputCss}" value="${h(info.nom_etablissement || "")}" />
      <label style="${labelCss}">Année scolaire</label>
      <input id="fr-annee" style="${inputCss}" value="${h(info.annee_scolaire || "2026-2027")}" />
      <label style="${labelCss}">Nom complet du Directeur</label>
      <input id="fr-nom" style="${inputCss}" placeholder="Ex : M. OUÉDRAOGO Issa" />
      <label style="${labelCss}">Identifiant de connexion</label>
      <input id="fr-ident" style="${inputCss}" value="Directeur" autocomplete="username" />
      <label style="${labelCss}">Mot de passe (min. ${MIN_PWD} caractères)</label>
      <input id="fr-pwd" type="password" style="${inputCss}" autocomplete="new-password" oninput="secPwdMeter(this,'fr-meter')" />
      <div id="fr-meter" style="font-size:11.5px;color:#22D3EE;margin-top:4px;"></div>
      <label style="${labelCss}">Confirmation du mot de passe</label>
      <input id="fr-pwd2" type="password" style="${inputCss}" autocomplete="new-password" />
      <label style="display:flex;gap:8px;align-items:flex-start;margin-top:14px;font-size:12px;color:#9FB2D4;cursor:pointer;">
        <input type="checkbox" id="fr-demo" style="margin-top:3px;" />
        <span>Charger le <strong>jeu d'essai</strong> (élèves fictifs) pour une formation. Laisser décoché pour une mise en service réelle.</span>
      </label>
      ${errBox}
      <button class="btn btn-emerald" style="width:100%;justify-content:center;margin-top:16px;padding:11px;" onclick="submitFirstRunSetup()">✅ Créer le compte Directeur et démarrer</button>
      <div style="font-size:11px;color:#64748B;margin-top:10px;">Cette étape n'est possible que depuis le poste maître lui-même (127.0.0.1).</div>
    `);
  }

  window.submitFirstRunSetup = async function () {
    const pwd = document.getElementById("fr-pwd").value;
    if (pwd.length < MIN_PWD) return showErr(`Le mot de passe doit contenir au moins ${MIN_PWD} caractères.`);
    if (pwd !== document.getElementById("fr-pwd2").value) return showErr("Les deux mots de passe ne correspondent pas.");
    try {
      const data = await postJson("/api/auth/first_run_setup", {
        nom_etablissement: document.getElementById("fr-etab").value.trim(),
        annee_scolaire: document.getElementById("fr-annee").value.trim(),
        nom_complet: document.getElementById("fr-nom").value.trim() || "Le Directeur",
        identifiant: document.getElementById("fr-ident").value.trim() || "Directeur",
        password: pwd,
        charger_jeu_essai: document.getElementById("fr-demo").checked,
      });
      closeSecOverlay();
      await finishLoginFlow(data.user, data.landing_page || "dashboard");
      if (typeof showToast === "function") showToast("Établissement initialisé. Bienvenue, Directeur !");
    } catch (err) {
      showErr(err.message);
    }
  };

  async function finishLoginFlow(user, landing) {
    STATE.user = user;
    document.getElementById("login-overlay")?.classList.remove("open");
    await bootstrapApp();
    if (typeof runAutoPrinterDetection === "function") runAutoPrinterDetection(false);
    navigateTo(landing || getLandingPageForRole(user.role));
  }

  // ------------------------------------------------------------------
  // 2. Changement obligatoire du mot de passe
  // ------------------------------------------------------------------
  window.openForcedPasswordChange = function (landing) {
    if (document.getElementById("fpc-new")) return;
    window._fpcLanding = landing || window._fpcLanding || "";
    openSecOverlay(`
      <div style="font-size:18px;font-weight:900;">🔐 Changement de mot de passe obligatoire</div>
      <div style="color:#9FB2D4;font-size:12.5px;margin-top:4px;">
        Votre mot de passe actuel est provisoire ou trop court. Pour protéger les notes et les finances du collège,
        choisissez un mot de passe personnel d'au moins <strong>${MIN_PWD} caractères</strong> (une phrase courte est idéale).
      </div>
      <label style="${labelCss}">Mot de passe actuel</label>
      <input id="fpc-old" type="password" style="${inputCss}" autocomplete="current-password" />
      <label style="${labelCss}">Nouveau mot de passe</label>
      <input id="fpc-new" type="password" style="${inputCss}" autocomplete="new-password" oninput="secPwdMeter(this,'fpc-meter')" />
      <div id="fpc-meter" style="font-size:11.5px;color:#22D3EE;margin-top:4px;"></div>
      <label style="${labelCss}">Confirmation</label>
      <input id="fpc-new2" type="password" style="${inputCss}" autocomplete="new-password" />
      ${errBox}
      <div style="display:flex;gap:8px;margin-top:16px;">
        <button class="btn btn-outline" style="flex:1;justify-content:center;" onclick="cancelForcedPasswordChange()">Se déconnecter</button>
        <button class="btn btn-emerald" style="flex:2;justify-content:center;" onclick="submitForcedPasswordChange()">💾 Enregistrer et continuer</button>
      </div>
    `);
  };

  window.cancelForcedPasswordChange = async function () {
    closeSecOverlay();
    if (typeof logoutSession === "function") await logoutSession();
  };

  window.submitForcedPasswordChange = async function () {
    const oldP = document.getElementById("fpc-old").value;
    const newP = document.getElementById("fpc-new").value;
    if (newP.length < MIN_PWD) return showErr(`Le nouveau mot de passe doit contenir au moins ${MIN_PWD} caractères.`);
    if (newP !== document.getElementById("fpc-new2").value) return showErr("Les deux mots de passe ne correspondent pas.");
    try {
      await postJson("/api/auth/change_password", { ancien_mdp: oldP, nouveau_mdp: newP });
      closeSecOverlay();
      if (STATE.user) STATE.user.must_change_password = false;
      await bootstrapApp();
      if (typeof runAutoPrinterDetection === "function") runAutoPrinterDetection(false);
      navigateTo(window._fpcLanding || getLandingPageForRole(STATE.user?.role));
      if (typeof showToast === "function") showToast("Mot de passe personnel enregistré. Bienvenue !");
    } catch (err) {
      showErr(err.message);
    }
  };

  // ------------------------------------------------------------------
  // 3. Activation locale d'un compte enseignant (PC personnel)
  // ------------------------------------------------------------------
  window.openLocalAccountActivation = function () {
    openSecOverlay(`
      <div style="font-size:18px;font-weight:900;">🔐 Activer mon compte sur ce PC personnel</div>
      <div style="color:#9FB2D4;font-size:12.5px;margin-top:4px;">
        Le Pack École ne contient aucun mot de passe. Choisissez ici le mot de passe qui protégera BIOLAB_VISION sur cet ordinateur.
      </div>
      <label style="${labelCss}">Votre identifiant (tel que remis par la Direction)</label>
      <input id="act-ident" style="${inputCss}" autocomplete="username" />
      <label style="${labelCss}">Mot de passe local (min. ${MIN_PWD} caractères)</label>
      <input id="act-pwd" type="password" style="${inputCss}" autocomplete="new-password" oninput="secPwdMeter(this,'act-meter')" />
      <div id="act-meter" style="font-size:11.5px;color:#22D3EE;margin-top:4px;"></div>
      <label style="${labelCss}">Confirmation</label>
      <input id="act-pwd2" type="password" style="${inputCss}" autocomplete="new-password" />
      ${errBox}
      <div style="display:flex;gap:8px;margin-top:16px;">
        <button class="btn btn-outline" style="flex:1;justify-content:center;" onclick="document.getElementById('sec-v74-overlay')?.remove()">Annuler</button>
        <button class="btn btn-emerald" style="flex:2;justify-content:center;" onclick="submitLocalAccountActivation()">✅ Activer et ouvrir mes salles</button>
      </div>
    `);
  };

  window.submitLocalAccountActivation = async function () {
    const pwd = document.getElementById("act-pwd").value;
    if (pwd.length < MIN_PWD) return showErr(`Le mot de passe doit contenir au moins ${MIN_PWD} caractères.`);
    if (pwd !== document.getElementById("act-pwd2").value) return showErr("Les deux mots de passe ne correspondent pas.");
    try {
      const data = await postJson("/api/auth/activer_compte_local", {
        identifiant: document.getElementById("act-ident").value.trim(),
        password: pwd,
      });
      closeSecOverlay();
      await finishLoginFlow(data.user, data.landing_page || "espace_prof");
    } catch (err) {
      showErr(err.message);
    }
  };

  // ------------------------------------------------------------------
  // 4. Pack École personnel par professeur
  // ------------------------------------------------------------------
  window.openPerTeacherSchoolPackModal = async function () {
    let profs = STATE.enseignants || [];
    if (!profs.length) {
      try { profs = (await api("/api/enseignants")).enseignants || []; } catch (_) { profs = []; }
    }
    profs = profs.filter((p) => p.actif !== 0);
    document.getElementById("form-modal-title").textContent = "Pack École personnel (.biolab) — un fichier par professeur";
    document.getElementById("form-modal-body").innerHTML = `
      <div class="rule-banner" style="margin-bottom:12px;">
        🔐 <strong>Sécurité v7.4 :</strong> chaque Pack École contient la <strong>clé de signature personnelle</strong> d'un seul professeur
        et <strong>aucun mot de passe</strong>. Le travail renvoyé ne pourra concerner que ses propres classes et matières.
      </div>
      <div class="form-group">
        <label>Professeur destinataire *</label>
        <select id="pk-prof" class="input">
          ${profs.map((p) => `<option value="${Number(p.id)}">${h(p.nom_complet)} — ${h(p.matricule || "")}</option>`).join("")}
        </select>
      </div>
    `;
    document.getElementById("form-modal-footer").innerHTML = `
      <button class="btn btn-outline" onclick="closeFormModal()">Annuler</button>
      <button class="btn btn-emerald" onclick="downloadPerTeacherSchoolPack()">📦 Générer le Pack École</button>
    `;
    document.getElementById("form-modal").classList.add("open");
  };

  window.downloadPerTeacherSchoolPack = async function () {
    const id = Number(document.getElementById("pk-prof")?.value || 0);
    if (!id) return showToast("Choisissez un professeur.", true);
    const stamp = new Date().toISOString().slice(0, 10);
    await downloadProtectedFile(`/api/sync/export_pack_ecole?enseignant_id=${id}`, `Pack_Ecole_CEG_Diabo_${stamp}.biolab`);
    closeFormModal();
    showToast("Pack École personnel généré. Remettez-le uniquement à ce professeur (clé USB / WhatsApp).");
  };

  // ------------------------------------------------------------------
  // 5. Navigation clavier complète dans les grilles de notes
  // ------------------------------------------------------------------
  function isCellVisible(el) {
    if (el.offsetParent !== null) return true;
    // Repli (rendu sans mise en page) : vérifier les styles calculés de la cellule et de l'élément
    const cs = window.getComputedStyle(el);
    const td = el.closest("td");
    const tcs = td ? window.getComputedStyle(td) : null;
    return cs.display !== "none" && cs.visibility !== "hidden" && !(tcs && tcs.display === "none") && !el.closest("[hidden]");
  }
  document.addEventListener("keydown", (ev) => {
    const inp = ev.target;
    if (!(inp instanceof HTMLInputElement) || !inp.classList.contains("note-input")) return;
    if (ev.key !== "ArrowLeft" && ev.key !== "ArrowRight") return;
    const atStart = inp.selectionStart === 0 && inp.selectionEnd === 0;
    const atEnd = inp.selectionStart === inp.value.length;
    const allSel = inp.selectionStart === 0 && inp.selectionEnd === inp.value.length;
    if (ev.key === "ArrowLeft" && !(atStart || allSel)) return;
    if (ev.key === "ArrowRight" && !(atEnd || allSel)) return;
    const table = inp.closest("table");
    if (!table) return;
    const r = Number(inp.dataset.row);
    let c = Number(inp.dataset.col);
    const step = ev.key === "ArrowRight" ? 1 : -1;
    for (let k = 0; k < 4; k++) {
      c += step;
      const target = table.querySelector(`.note-input[data-row="${r}"][data-col="${c}"]`);
      if (!target) return;
      if (!target.disabled && isCellVisible(target)) {
        ev.preventDefault();
        target.focus();
        target.select();
        return;
      }
    }
  }, true);

  // ------------------------------------------------------------------
  // 6. Brouillon hors-ligne des notes (aucun jeton, uniquement les valeurs saisies)
  // ------------------------------------------------------------------
  function findSaveNotesButton() {
    // Recherche explicite (évite les sélecteurs d'attribut contenant « ( », mal gérés par certains moteurs)
    return [...document.querySelectorAll("button[onclick]")].find((b) => (b.getAttribute("onclick") || "").trim().startsWith("saveNotesGrille(")) || null;
  }
  function currentGridKey() {
    const btn = findSaveNotesButton();
    if (!btn || !STATE.user) return null;
    const m = btn.getAttribute("onclick").match(/saveNotesGrille\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\)/);
    if (!m) return null;
    return { key: `biolab_brouillon_notes:${STATE.user.id}:${m[1]}:${m[2]}:${m[3]}`, cid: +m[1], mid: +m[2], trim: +m[3] };
  }
  function readGridValues() {
    const out = {};
    document.querySelectorAll("#grille-notes-table tbody tr").forEach((tr) => {
      const id = tr.dataset.eleveId;
      if (!id) return;
      out[id] = [".inp-d1", ".inp-d2", ".inp-d3", ".inp-compo"].map((sel) => tr.querySelector(sel)?.value ?? "");
    });
    return out;
  }
  function draftKeyFromBody(body) {
    if (!STATE.user || !body) return null;
    return `biolab_brouillon_notes:${STATE.user.id}:${body.classe_id}:${body.matiere_id}:${body.trimestre}`;
  }

  let draftTimer = null;
  document.addEventListener("input", (ev) => {
    const inp = ev.target;
    if (!(inp instanceof HTMLInputElement) || !inp.classList.contains("note-input")) return;
    clearTimeout(draftTimer);
    draftTimer = setTimeout(() => {
      const g = currentGridKey();
      if (!g) return;
      try {
        localStorage.setItem(g.key, JSON.stringify({ saved_at: new Date().toISOString(), values: readGridValues() }));
      } catch (_) {}
    }, 400);
  }, true);

  function restoreDraftIntoGrid(draft) {
    document.querySelectorAll("#grille-notes-table tbody tr").forEach((tr) => {
      const vals = draft.values[tr.dataset.eleveId];
      if (!vals) return;
      [".inp-d1", ".inp-d2", ".inp-d3", ".inp-compo"].forEach((sel, i) => {
        const el = tr.querySelector(sel);
        if (el && !el.disabled) el.value = vals[i] ?? "";
      });
    });
    const anyInput = document.querySelector("#grille-notes-table .note-input");
    if (anyInput) anyInput.dispatchEvent(new Event("input", { bubbles: true }));
  }

  function checkDraftBanner() {
    const tableChk = document.getElementById("grille-notes-table");
    if (!tableChk || tableChk.dataset.draftChecked === "1") return;
    const g = currentGridKey();
    if (!g) return;
    tableChk.dataset.draftChecked = "1";
    if (document.getElementById("draft-v74-banner")) return;
    let draft = null;
    try { draft = JSON.parse(localStorage.getItem(g.key) || "null"); } catch (_) {}
    if (!draft || !draft.values) return;
    const now = readGridValues();
    const differs = Object.keys(draft.values).some((id) => JSON.stringify(draft.values[id]) !== JSON.stringify(now[id]));
    if (!differs) { try { localStorage.removeItem(g.key); } catch (_) {} return; }
    const table = document.getElementById("grille-notes-table");
    if (!table) return;
    const ban = document.createElement("div");
    ban.id = "draft-v74-banner";
    ban.className = "no-print";
    ban.style.cssText = "margin:0 0 10px;padding:10px 14px;border-radius:12px;background:rgba(245,158,11,0.14);border:1px solid rgba(245,158,11,0.5);color:#FCD34D;font-size:12.5px;display:flex;gap:10px;align-items:center;flex-wrap:wrap;";
    const when = new Date(draft.saved_at).toLocaleString("fr-FR");
    ban.innerHTML = `
      <span style="flex:1;">💾 <strong>Brouillon non synchronisé trouvé</strong> pour cette grille (saisi le ${h(when)}). Il n'a pas encore été enregistré sur le serveur.</span>
      <button class="btn btn-sm btn-emerald" id="draft-v74-sync">⚡ Restaurer et synchroniser</button>
      <button class="btn btn-sm btn-outline" id="draft-v74-view">Restaurer seulement</button>
      <button class="btn btn-sm btn-outline" id="draft-v74-drop">Ignorer</button>`;
    (table.closest(".table-wrap") || table).before(ban);
    ban.querySelector("#draft-v74-view").onclick = () => { restoreDraftIntoGrid(draft); ban.remove(); showToast("Brouillon restauré — pensez à enregistrer."); };
    ban.querySelector("#draft-v74-drop").onclick = () => { try { localStorage.removeItem(g.key); } catch (_) {} ban.remove(); };
    ban.querySelector("#draft-v74-sync").onclick = async () => {
      restoreDraftIntoGrid(draft);
      ban.remove();
      try { await saveNotesGrille(g.cid, g.mid, g.trim); } catch (err) { showToast(err.message, true); }
    };
  }

  // Effacer le brouillon uniquement quand le serveur a confirmé l'enregistrement
  const nativeFetch = window.fetch.bind(window);
  window.fetch = async function (input, init) {
    const url = typeof input === "string" ? input : (input && input.url) || "";
    const res = await nativeFetch(input, init);
    try {
      if (url.startsWith("/api/notes_grille") && init && init.method === "POST" && res.ok) {
        const body = JSON.parse(init.body || "{}");
        const k = draftKeyFromBody(body);
        if (k) localStorage.removeItem(k);
      }
    } catch (_) {}
    return res;
  };

  // ------------------------------------------------------------------
  // 7. Alertes de sécurité (Directeur) & sauvegarde chiffrée clé USB
  // ------------------------------------------------------------------
  async function refreshSecurityAlertsBanner() {
    document.getElementById("sec-alert-v74")?.remove();
    if (STATE.user?.role !== "DIRECTEUR") return;
    let alertes = [];
    try { alertes = (await api("/api/nebula/alertes_securite")).alertes || []; } catch (_) { return; }
    if (!alertes.length) return;
    const crit = alertes.filter((a) => a.niveau === "CRITIQUE").length;
    const bar = document.createElement("div");
    bar.id = "sec-alert-v74";
    bar.className = "no-print";
    bar.style.cssText = "position:fixed;left:50%;transform:translateX(-50%);bottom:18px;z-index:1200;max-width:92vw;background:rgba(127,29,29,0.94);border:1px solid rgba(248,113,113,0.6);color:#FEE2E2;padding:10px 14px;border-radius:12px;font-size:12.5px;box-shadow:0 14px 40px rgba(0,0,0,0.55);display:flex;gap:10px;align-items:center;";
    bar.innerHTML = `<span>🛡️ <strong>${alertes.length} alerte(s) de sécurité</strong>${crit ? ` dont ${crit} critique(s)` : ""} à examiner.</span>
      <button class="btn btn-sm btn-outline" onclick="openSecurityAlertsModal()">Voir</button>`;
    document.body.appendChild(bar);
  }
  window.refreshSecurityAlertsBanner = refreshSecurityAlertsBanner;

  window.openSecurityAlertsModal = async function () {
    const alertes = (await api("/api/nebula/alertes_securite")).alertes || [];
    document.getElementById("form-modal-title").textContent = "🛡️ Alertes de sécurité & d'intégrité";
    document.getElementById("form-modal-body").innerHTML = alertes.length ? `
      <div class="table-wrap"><table class="data-table">
        <thead><tr><th>Date</th><th>Niveau</th><th>Catégorie</th><th>Détail</th><th>IP</th><th></th></tr></thead>
        <tbody>${alertes.map((a) => `
          <tr>
            <td style="font-size:11.5px;">${h(a.horodatage)}</td>
            <td><span class="badge ${a.niveau === "CRITIQUE" ? "badge-red" : "badge-amber"}">${h(a.niveau)}</span></td>
            <td>${h(a.categorie)}</td>
            <td style="font-size:12px;">${h(a.message)}</td>
            <td style="font-size:11.5px;">${h(a.ip_source || "locale")}</td>
            <td><button class="btn btn-sm btn-outline" onclick="ackSecurityAlert(${Number(a.id)})">Acquitter</button></td>
          </tr>`).join("")}</tbody>
      </table></div>` : `<p style="padding:16px;color:#9FB2D4;">Aucune alerte active.</p>`;
    document.getElementById("form-modal-footer").innerHTML = `
      <button class="btn btn-outline" onclick="closeFormModal()">Fermer</button>
      ${alertes.length ? `<button class="btn btn-primary" onclick="ackSecurityAlert('ALL')">Tout acquitter</button>` : ""}`;
    document.getElementById("form-modal").classList.add("open");
  };

  window.ackSecurityAlert = async function (id) {
    await api("/api/nebula/alertes_securite/acquitter", { method: "POST", body: { id } });
    await refreshSecurityAlertsBanner();
    await window.openSecurityAlertsModal();
  };

  window.openEncryptedUsbBackupModal = function () {
    document.getElementById("form-modal-title").textContent = "🔒 Sauvegarde chiffrée pour clé USB";
    document.getElementById("form-modal-body").innerHTML = `
      <div class="rule-banner" style="margin-bottom:12px;">
        Le fichier <code>.biolab_enc</code> est chiffré et authentifié (PBKDF2-SHA256 200 000 itérations + HMAC-SHA256).
        Une clé USB perdue ne révèle ni notes, ni finances, ni données d'élèves. <strong>Sans la phrase secrète, aucune restauration n'est possible.</strong>
      </div>
      <div class="form-group"><label>Phrase secrète (min. 8 caractères)</label><input type="password" id="usb-pass" class="input" autocomplete="new-password" /></div>
      <div class="form-group"><label>Confirmation</label><input type="password" id="usb-pass2" class="input" autocomplete="new-password" /></div>`;
    document.getElementById("form-modal-footer").innerHTML = `
      <button class="btn btn-outline" onclick="closeFormModal()">Annuler</button>
      <button class="btn btn-emerald" onclick="submitEncryptedUsbBackup()">🔒 Chiffrer et télécharger</button>`;
    document.getElementById("form-modal").classList.add("open");
  };

  window.submitEncryptedUsbBackup = async function () {
    const p1 = document.getElementById("usb-pass").value;
    if (p1.length < 8) return showToast("La phrase secrète doit contenir au moins 8 caractères.", true);
    if (p1 !== document.getElementById("usb-pass2").value) return showToast("Les deux phrases ne correspondent pas.", true);
    try {
      const res = await api("/api/nebula/backups/chiffrer_usb", { method: "POST", body: { passphrase: p1 } });
      closeFormModal();
      await downloadProtectedFile(`/api/nebula/backups/telecharger_chiffree?filename=${encodeURIComponent(res.filename)}`, res.filename);
      showToast(`Sauvegarde chiffrée créée (${res.size_kb} Ko). Copiez-la sur la clé USB.`);
    } catch (err) {
      showToast(err.message, true);
    }
  };

  // ------------------------------------------------------------------
  // 8. Tableau de complétude des notes par professeur (Contrôle pédagogique)
  // ------------------------------------------------------------------
  function injectTeacherCompletenessCard(container, rep) {
    if (!container || !rep || !Array.isArray(rep.completude_professeurs) || container.querySelector("#completude-prof-v74")) return;
    const rows = rep.completude_professeurs.slice().sort((a, b) => a.pct_complet - b.pct_complet);
    const card = document.createElement("div");
    card.className = "card";
    card.id = "completude-prof-v74";
    card.style.marginTop = "18px";
    card.innerHTML = `
      <div class="card-header"><div>
        <div class="card-title">👩‍🏫 Complétude des notes par professeur (tout l'établissement — T${Number(rep.trimestre)})</div>
        <div class="card-subtitle">Classement du moins avancé au plus avancé : relancez en priorité les premières lignes</div>
      </div></div>
      <div class="card-body"><div class="table-wrap"><table class="data-table">
        <thead><tr><th>Professeur</th><th>Spécialité</th><th>Classes × matières</th><th>Notes complètes</th><th>Avancement</th></tr></thead>
        <tbody>${rows.map((p) => {
          const col = p.pct_complet >= 100 ? "#10B981" : p.pct_complet >= 60 ? "#F59E0B" : "#EF4444";
          return `<tr>
            <td><strong>${h(p.nom_complet)}</strong> <span style="font-size:11px;opacity:.7;">${h(p.matricule)}</span></td>
            <td>${h(p.specialite || "—")}</td>
            <td>${Number(p.nb_attributions)}</td>
            <td>${Number(p.notes_completes)} / ${Number(p.notes_attendues)}</td>
            <td style="min-width:150px;"><div style="height:8px;background:rgba(148,163,184,.18);border-radius:99px;overflow:hidden;">
              <div style="width:${Math.min(100, Number(p.pct_complet))}%;height:100%;background:${col};"></div></div>
              <span style="font-size:11.5px;font-weight:800;color:${col};">${Number(p.pct_complet)} %</span></td>
          </tr>`;
        }).join("") || `<tr><td colspan="5" style="text-align:center;padding:14px;">Aucune attribution de professeur.</td></tr>`}</tbody>
      </table></div></div>`;
    container.appendChild(card);
  }

  // ------------------------------------------------------------------
  // Branchements après chargement des autres scripts
  // ------------------------------------------------------------------
  window.addEventListener("DOMContentLoaded", () => {
    if (typeof window.renderPedagogicalControlTab === "function") {
      const orig = window.renderPedagogicalControlTab;
      window.renderPedagogicalControlTab = async function (container, classeId, trimestre) {
        await orig(container, classeId, trimestre);
        try {
          const rep = await api(`/api/nebula/controle_pedagogique?classe_id=${classeId}&trimestre=${trimestre}`);
          injectTeacherCompletenessCard(container, rep);
        } catch (_) {}
      };
    }
    if (typeof window.bootstrapApp === "function") {
      const origBoot = window.bootstrapApp;
      window.bootstrapApp = async function (...args) {
        const r = await origBoot.apply(this, args);
        if (!STATE.user?.must_change_password) refreshSecurityAlertsBanner();
        return r;
      };
    }
    // Détection des grilles de notes rendues dynamiquement (brouillon) & bouton de sauvegarde chiffrée
    const mo = new MutationObserver(() => {
      if (document.getElementById("grille-notes-table")) checkDraftBanner();
      const dlBtn = [...document.querySelectorAll("button[onclick]")].find((b) => (b.getAttribute("onclick") || "").startsWith("downloadProtectedFile('/api/backup/ceg_diabo.db'"));
      if (dlBtn && !document.getElementById("btn-usb-enc-v74")) {
        const b = document.createElement("button");
        b.id = "btn-usb-enc-v74";
        b.className = "btn btn-emerald";
        b.textContent = "🔒 Sauvegarde chiffrée (clé USB)";
        b.onclick = () => window.openEncryptedUsbBackupModal();
        dlBtn.after(b);
      }
    });
    mo.observe(document.body, { childList: true, subtree: true });
  });
})();
