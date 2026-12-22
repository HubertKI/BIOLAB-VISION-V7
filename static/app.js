/* ==========================================================================
   APPLICATION FRONTEND SPA — COLLÈGE D'ENSEIGNEMENT GÉNÉRAL DE DIABO
   100 % autonome hors-ligne — Version v3 (Modèle Bulletin & Fiches Diabo)
   ========================================================================== */

const STATE = {
  page: "dashboard",
  user: null,
  token: "", // v7.4 : la session vit uniquement dans le cookie HttpOnly « ceg_session » (jamais dans localStorage)
  loginMode: "standard", // 'standard' | 'code_prof'
  parametres: {},
  classes: [],
  matieres: [],
  enseignants: [],
  eleves: [],
  selectedClasseId: null,
  selectedMatiereId: null,
  selectedProfId: null,
  profSubtab: "profs", // 'profs' | 'repartition' | 'edt'
  espaceProfSubtab: "saisie", // 'saisie' | 'fiche' | 'edt'
  ficheMatiereId: 0,
  notesSubtab: "saisie",
  classesSubtab: "classes",
  documentsSubtab: "generate",
  caisseSubtab: "encaissement",
  paramSubtab: "timbre",
  printersInfo: { auto_detected: false, printers: [], selectedPrinter: "" },
  modeFormation: false,
};

// -------------------- UTILITAIRES --------------------
function fmtDateNaissance(isoStr) {
  if (!isoStr) return "—";
  const s = String(isoStr).trim();
  if (s.length >= 10 && s[4] === "-" && s[7] === "-") {
    return `${s.slice(8, 10)}/${s.slice(5, 7)}/${s.slice(0, 4)}`;
  }
  return s;
}

function fmtFCFA(n) {
  const v = Math.round(Number(n || 0));
  return v.toString().replace(/\B(?=(\d{3})+(?!\d))/g, " ") + " FCFA";
}

function fmtNote(n) {
  if (n === null || n === undefined || n === "" || Number.isNaN(Number(n))) return "—";
  return Number(n).toFixed(2).replace(".", ",");
}

function roundSchool(val) {
  // v7.7 : arrondi décimal exact (8,575 -> 8,58). Le produit flottant 8.575*100 vaut 857.4999… :
  // on le normalise d'abord à 6 décimales avant l'arrondi « demi au-dessus ».
  if (val === null || val === undefined || val === "" || Number.isNaN(Number(val))) return null;
  const n = Number(val);
  const scaled = Number((Math.abs(n) * 100).toFixed(6));
  const r = Math.floor(scaled + 0.5) / 100;
  return n < 0 ? -r : r;
}

function esc(s) {
  // v7.4 : échappement complet, y compris ' et ` (sûr dans les attributs et gestionnaires inline)
  return String(s ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;")
    .replace(/`/g, "&#96;");
}

function showToast(msg, isError = false) {
  const box = document.getElementById("toast") || document.getElementById("toast-box");
  if (!box) return;
  box.textContent = msg;
  box.style.background = isError ? "#dc2626" : "linear-gradient(135deg, #0f2342, #0d9488)";
  box.classList.add("show");
  box.style.display = "block";
  clearTimeout(window._toastTimer);
  window._toastTimer = setTimeout(() => {
    box.classList.remove("show");
    box.style.display = "none";
  }, 3400);
}

async function api(url, options = {}) {
  const headers = { ...(options.headers || {}), "X-Requested-With": "BIOLAB-NEBULA" };
  const opts = { cache: "no-store", credentials: "same-origin", ...options, headers };
  if (opts.body && typeof opts.body === "object") {
    opts.headers["Content-Type"] = "application/json";
    opts.body = JSON.stringify(opts.body);
  }
  const res = await fetch(url, opts);
  const data = await res.json();
  if (res.status === 401 && data.auth_required) {
    STATE.user = null;
    await openLoginScreen();
    throw new Error("Veuillez vous connecter.");
  }
  if (res.status === 403 && data.must_change_password && typeof openForcedPasswordChange === "function") {
    openForcedPasswordChange();
    throw new Error(data.error || "Changement de mot de passe requis.");
  }
  if (!res.ok || data.ok === false) {
    throw new Error(data.error || "Erreur serveur");
  }
  return data;
}

// -------------------- CONNEXION & DROITS PAR PROFIL --------------------
async function downloadProtectedFile(path, fallbackName) {
  const headers = { "X-Requested-With": "BIOLAB-NEBULA" };
  const resp = await fetch(path, { headers, credentials: "same-origin" });
  if (!resp.ok) {
    let msgDl = "Erreur lors du téléchargement du fichier.";
    try { const j = await resp.json(); if (j && j.error) msgDl = j.error; } catch (_) {}
    showToast(msgDl, true);
    return;
  }
  let dlName = fallbackName;
  const cd = resp.headers.get("Content-Disposition") || "";
  const m = cd.match(/filename="([^"]+)"/);
  if (m && m[1]) dlName = m[1];
  const blob = await resp.blob();
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = dlName;
  document.body.appendChild(a);
  a.click();
  setTimeout(() => {
    URL.revokeObjectURL(a.href);
    a.remove();
  }, 1500);
}

function dismissSplashNow() {
  const sp = document.getElementById("biolab-splash");
  if (sp && !sp.classList.contains("hidden")) {
    sp.classList.add("hidden");
  }
}

function replayBiolabSplash() {
  const sp = document.getElementById("biolab-splash");
  if (!sp) return;
  const bar = sp.querySelector(".splash-loader-bar");
  if (bar) {
    bar.style.animation = "none";
    void bar.offsetWidth;
    bar.style.animation = "energySweepFill 2.8s cubic-bezier(0.22, 1, 0.36, 1) forwards";
  }
  sp.classList.remove("hidden");
  setTimeout(dismissSplashNow, 3000);
}

function switchLoginTab(mode) {
  STATE.loginMode = mode;
  document.getElementById("tab-login-standard")?.classList.toggle("active", mode === "standard");
  document.getElementById("tab-login-prof")?.classList.toggle("active", mode === "code_prof");
  document.getElementById("tab-login-standard")?.setAttribute("aria-selected", String(mode === "standard"));
  document.getElementById("tab-login-prof")?.setAttribute("aria-selected", String(mode === "code_prof"));
  const pStd = document.getElementById("login-pane-standard");
  const pProf = document.getElementById("login-pane-prof");
  if (pStd) pStd.style.display = mode === "standard" ? "block" : "none";
  if (pProf) pProf.style.display = mode === "code_prof" ? "block" : "none";
  const errBox = document.getElementById("login-error");
  if (errBox) errBox.style.display = "none";
  if (mode === "code_prof") {
    setTimeout(() => document.getElementById("prof-code-input")?.focus(), 80);
  } else {
    setTimeout(() => document.getElementById("login-identifiant")?.focus(), 80);
  }
}

function getLandingPageForRole(role) {
  if (role === "DIRECTEUR") return "dashboard";
  if (role === "CENSEUR") return "eleves";
  if (role === "INTENDANT") return "caisse";
  if (role === "PROFESSEUR") return "espace_prof";
  return "dashboard";
}

async function openLoginScreen(defaultMode = "standard") {
  const overlay = document.getElementById("login-overlay");
  overlay.classList.add("open");
  document.getElementById("user-session-box").style.display = "none";
  switchLoginTab(defaultMode);

  try {
    const res = await fetch("/api/auth/public_profiles", { cache: "no-store" });
    const info = await res.json();
    if (info.ok) {
      document.getElementById("login-school-name").textContent = info.nom_etablissement;
      document.getElementById("login-annee").textContent = `DPEPS du Gourma · Région de l'Est · Année ${info.annee_scolaire}`;

      if (typeof onBiolabPublicInfo === "function") onBiolabPublicInfo(info);

      // Bouton discret d'aide essais (uniquement si autorisé par le Directeur)
      const hintBtn = document.getElementById("btn-login-demo-hint");
      const hintBox = document.getElementById("login-demo-hint-box");
      if (hintBox) hintBox.style.display = "none";
      if (hintBtn) hintBtn.style.display = info.afficher_aide_connexion ? "inline-flex" : "none";

      // Datalist d'aide à la saisie du nom d'utilisateur
      const dl = document.getElementById("datalist-noms-utilisateurs");
      if (dl) {
        dl.innerHTML = (info.profiles || []).map((p) => `<option value="${esc(p.identifiant)}">${esc(p.nom_complet)} (${esc(p.role)})</option>`).join("");
      }

      // Liste des professeurs dans le Volet Professeur Codé
      const selProf = document.getElementById("prof-select-nom");
      if (selProf) {
        const profs = (info.profiles || []).filter((p) => p.role === "PROFESSEUR");
        selProf.innerHTML = `<option value="">— Détection directe par mon Code personnel —</option>` +
          profs.map((p) => `<option value="${esc(p.identifiant)}">${esc(p.nom_complet)}</option>`).join("");
      }
    }
  } catch (_) {}
}

async function openCodedProfPortal() {
  try {
    if (STATE.user) await api("/api/auth/logout", { method: "POST", body: {} });
  } catch (_) {}
  STATE.user = null;
  await openLoginScreen("code_prof");
}

async function submitLogin(modeOverride) {
  const mode = modeOverride || STATE.loginMode || "standard";
  const errBox = document.getElementById("login-error");
  errBox.style.display = "none";

  let identifiant = "";
  let password = "";
  if (mode === "code_prof") {
    identifiant = (document.getElementById("prof-select-nom")?.value || "").trim();
    password = (document.getElementById("prof-code-input")?.value || "").trim();
    if (!password) {
      errBox.textContent = "Veuillez saisir votre Code personnel de professeur.";
      errBox.style.display = "block";
      return;
    }
  } else {
    identifiant = (document.getElementById("login-identifiant")?.value || "").trim();
    password = (document.getElementById("login-password")?.value || "").trim();
    if (!identifiant || !password) {
      errBox.textContent = "Veuillez saisir votre Nom d'utilisateur et votre mot de passe.";
      errBox.style.display = "block";
      return;
    }
  }

  try {
    const res = await fetch("/api/auth/login", {
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json", "X-Requested-With": "BIOLAB-NEBULA" },
      body: JSON.stringify({ mode, identifiant, password }),
    });
    const data = await res.json();
    if (!res.ok || !data.ok) {
      errBox.textContent = data.error || "Échec de connexion.";
      errBox.style.display = "block";
      return;
    }
    STATE.user = data.user;
    STATE.selectedClasseId = null;
    STATE.selectedMatiereId = null;

    if (document.getElementById("login-password")) document.getElementById("login-password").value = "";
    if (document.getElementById("prof-code-input")) document.getElementById("prof-code-input").value = "";
    document.getElementById("login-overlay").classList.remove("open");

    if (data.must_change_password && typeof openForcedPasswordChange === "function") {
      // Première connexion / mot de passe trop court : changement obligatoire avant tout accès aux données
      openForcedPasswordChange(data.landing_page || getLandingPageForRole(data.user.role));
      return;
    }

    await bootstrapApp();
    runAutoPrinterDetection(false);
    showToast(`Bienvenue dans BIOLAB_VISION, ${data.user.nom_complet} !`);
    navigateTo(data.landing_page || getLandingPageForRole(data.user.role));
  } catch (err) {
    errBox.textContent = err.message;
    errBox.style.display = "block";
  }
}

async function logoutSession() {
  try {
    await api("/api/auth/logout", { method: "POST", body: {} });
  } catch (_) {}
  STATE.user = null;
  await openLoginScreen("standard");
}

function applyRoleVisibility() {
  const role = STATE.user?.role || "DIRECTEUR";
  const box = document.getElementById("user-session-box");
  if (STATE.user) {
    box.style.display = "inline-flex";
    const roleTag = { DIRECTEUR: "Admin Principal", CENSEUR: "Censorat", INTENDANT: "Trésorerie", PROFESSEUR: "Professeur" }[role] || role;
    document.getElementById("user-session-label").textContent = `👤 ${STATE.user.nom_complet} (${roleTag})`;
  } else {
    box.style.display = "none";
  }

  document.querySelectorAll("#main-nav .nav-item").forEach((li) => {
    const allowed = (li.dataset.roles || "DIRECTEUR").split(",");
    li.style.display = allowed.includes(role) ? "" : "none";
  });

  // Libellé adapté pour l'Intendant sur l'onglet élèves
  const lblEleves = document.getElementById("nav-label-eleves");
  if (lblEleves) {
    lblEleves.textContent = role === "INTENDANT" ? "Élèves (À jour / Impayés)" : "Élèves & Scolarité";
  }

  // Boutons rapides de la barre supérieure selon le rôle strict
  const btnEnc = document.getElementById("top-btn-encaisser");
  const btnInsc = document.getElementById("top-btn-inscription");
  const btnListes = document.getElementById("top-btn-listes");
  const gSearch = document.getElementById("global-search-container");

  if (btnEnc) btnEnc.style.display = (role === "DIRECTEUR" || role === "INTENDANT") ? "" : "none";
  if (btnInsc) btnInsc.style.display = (role === "DIRECTEUR" || role === "CENSEUR") ? "" : "none";
  if (btnListes) btnListes.style.display = (role === "DIRECTEUR" || role === "CENSEUR") ? "" : "none";
  if (gSearch) gSearch.style.display = "";
  const btnArchDoc = document.getElementById("btn-archive-print-doc");
  if (btnArchDoc) btnArchDoc.style.display = (role === "DIRECTEUR" || role === "CENSEUR") ? "" : "none";

  // Dock utilisateur permanent de la barre latérale NEBULA 7.0
  const sbName = document.getElementById("sb-user-name");
  const sbRole = document.getElementById("sb-user-role");
  const sbAv = document.getElementById("sb-user-avatar");
  if (STATE.user) {
    if (sbName) sbName.textContent = STATE.user.nom_complet || STATE.user.identifiant;
    if (sbRole) {
      const rMap = { DIRECTEUR: "Administrateur Principal", CENSEUR: "Censorat & Scolarité", INTENDANT: "Trésorerie & Caisse", PROFESSEUR: "Volet Professeur Codé" };
      sbRole.textContent = rMap[role] || role;
    }
    if (sbAv) sbAv.textContent = String(STATE.user.nom_complet || "U").replace(/^(M\.|Mme|Mlle)\s*/i, "").trim().charAt(0).toUpperCase() || "U";
  }

  if (typeof renderNebulaSidebarMenu === "function") renderNebulaSidebarMenu();
  if (typeof refreshNebulaBadges === "function") refreshNebulaBadges();
}

function openChangeOwnPasswordModal() {
  document.getElementById("form-modal-title").textContent = `Modifier mon mot de passe — ${STATE.user?.nom_complet || ""}`;
  document.getElementById("form-modal-body").innerHTML = `
    <div class="form-grid">
      <div class="form-group">
        <label>Mot de passe / Code actuel *</label>
        <input type="password" id="cp-old" class="input" placeholder="••••" />
      </div>
      <div class="form-group">
        <label>Nouveau mot de passe (min. 8 caractères) *</label>
        <input type="password" id="cp-new" class="input" placeholder="Nouveau code..." />
      </div>
    </div>
  `;
  document.getElementById("form-modal-footer").innerHTML = `
    <button class="btn btn-outline" onclick="closeFormModal()">Annuler</button>
    <button class="btn btn-primary" onclick="submitChangeOwnPassword()">🔑 Enregistrer mon nouveau code</button>
  `;
  document.getElementById("form-modal").classList.add("open");
}

async function submitChangeOwnPassword() {
  const ancien_mdp = document.getElementById("cp-old").value.trim();
  const nouveau_mdp = document.getElementById("cp-new").value.trim();
  try {
    await api("/api/auth/change_password", { method: "POST", body: { ancien_mdp, nouveau_mdp } });
    closeFormModal();
    showToast("Votre mot de passe personnel a été mis à jour !");
  } catch (err) {
    showToast(err.message, true);
  }
}

function dateFr(isoStr) {
  if (!isoStr) {
    return new Date().toLocaleDateString("fr-FR", { day: "2-digit", month: "long", year: "numeric" });
  }
  const d = new Date(isoStr);
  if (Number.isNaN(d.getTime())) return isoStr;
  return d.toLocaleDateString("fr-FR", { day: "2-digit", month: "long", year: "numeric" });
}

// -------------------- DÉTECTION AUTOMATIQUE & RECHERCHE D'IMPRIMANTES --------------------
async function runAutoPrinterDetection(expandIfNone = false) {
  const statusEl = document.getElementById("smart-printer-status");
  const selectEl = document.getElementById("smart-printer-select");
  const searchBox = document.getElementById("smart-printer-search-box");
  const topLbl = document.getElementById("top-printer-label");

  if (statusEl) statusEl.innerHTML = "🔄 Détection automatique des imprimantes connectées…";
  try {
    const res = await api("/api/imprimantes/detecter");
    STATE.printersInfo = res;
    applyPrinterDetectionUI(res, expandIfNone);
  } catch (_) {
    if (statusEl) statusEl.innerHTML = "⚠️ Détection automatique indisponible — utilisez la recherche manuelle ou le dialogue système.";
    if (selectEl) selectEl.style.display = "none";
    if (searchBox && expandIfNone) searchBox.style.display = "block";
    if (topLbl) topLbl.textContent = "Imprimantes";
  }
}

function applyPrinterDetectionUI(res, expandIfNone = false) {
  const statusEl = document.getElementById("smart-printer-status");
  const selectEl = document.getElementById("smart-printer-select");
  const searchBox = document.getElementById("smart-printer-search-box");
  const topLbl = document.getElementById("top-printer-label");

  const list = res.printers || [];
  if (list.length > 0) {
    const defName = res.default_printer || list[0].name;
    STATE.printersInfo.selectedPrinter = defName;
    if (statusEl) {
      statusEl.innerHTML = `<span style="color:#047857;">✅ ${list.length} imprimante(s) détectée(s) automatiquement :</span> <strong>${esc(defName)}</strong>`;
    }
    if (selectEl) {
      selectEl.style.display = "inline-block";
      selectEl.innerHTML = list.map((p) =>
        `<option value="${esc(p.name)}" ${p.name === defName ? "selected" : ""}>🖨️ ${esc(p.name)} (${p.online ? "Prête" : "Hors-ligne"} · ${esc(p.port)})</option>`
      ).join("");
      selectEl.onchange = () => {
        STATE.printersInfo.selectedPrinter = selectEl.value;
        if (statusEl) statusEl.innerHTML = `<span style="color:#047857;">✅ Imprimante sélectionnée :</span> <strong>${esc(selectEl.value)}</strong>`;
      };
    }
    if (topLbl) topLbl.textContent = `${list.length} Imprimante(s)`;
    if (searchBox && !expandIfNone) searchBox.style.display = "none";
  } else {
    if (statusEl) {
      statusEl.innerHTML = `<span style="color:#b45309;">⚠️ Aucune imprimante physique détectée automatiquement sur ce poste</span> — lancez une recherche USB/IP ci-dessous ou imprimez en PDF.`;
    }
    if (selectEl) selectEl.style.display = "none";
    if (searchBox) searchBox.style.display = "block";
    if (topLbl) topLbl.textContent = "Rechercher imprimante";
  }
}

function togglePrinterSearchPanel() {
  const box = document.getElementById("smart-printer-search-box");
  if (box) box.style.display = box.style.display === "none" ? "block" : "none";
}

async function executeManualPrinterSearch() {
  const q = (document.getElementById("printer-search-query")?.value || "").trim();
  const statusEl = document.getElementById("smart-printer-status");
  if (statusEl) statusEl.innerHTML = `📡 Recherche d'imprimantes en cours ${q ? `pour « ${esc(q)} »` : "(USB & Spooler système)"}…`;
  try {
    const res = await api("/api/imprimantes/rechercher", { method: "POST", body: { query: q } });
    STATE.printersInfo = res;
    applyPrinterDetectionUI(res, true);
    if (res.printers?.length) {
      showToast(`${res.printers.length} imprimante(s) trouvée(s) !`);
    } else {
      showToast("Aucune imprimante répondant à cette recherche. Vérifiez le câble USB ou l'adresse IP.", true);
    }
  } catch (err) {
    showToast(err.message, true);
  }
}

async function openOsPrinterSettings() {
  try {
    const res = await api("/api/imprimantes/ouvrir_os", { method: "POST", body: {} });
    if (res.opened) showToast("Paramètres d'imprimantes Windows ouverts !");
    else showToast(res.message || "Utilisez la boîte de dialogue d'impression du navigateur.");
  } catch (err) {
    showToast("Utilisez la boîte de dialogue d'impression du navigateur.");
  }
}

async function openPrinterManagerModal() {
  document.getElementById("print-modal-title").textContent = "Gestionnaire d'Imprimantes BIOLAB_VISION (Détection Auto & Recherche)";
  await runAutoPrinterDetection(true);
  const list = STATE.printersInfo.printers || [];
  document.getElementById("print-modal-body").innerHTML = `
    <div class="card" style="max-width:760px;margin:0 auto;">
      <div class="card-header">
        <div>
          <div class="card-title">🖨️ État des Imprimantes Détectées</div>
          <div class="card-subtitle">Détection automatique USB / Wi-Fi / Réseau local (ports 9100 JetDirect & 631 IPP)</div>
        </div>
      </div>
      <div class="card-body">
        ${list.length ? `
          <div class="table-wrap">
            <table class="data-table">
              <thead><tr><th>Imprimante</th><th>Port / Connexion</th><th>Type</th><th>État</th></tr></thead>
              <tbody>
                ${list.map((p) => `
                  <tr>
                    <td><strong>${esc(p.name)}</strong> ${p.default ? `<span class="badge badge-blue">Par défaut</span>` : ""}</td>
                    <td><code>${esc(p.port)}</code></td>
                    <td>${esc(p.type)}</td>
                    <td><span class="badge ${p.online ? 'badge-green' : 'badge-amber'}">${p.online ? "Prête" : "Hors-ligne"}</span></td>
                  </tr>
                `).join("")}
              </tbody>
            </table>
          </div>
        ` : `
          <div class="rule-banner">
            <strong>Aucune imprimante physique n'a encore répondu automatiquement sur ce poste.</strong><br/>
            • Sur l'ordinateur Windows du CEG de Diabo : branchez l'imprimante USB ou connectez-la au Wi-Fi puis cliquez sur <strong>« 🔄 Actualiser »</strong> en haut.<br/>
            • Pour une imprimante réseau : saisissez son adresse IP (ex. <code>192.168.1.50</code>) ou le sous-réseau (<code>192.168.1</code>) dans la barre de recherche ci-dessus et cliquez sur <strong>« 📡 Lancer la recherche réseau / USB »</strong>.
          </div>
        `}
      </div>
    </div>
  `;
  document.getElementById("print-modal").classList.add("open");
}

function openPrintPreviewModal(title, htmlContent) {
  document.getElementById("print-modal-title").textContent = title;
  document.getElementById("print-modal-body").innerHTML = htmlContent;
  document.getElementById("print-modal").classList.add("open");
  runAutoPrinterDetection(false);
}

// Impression directe fiable avec détection préalable de l'imprimante
async function triggerOfficialPrint() {
  if (!STATE.printersInfo?.printers?.length) {
    await runAutoPrinterDetection(true);
  }
  window.print();
}

function openAndPrintImmediately(title, htmlContent) {
  document.getElementById("print-modal-title").textContent = title;
  document.getElementById("print-modal-body").innerHTML = htmlContent;
  document.getElementById("print-modal").classList.add("open");
  runAutoPrinterDetection(false).finally(() => {
    setTimeout(() => {
      window.print();
    }, 220);
  });
}

function renderQrSvg(codeText, size = 64) {
  let hash = 2166136261;
  const str = String(codeText || "CEG-DIABO");
  for (let i = 0; i < str.length; i++) {
    hash ^= str.charCodeAt(i);
    hash = Math.imul(hash, 16777619);
  }
  const n = 13;
  const cell = size / n;
  let rects = "";
  const isFinder = (r, c) =>
    (r < 4 && c < 4) || (r < 4 && c >= n - 4) || (r >= n - 4 && c < 4);

  const drawFinder = (r0, c0) => {
    rects += `<rect x="${c0 * cell}" y="${r0 * cell}" width="${3 * cell}" height="${3 * cell}" fill="#000"/>`;
    rects += `<rect x="${(c0 + 0.5) * cell}" y="${(r0 + 0.5) * cell}" width="${2 * cell}" height="${2 * cell}" fill="#fff"/>`;
    rects += `<rect x="${(c0 + 1) * cell}" y="${(r0 + 1) * cell}" width="${1 * cell}" height="${1 * cell}" fill="#000"/>`;
  };
  drawFinder(0, 0);
  drawFinder(0, n - 3);
  drawFinder(n - 3, 0);

  let seed = Math.abs(hash) || 1234567;
  for (let r = 0; r < n; r++) {
    for (let c = 0; c < n; c++) {
      if (isFinder(r, c)) continue;
      seed = (seed * 1103515245 + 12345) & 0x7fffffff;
      if ((seed >> 10) % 2 === 0) {
        rects += `<rect x="${(c * cell).toFixed(1)}" y="${(r * cell).toFixed(1)}" width="${(cell + 0.2).toFixed(1)}" height="${(cell + 0.2).toFixed(1)}" fill="#000"/>`;
      }
    }
  }
  return `<svg width="${size}" height="${size}" viewBox="0 0 ${size} ${size}" xmlns="http://www.w3.org/2000/svg" style="border:1px solid #cbd5e1;padding:3px;background:#fff;">${rects}</svg>`;
}

// Timbre officiel du CEG de Diabo :
// Sur le Bulletin de notes, showTopDate = false (car "Diabo, le ..." se place en bas où le Directeur signe !)
function renderOfficialHeaderHtml(opts = {}) {
  const showTopDate = opts.showTopDate !== undefined ? opts.showTopDate : false;
  const customDateLabel = opts.customDateLabel || null;
  const p = STATE.parametres;
  const ville = p.ville || "Diabo";
  const dtStr = customDateLabel || `${esc(ville)}, le ${dateFr()}`;
  return `
    <div class="official-stamp-row">
      <div class="stamp-left">
        <div style="font-weight:bold;">${esc(p.timbre_ligne1 || "MINISTÈRE DE L'ENSEIGNEMENT SECONDAIRE ET DE LA FORMATION PROFESSIONNELLE ET TECHNIQUE")}</div>
        <div>******************</div>
        <div style="font-weight:bold;">${esc(p.timbre_region || "RÉGION DE L'EST")}</div>
        <div>******************</div>
        <div style="font-weight:bold;">${esc(p.timbre_direction_regionale || "DIRECTION RÉGIONALE DE L'ENSEIGNEMENT SECONDAIRE ET DE LA FORMATION PROFESSIONNELLE ET TECHNIQUE")}</div>
        <div>******************</div>
        <div style="font-weight:bold;">${esc(p.timbre_direction_provinciale || "DIRECTION PROVINCIALE DU GOURMA")}</div>
        <div>******************</div>
        <div style="font-weight:bold;font-size:12px;margin-top:2px;">${esc(p.nom_etablissement || "COLLÈGE D'ENSEIGNEMENT GÉNÉRAL DE DIABO")}</div>
      </div>
      <div class="stamp-right">
        <div style="font-weight:bold;font-size:12.5px;">${esc(p.pays || "BURKINA FASO")}</div>
        <div>**************</div>
        <div style="font-style:italic;margin-bottom:10px;">${esc(p.devise_pays || "La Patrie ou la Mort, Nous Vaincrons")}</div>
        ${showTopDate ? `<div style="margin-top:10px;">${dtStr}</div>` : ""}
        <div style="font-size:11px;margin-top:8px;">Année scolaire : <strong>${esc(p.annee_scolaire || "2026-2027")}</strong></div>
      </div>
    </div>
  `;
}

// -------------------- MOTEUR DE CALCUL EN ARRIÈRE-PLAN (CEG DE DIABO) --------------------
function parseNoteClient(raw) {
  if (raw === null || raw === undefined) return { kind: "EMPTY", val: null };
  const s = String(raw).trim().toUpperCase().replace(",", ".");
  if (!s) return { kind: "EMPTY", val: null };
  if (s === "AJ" || s === "J") return { kind: "AJ", val: null };
  if (s === "ANJ" || s === "N") return { kind: "ANJ", val: 0 };
  if (s === "DISP" || s === "D") return { kind: "DISP", val: null };
  const num = Number(s);
  if (!Number.isNaN(num)) {
    return { kind: "NUM", val: Math.max(0, Math.min(20, num)) };
  }
  return { kind: "EMPTY", val: null };
}

// Échelle officielle à 5 niveaux du CEG de Diabo : Faible, Insuffisant, Passable, Bien, Très bien
function appreciationAutoClient(avg) {
  if (avg === null || avg === undefined) return "—";
  if (avg < 7) return "Faible";
  if (avg < 10) return "Insuffisant";
  if (avg < 13) return "Passable";
  if (avg < 16) return "Bien";
  return "Très bien";
}

function computeDiaboClient(d1, d2, d3, compo, nbDevoirs, hasCompo, isDispense) {
  if (isDispense) {
    return { status: "DISP", moyDevoirs: null, moyTrim: null, detail: "Dispensé(e) — coef. neutralisé" };
  }
  const devs = [d1, d2, d3].slice(0, nbDevoirs).map(parseNoteClient);
  if (devs.some((x) => x.kind === "DISP")) {
    return { status: "DISP", moyDevoirs: null, moyTrim: null, detail: "Dispensé(e) — coef. neutralisé" };
  }
  const validVals = [];
  let ajCount = 0;
  const parts = [];
  devs.forEach((p, idx) => {
    if (p.kind === "NUM") {
      validVals.push(p.val);
      parts.push(`D${idx + 1}=${p.val}`);
    } else if (p.kind === "ANJ") {
      validVals.push(0);
      parts.push(`D${idx + 1}=ANJ(0)`);
    } else if (p.kind === "AJ") {
      ajCount++;
      parts.push(`D${idx + 1}=AJ(ignoré)`);
    }
  });

  let moyDev = null;
  if (validVals.length === 1) moyDev = roundSchool(validVals[0]);
  else if (validVals.length > 1) moyDev = roundSchool(validVals.reduce((a, b) => a + b, 0) / validVals.length);

  const cp = parseNoteClient(compo);
  if (cp.kind === "DISP") {
    return { status: "DISP", moyDevoirs: null, moyTrim: null, detail: "Dispensé(e)" };
  }

  if (!hasCompo) {
    if (moyDev !== null) {
      return { status: "OK", moyDevoirs: moyDev, moyTrim: moyDev, detail: `Sans compo → Moy. Devoirs (${parts.join(", ")})` };
    }
    if (ajCount > 0) return { status: "AJ_TOTAL", moyDevoirs: null, moyTrim: null, detail: "Tous devoirs AJ" };
    return { status: "VIDE", moyDevoirs: null, moyTrim: null, detail: "En attente de saisie" };
  }

  const compEff = cp.kind === "NUM" ? cp.val : cp.kind === "ANJ" ? 0 : null;
  if (moyDev !== null && compEff !== null) {
    const mt = roundSchool((moyDev + compEff) / 2);
    return { status: "OK", moyDevoirs: moyDev, moyTrim: mt, detail: `(${fmtNote(moyDev)} + Compo ${cp.kind === "ANJ" ? "ANJ=0" : compEff}) / 2` };
  }
  if (moyDev !== null && cp.kind === "AJ") {
    return { status: "OK", moyDevoirs: moyDev, moyTrim: moyDev, detail: "Compo AJ → Moy. Devoirs retenue" };
  }
  if (moyDev !== null && cp.kind === "EMPTY") {
    return { status: "PROVISOIRE", moyDevoirs: moyDev, moyTrim: moyDev, detail: "Provisoire (Compo non saisie)" };
  }
  if (moyDev === null && ajCount > 0 && compEff !== null) {
    return { status: "OK", moyDevoirs: null, moyTrim: roundSchool(compEff), detail: "Devoirs AJ → Compo retenue" };
  }
  if (moyDev === null && (ajCount > 0 || cp.kind === "AJ")) {
    return { status: "AJ_TOTAL", moyDevoirs: null, moyTrim: null, detail: "Absence justifiée intégrale (AJ)" };
  }
  if (moyDev === null && compEff !== null) {
    return { status: "PROVISOIRE", moyDevoirs: null, moyTrim: roundSchool(compEff), detail: "Devoirs non saisis" };
  }
  return { status: "VIDE", moyDevoirs: null, moyTrim: null, detail: "En attente de saisie" };
}

// -------------------- INITIALISATION & NAVIGATION --------------------
async function bootstrapApp() {
  const data = await api("/api/bootstrap");
  STATE.user = data.user || STATE.user;
  STATE.parametres = data.parametres || {};
  STATE.classes = data.classes || [];
  STATE.matieres = data.matieres || [];
  STATE.enseignants = data.enseignants || [];
  STATE.modeFormation = Boolean(data.mode_formation);

  if (STATE.user?.role !== "PROFESSEUR") {
    const elRes = await api("/api/eleves");
    STATE.eleves = elRes.eleves || [];
  } else {
    STATE.eleves = [];
  }

  if ((!STATE.selectedClasseId || !STATE.classes.some((c) => c.id === STATE.selectedClasseId)) && STATE.classes.length) {
    const c3e = STATE.classes.find((c) => c.nom.includes("3ème")) || STATE.classes[0];
    STATE.selectedClasseId = c3e.id;
  }

  document.getElementById("sb-school-name").textContent =
    (STATE.parametres.nom_etablissement || "CEG DE DIABO").replace("COLLÈGE D'ENSEIGNEMENT GÉNÉRAL", "CEG");
  const sbAnnee = document.getElementById("sb-annee");
  const curAnn = STATE.parametres.annee_scolaire || "2026-2027";
  if (![...sbAnnee.options].some((o) => o.value === curAnn)) {
    const opt = document.createElement("option");
    opt.value = curAnn;
    opt.textContent = curAnn;
    sbAnnee.prepend(opt);
  }
  sbAnnee.value = curAnn;
  document.getElementById("sb-trimestre").value = String(STATE.parametres.trimestre_actif || "1");
  applyRoleVisibility();
  if (typeof refreshNebulaNotificationCenter === "function") refreshNebulaNotificationCenter();
}

function getActiveTrimestre() {
  return Number(document.getElementById("sb-trimestre").value || 1);
}

// Ouvre directement la Liste alphabétique / Fiche de notes de la classe choisie
function openListeVerificationClasse(classeId) {
  if (classeId) STATE.selectedClasseId = Number(classeId);
  navigateTo("listes");
}

function navigateTo(page) {
  if (typeof closeMobileNavigation === "function") closeMobileNavigation();
  if (typeof closeMobileTopActions === "function") closeMobileTopActions();
  window.scrollTo({ top: 0, behavior: "auto" });
  const role = STATE.user?.role || "DIRECTEUR";
  const permitted = typeof getPermittedPagesForRole === "function"
    ? getPermittedPagesForRole(role)
    : ["dashboard", "eleves", "classes", "enseignants", "listes", "notes", "viescolaire", "caisse", "documents", "sync", "parametres"];
  if (!permitted.includes(page)) {
    page = getLandingPageForRole(role);
  }

  STATE.page = page;
  if (typeof pushRecentNebulaPage === "function") pushRecentNebulaPage(page);
  if (typeof renderNebulaSidebarMenu === "function") renderNebulaSidebarMenu();

  const dashTitles = {
    DIRECTEUR: ["01 · Pilotage Stratégique · Direction Générale", `${STATE.parametres.nom_etablissement || "CEG DE DIABO"} · Centre de pilotage intégral (${STATE.parametres.annee_scolaire || ""})`],
    CENSEUR: ["01 · Pilotage Pédagogique & Scolarité", "Vue synthétique du Censorat (effectifs, classes, professeurs et avancement des notes)"],
    INTENDANT: ["01 · Pilotage Financier & Recouvrement", "Vue synthétique de l'Intendance (encaissements, reste à recouvrer et solde de caisse)"],
    PROFESSEUR: ["01 · Mon Pilotage Enseignant", `${STATE.user?.nom_complet || ""} · Vue synthétique de vos seules salles et disciplines`],
  };

  const titles = {
    dashboard: dashTitles[role] || dashTitles.DIRECTEUR,
    espace_prof: ["03 · Pédagogie · Volet Professeur (Accès Codé)", `${STATE.user?.nom_complet || ""} · Saisie directe sur vos seules classes & matières et synchronisation domicile ↔ collège`],
    eleves: role === "INTENDANT"
      ? ["02 · Scolarité · Situation des Élèves (À jour / Non à jour)", "Suivi des élèves soldés ou avec reste à payer et encaissements directs"]
      : ["02 · Scolarité · Dossiers des Élèves", "Inscriptions, dates de naissance, import Excel DPEPS et certificats"],
    classes: ["02 · Scolarité · Classes, Séries & Coefficients (6e → Tle)", "Accès direct aux listes alphabétiques de classe, matières et coefficients"],
    enseignants: ["02 · Scolarité · Enseignants, Salles & Emplois du Temps", "Identification des professeurs (1 ou 2 matières), codes personnels, attribution des classes et horaires"],
    listes: ["02 · Scolarité · Fiches Alphabétiques par Classe", "Nom et prénoms · Date de naissance · Sexe · Note 1 · Note 2 · Note 3 · Compo"],
    notes: ["03 · Pédagogie · Notes & Bulletins Officiels", "Calcul en arrière-plan, vérifications en classe et édition des bulletins officiels"],
    viescolaire: ["03 · Pédagogie · Vie Scolaire, Assiduité & Conduite", "La Conduite s'affiche automatiquement à « Bonne » sur le bulletin tant que rien n'est signalé"],
    caisse: ["04 · Finances · Caisse & Trésorerie (FCFA)", "Encaissements, reçus officiels QR Code, relances d'impayés, dépenses et vacataires"],
    documents: ["05 · Documents · États Officiels DPEPS Gourma", "Fiches alphabétiques de notes, certificats, cartes scolaires et canevas statistique officiel"],
    sync: ["06 · Système · Synchronisation Domicile ↔ Collège", "Travaillez hors-ligne chez vous puis fusionnez vos mises à jour par Clé USB / WhatsApp (.biolab) ou Wi-Fi local"],
    parametres: ["06 · Système · Administration Principale du Directeur", "Timbre officiel, comptes utilisateurs, sécurité de connexion, passage d'année et sauvegarde Clé USB"],
  };
  const [h, sub] = titles[page] || ["BIOLAB_VISION 7.0 — CEG de Diabo", ""];
  document.getElementById("page-heading").textContent = h;
  document.getElementById("page-subheading").textContent = sub;

  return renderCurrentPage();
}

async function renderCurrentPage() {
  const view = document.getElementById("app-view");
  view.classList.remove("nebula-page-enter");
  void view.offsetWidth;
  view.classList.add("nebula-page-enter");
  try {
    if (STATE.page === "dashboard") {
      if (typeof renderNebulaDashboard === "function") await renderNebulaDashboard(view);
      else await renderDashboard(view);
    }
    else if (STATE.page === "espace_prof") await renderEspaceProf(view);
    else if (STATE.page === "eleves") await renderEleves(view);
    else if (STATE.page === "classes") await renderClasses(view);
    else if (STATE.page === "enseignants") await renderEnseignants(view);
    else if (STATE.page === "listes") await renderListesPage(view);
    else if (STATE.page === "notes") await renderNotes(view);
    else if (STATE.page === "viescolaire") await renderVieScolaire(view);
    else if (STATE.page === "caisse") await renderCaisse(view);
    else if (STATE.page === "documents") await renderDocuments(view);
    else if (STATE.page === "sync") await renderSync(view);
    else if (STATE.page === "parametres") await renderParametres(view);
  } catch (err) {
    view.innerHTML = `<div class="card"><div class="card-body" style="color:#FCA5A5;">Erreur de chargement : ${esc(err.message)}</div></div>`;
  }
}

// ==========================================================================
// 0. VOLET PROFESSEUR À ACCÈS CODÉ (UNIQUEMENT SES SALLES, SES MATIÈRES & SON EDT)
// ==========================================================================
async function renderEspaceProf(view) {
  const trim = getActiveTrimestre();
  const data = await api("/api/prof/mon_espace");
  const prof = data.professeur;
  const affs = data.affectations || [];
  const edt = data.emploi_du_temps || [];
  window._lastProfEspace = data;

  if (!affs.length) {
    view.innerHTML = `
      <div class="card">
        <div class="card-body" style="padding:28px;text-align:center;">
          <h3 style="color:#0f2342;margin-bottom:8px;">Bienvenue, ${esc(prof.nom_complet)}</h3>
          <p style="color:#475569;">Aucune salle de classe ne vous a encore été attribuée par le Directeur ou le Censeur.</p>
        </div>
      </div>
    `;
    return;
  }

  const currentAff = affs.find((a) => a.classe_id === STATE.selectedClasseId && a.matiere_id === STATE.selectedMatiereId) || affs[0];
  STATE.selectedClasseId = currentAff.classe_id;
  STATE.selectedMatiereId = currentAff.matiere_id;

  const disciplinesProf = [prof.matiere_1_nom, prof.matiere_2_nom].filter(Boolean).join(" & ") || prof.specialite || currentAff.matiere_nom;

  view.innerHTML = `
    <div class="card" style="background:linear-gradient(135deg,#0f2342 0%,#1d4ed8 55%,#0d9488 100%) !important;color:#fff;border:none !important;margin-bottom:18px;">
      <div class="card-body" style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px;">
        <div>
          <div style="font-size:12px;text-transform:uppercase;letter-spacing:1px;color:#a7f3d0;font-weight:800;">🔐 Volet Professeur Sécurisé · BIOLAB_VISION</div>
          <div style="font-size:21px;font-weight:900;margin-top:2px;">${esc(prof.nom_complet)}</div>
          <div style="font-size:13px;color:#e0f2fe;margin-top:3px;">
            Discipline(s) dispensée(s) : <strong style="color:#fbbf24;">${esc(disciplinesProf)}</strong> ·
            Salles tenues : <strong>${affs.length} attribution(s)</strong>
          </div>
        </div>
        <div class="espace-prof-tabs" role="tablist" aria-label="Espace professeur" onkeydown="handleEspaceProfTabKeydown(event)">
          ${[
            ["saisie", "📝", "Saisir mes notes", "Saisir les notes de mes salles"],
            ["cahier", "📔", "Cahier de textes", "Cahier de textes et progression de programme"],
            ["rattrapage", "🎯", "Rattrapage", "Rattrapage ciblé par chapitre"],
            ["edt", "🗓️", `Mon EDT (${edt.length})`, "Mon emploi du temps hebdomadaire"],
            ["stats", "📊", "Statistiques", "Statistiques de ma salle"],
            ["sync", "🔄", "Actualiser au collège", "Actualiser mon travail vers le collège"],
          ].map(([id, icon, label, fullLabel]) => {
            const active = STATE.espaceProfSubtab === id;
            return `<button type="button" class="btn btn-sm espace-prof-tab ${id === "sync" ? "espace-prof-tab-sync" : ""} ${active ? "btn-emerald active" : "btn-outline"}" id="espace-prof-tab-${id}" data-tab="${id}" role="tab" aria-selected="${active}" aria-controls="espace-prof-panel" aria-label="${esc(fullLabel)}" tabindex="${active ? "0" : "-1"}" onclick="STATE.espaceProfSubtab='${id}';renderEspaceProf(document.getElementById('app-view'))">${icon} ${esc(label)}</button>`;
          }).join("")}
        </div>
      </div>
    </div>

    <div id="espace-prof-panel" role="tabpanel" aria-labelledby="espace-prof-tab-${esc(STATE.espaceProfSubtab)}">
    ${STATE.espaceProfSubtab === "saisie" ? `
      <div style="margin-bottom:8px;font-weight:800;color:#0f2342;font-size:13.5px;">
        🏫 Sélectionnez l'une de vos salles attribuées (les autres classes de l'établissement sont masquées) :
      </div>
      <div class="prof-rooms-grid">
        ${affs.map((a) => {
          const isSel = a.classe_id === currentAff.classe_id && a.matiere_id === currentAff.matiere_id;
          return `
            <div class="prof-room-card ${isSel ? "selected" : ""}" role="button" tabindex="0" aria-pressed="${isSel}" aria-label="${esc(a.classe_nom)} — ${esc(a.matiere_nom)}" onclick="STATE.selectedClasseId=${a.classe_id};STATE.selectedMatiereId=${a.matiere_id};renderEspaceProf(document.getElementById('app-view'))" onkeydown="if(event.key==='Enter'||event.key===' '){event.preventDefault();this.click();}">
              <div style="display:flex;justify-content:space-between;align-items:center;">
                <span style="font-size:19px;font-weight:900;">${esc(a.classe_nom)}</span>
                <span class="badge" style="background:rgba(255,255,255,0.22);color:#fff;">Coef. ${a.coefficient}</span>
              </div>
              <div style="font-size:13.5px;font-weight:700;color:#fde68a;margin-top:5px;">📘 ${esc(a.matiere_nom)}</div>
              <div style="font-size:12px;opacity:0.92;margin-top:6px;">
                👥 <strong>${a.nb_participants} élève(s) participant(s)</strong> · ${esc(a.salle || "Salle")} · ${a.volume_horaire}h/sem
              </div>
            </div>
          `;
        }).join("")}
      </div>

      <div class="card">
        <div class="card-header">
          <div>
            <div class="card-title">Saisie des Notes — ${esc(currentAff.classe_nom)} · ${esc(currentAff.matiere_nom)} (${trim === 1 ? "1er" : trim + "e"} Trimestre)</div>
            <div class="card-subtitle">Seuls les élèves participant à votre matière (${currentAff.nb_participants}) sont affichés</div>
          </div>
          <button class="btn btn-outline" onclick="printProfFicheClasse(${currentAff.classe_id}, ${currentAff.matiere_id}, ${trim})">
            🖨️ Fiche Alphabétique de ma salle
          </button>
        </div>
        <div class="card-body" id="prof-grille-container">Chargement de votre salle…</div>
      </div>
    ` : STATE.espaceProfSubtab === "cahier" ? `
      <div style="margin-bottom:8px;font-weight:800;color:#0f2342;font-size:13.5px;">
        🏫 Sélectionnez l'une de vos salles attribuées :
      </div>
      <div class="prof-rooms-grid">
        ${affs.map((a) => {
          const isSel = a.classe_id === currentAff.classe_id && a.matiere_id === currentAff.matiere_id;
          return `
            <div class="prof-room-card ${isSel ? "selected" : ""}" role="button" tabindex="0" aria-pressed="${isSel}" aria-label="${esc(a.classe_nom)} — ${esc(a.matiere_nom)}" onclick="STATE.selectedClasseId=${a.classe_id};STATE.selectedMatiereId=${a.matiere_id};renderEspaceProf(document.getElementById('app-view'))" onkeydown="if(event.key==='Enter'||event.key===' '){event.preventDefault();this.click();}">
              <div style="display:flex;justify-content:space-between;align-items:center;">
                <span style="font-size:19px;font-weight:900;">${esc(a.classe_nom)}</span>
                <span class="badge" style="background:rgba(255,255,255,0.22);color:#fff;">Coef. ${a.coefficient}</span>
              </div>
              <div style="font-size:13.5px;font-weight:700;color:#fde68a;margin-top:5px;">📘 ${esc(a.matiere_nom)}</div>
            </div>
          `;
        }).join("")}
      </div>
      <div class="card">
        <div class="card-header">
          <div>
            <div class="card-title">Cahier de textes — ${esc(currentAff.classe_nom)} · ${esc(currentAff.matiere_nom)}</div>
            <div class="card-subtitle">Programme de référence (chapitres attendus) et journal des séances données</div>
          </div>
        </div>
        <div class="card-body" id="cahier-textes-container">Chargement…</div>
      </div>
    ` : STATE.espaceProfSubtab === "rattrapage" ? `
      <div style="margin-bottom:8px;font-weight:800;color:#0f2342;font-size:13.5px;">
        🏫 Sélectionnez l'une de vos salles attribuées :
      </div>
      <div class="prof-rooms-grid">
        ${affs.map((a) => {
          const isSel = a.classe_id === currentAff.classe_id && a.matiere_id === currentAff.matiere_id;
          return `
            <div class="prof-room-card ${isSel ? "selected" : ""}" role="button" tabindex="0" aria-pressed="${isSel}" aria-label="${esc(a.classe_nom)} — ${esc(a.matiere_nom)}" onclick="STATE.selectedClasseId=${a.classe_id};STATE.selectedMatiereId=${a.matiere_id};renderEspaceProf(document.getElementById('app-view'))" onkeydown="if(event.key==='Enter'||event.key===' '){event.preventDefault();this.click();}">
              <div style="display:flex;justify-content:space-between;align-items:center;">
                <span style="font-size:19px;font-weight:900;">${esc(a.classe_nom)}</span>
                <span class="badge" style="background:rgba(255,255,255,0.22);color:#fff;">Coef. ${a.coefficient}</span>
              </div>
              <div style="font-size:13.5px;font-weight:700;color:#fde68a;margin-top:5px;">📘 ${esc(a.matiere_nom)}</div>
            </div>
          `;
        }).join("")}
      </div>
      <div class="card">
        <div class="card-header">
          <div>
            <div class="card-title">Rattrapage ciblé — ${esc(currentAff.classe_nom)} · ${esc(currentAff.matiere_nom)}</div>
            <div class="card-subtitle">Organisez une séance de rattrapage rattachée à un chapitre précis du programme</div>
          </div>
        </div>
        <div class="card-body" id="rattrapage-container">Chargement…</div>
      </div>
    ` : STATE.espaceProfSubtab === "edt" ? `
      <div class="card">
        <div class="card-header">
          <div>
            <div class="card-title">🗓️ Mon Emploi du Temps Hebdomadaire — ${esc(prof.nom_complet)}</div>
            <div class="card-subtitle">Dressé par la Direction / le Censorat du CEG de Diabo</div>
          </div>
          <button class="btn btn-emerald" onclick="printEmploiDuTempsProf()">🖨️ Imprimer mon Emploi du Temps</button>
        </div>
        <div class="card-body">
          ${renderEdtTableHtml(edt, false)}
        </div>
      </div>
    ` : STATE.espaceProfSubtab === "stats" ? `
      <div class="card">
        <div class="card-body" id="prof-stats-container">Chargement…</div>
      </div>
    ` : renderColleagueHomeSyncCards(prof.nom_complet, "PROFESSEUR")}
    </div>
  `;

  if (STATE.espaceProfSubtab === "saisie") {
    const gCont = document.getElementById("prof-grille-container");
    await renderProfGrilleSaisie(gCont, currentAff, trim);
  } else if (STATE.espaceProfSubtab === "stats" && typeof renderStatistiquesPedagogiquesTab === "function") {
    await renderStatistiquesPedagogiquesTab(document.getElementById("prof-stats-container"), currentAff.classe_id, trim, true);
  } else if (STATE.espaceProfSubtab === "cahier" && typeof renderCahierTextesTab === "function") {
    await renderCahierTextesTab(document.getElementById("cahier-textes-container"), currentAff, trim);
  } else if (STATE.espaceProfSubtab === "rattrapage" && typeof renderRattrapageTab === "function") {
    await renderRattrapageTab(document.getElementById("rattrapage-container"), currentAff, trim);
  }
}

async function renderProfGrilleSaisie(container, aff, trim) {
  const g = await api(`/api/notes_grille?classe_id=${aff.classe_id}&matiere_id=${aff.matiere_id}&trimestre=${trim}`);
  const cfg = g.config;
  const isLocked = Boolean(g.trimestre_verrouille);

  container.innerHTML = `
    ${isLocked ? `
      <div style="background:#fef2f2;border:1px solid #fecaca;color:#991b1b;padding:10px 14px;border-radius:9px;margin-bottom:12px;">
        🔒 <strong>Trimestre ${trim} clôturé par la Direction</strong> — vos notes sont verrouillées en lecture seule.
      </div>
    ` : ""}
    <div style="display:flex;justify-content:space-between;align-items:end;flex-wrap:wrap;gap:12px;margin-bottom:14px;">
      <div style="display:flex;gap:14px;flex-wrap:wrap;align-items:end;">
        <div class="form-group">
          <label>Nombre de devoirs ce trimestre</label>
          <select id="cfg-nb-dev" class="input" ${isLocked ? "disabled" : ""} onchange="refreshLiveNotesGrid(${g.coefficient})">
            <option value="1" ${cfg.nb_devoirs === 1 ? "selected" : ""}>1 seul devoir</option>
            <option value="2" ${cfg.nb_devoirs === 2 ? "selected" : ""}>2 devoirs</option>
            <option value="3" ${cfg.nb_devoirs === 3 ? "selected" : ""}>3 devoirs</option>
          </select>
        </div>
        <label style="display:flex;align-items:center;gap:8px;cursor:pointer;padding:8px 0;">
          <input type="checkbox" id="cfg-has-compo" ${isLocked ? "disabled" : ""} ${cfg.has_compo ? "checked" : ""} onchange="refreshLiveNotesGrid(${g.coefficient})" />
          <strong>Composition organisée ce trimestre</strong>
        </label>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;">
        ${isLocked ? "" : `<button class="btn btn-emerald" onclick="saveNotesGrille(${aff.classe_id}, ${aff.matiere_id}, ${trim})">💾 Enregistrer les notes de ${esc(aff.classe_nom)}</button>`}
        <button class="btn btn-primary" onclick="exportMyWorkBiolab()" title="Générer mon fichier d'actualisation à remettre au Directeur ou au Censeur">📤 Exporter mes notes (.biolab)</button>
      </div>
    </div>

    <div class="table-wrap">
      <table class="data-table" id="grille-notes-table">
        <thead>
          <tr>
            <th>Nom et Prénoms</th>
            <th>Date de naissance</th>
            <th>Sexe</th>
            <th id="th-d1">Note 1 /20</th>
            <th id="th-d2">Note 2 /20</th>
            <th id="th-d3">Note 3 /20</th>
            <th id="th-compo">Compo /20</th>
            <th>Moyenne /20</th>
            <th>Note pondérée (×${g.coefficient})</th>
            <th>Appréciation</th>
            <th>Calcul auto</th>
          </tr>
        </thead>
        <tbody>
          ${g.lignes.map((ln, idx) => `
            <tr data-eleve-id="${ln.eleve_id}">
              <td><strong>${esc(ln.nom)}</strong> ${esc(ln.prenom)}</td>
              <td>${esc(ln.date_naissance_fr || fmtDateNaissance(ln.date_naissance))}</td>
              <td><span class="badge ${ln.sexe === 'F' ? 'badge-sky' : 'badge-slate'}">${esc(ln.sexe)}</span></td>
              <td class="col-d1"><input type="text" class="note-input inp-d1" ${isLocked ? "disabled" : ""} data-row="${idx}" data-col="0" value="${esc(ln.devoir1)}" placeholder="0-20/AJ/ANJ" oninput="refreshLiveNotesGrid(${g.coefficient})" /></td>
              <td class="col-d2"><input type="text" class="note-input inp-d2" ${isLocked ? "disabled" : ""} data-row="${idx}" data-col="1" value="${esc(ln.devoir2)}" placeholder="0-20/AJ/ANJ" oninput="refreshLiveNotesGrid(${g.coefficient})" /></td>
              <td class="col-d3"><input type="text" class="note-input inp-d3" ${isLocked ? "disabled" : ""} data-row="${idx}" data-col="2" value="${esc(ln.devoir3)}" placeholder="0-20/AJ/ANJ" oninput="refreshLiveNotesGrid(${g.coefficient})" /></td>
              <td class="col-compo"><input type="text" class="note-input inp-compo" ${isLocked ? "disabled" : ""} data-row="${idx}" data-col="3" value="${esc(ln.composition)}" placeholder="0-20/AJ/ANJ" oninput="refreshLiveNotesGrid(${g.coefficient})" /></td>
              <td><span class="badge badge-blue cell-moy-trim" style="font-size:13px;">—</span><input type="checkbox" class="inp-disp" style="display:none;" /></td>
              <td><strong class="cell-points">—</strong></td>
              <td class="cell-appr" style="font-weight:600;">—</td>
              <td class="cell-detail" style="font-size:11.5px;color:#64748b;"></td>
            </tr>
          `).join("")}
        </tbody>
      </table>
    </div>
  `;

  container.querySelectorAll(".note-input").forEach((inp) => {
    inp.addEventListener("keydown", (ev) => {
      const r = Number(inp.dataset.row);
      const c = Number(inp.dataset.col);
      if (ev.key === "Enter" || ev.key === "ArrowDown") {
        ev.preventDefault();
        const nxt = container.querySelector(`.note-input[data-row="${r + 1}"][data-col="${c}"]`);
        if (nxt) { nxt.focus(); nxt.select(); }
      } else if (ev.key === "ArrowUp") {
        ev.preventDefault();
        const prv = container.querySelector(`.note-input[data-row="${r - 1}"][data-col="${c}"]`);
        if (prv) { prv.focus(); prv.select(); }
      }
    });
  });
  refreshLiveNotesGrid(g.coefficient);
}

async function printProfFicheClasse(cid, mid, trim) {
  const data = await api(`/api/fiche_classe?classe_id=${cid}&matiere_id=${mid}&trimestre=${trim}`);
  openPrintPreviewModal(`Fiche de Classe — ${data.classe.nom} (${data.matiere?.matiere_nom || ""})`, buildFicheClassePrintHtml(data));
}

function renderEdtTableHtml(creneaux, allowDelete = false) {
  const jours = ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi"];
  if (!creneaux.length) {
    return `<p style="color:#64748b;padding:18px;text-align:center;">Aucun créneau enregistré dans l'emploi du temps pour le moment.</p>`;
  }
  return `
    <div class="table-wrap">
      <table class="data-table edt-grid-table">
        <thead>
          <tr>${jours.map((j) => `<th>${j}</th>`).join("")}</tr>
        </thead>
        <tbody>
          <tr>
            ${jours.map((j) => {
              const items = creneaux.filter((x) => x.jour === j);
              return `<td style="vertical-align:top;min-width:145px;">
                ${items.length ? items.map((it) => `
                  <div class="edt-slot-pill">
                    <div style="display:flex;justify-content:space-between;align-items:center;">
                      <strong style="color:#1d4ed8;">🕒 ${esc(it.creneau)}</strong>
                      ${allowDelete ? `<button class="btn btn-sm" style="padding:1px 5px;color:#dc2626;background:transparent;" onclick="deleteEdtSlot(${it.id})" title="Supprimer">✕</button>` : ""}
                    </div>
                    <div style="font-weight:800;color:#0f2342;margin-top:2px;">🏫 ${esc(it.classe_nom)}</div>
                    <div style="color:#047857;font-weight:600;">${esc(it.matiere_nom)}</div>
                    ${it.salle ? `<div style="font-size:11px;color:#64748b;">📍 ${esc(it.salle)}</div>` : ""}
                  </div>
                `).join("") : `<div style="color:#cbd5e1;text-align:center;padding:14px 0;">—</div>`}
              </td>`;
            }).join("")}
          </tr>
        </tbody>
      </table>
    </div>
  `;
}

function buildEmploiDuTempsOfficialHtml(profNom, specialiteTxt, creneaux) {
  const ville = STATE.parametres.ville || "Diabo";
  const jours = ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi"];
  return `
    <div class="official-sheet">
      ${renderOfficialHeaderHtml({ showTopDate: false })}
      <div class="official-doc-title">
        <h2>EMPLOI DU TEMPS INDIVIDUEL — ANNÉE SCOLAIRE ${esc(STATE.parametres.annee_scolaire || "2026-2027")}</h2>
      </div>
      <div style="display:flex;justify-content:space-between;border:1px solid #000;padding:8px 12px;margin-bottom:10px;font-size:12.5px;">
        <div><strong>Professeur :</strong> ${esc(profNom)}</div>
        <div><strong>Discipline(s) :</strong> ${esc(specialiteTxt || "—")}</div>
        <div><strong>Nombre de séances :</strong> ${creneaux.length} créneau(x)/semaine</div>
      </div>
      <table class="official-table">
        <thead>
          <tr>
            <th style="width:18%;">Jour</th>
            <th style="width:22%;">Horaire</th>
            <th style="width:22%;">Classe tenue</th>
            <th style="width:24%;">Matière dispensée</th>
            <th style="width:14%;">Salle</th>
          </tr>
        </thead>
        <tbody>
          ${jours.map((j) => {
            const slots = creneaux.filter((c) => c.jour === j);
            if (!slots.length) return "";
            return slots.map((s, idx) => `
              <tr>
                ${idx === 0 ? `<td rowspan="${slots.length}" style="font-weight:bold;text-align:center;">${j}</td>` : ""}
                <td style="text-align:center;font-weight:bold;">${esc(s.creneau)}</td>
                <td style="text-align:center;font-weight:bold;">${esc(s.classe_nom)}</td>
                <td>${esc(s.matiere_nom)}</td>
                <td style="text-align:center;">${esc(s.salle || "—")}</td>
              </tr>
            `).join("");
          }).join("") || `<tr><td colspan="5" style="text-align:center;padding:16px;">Aucun créneau planifié.</td></tr>`}
        </tbody>
      </table>
      <div style="display:flex;justify-content:space-between;margin-top:26px;font-size:12.5px;">
        <div>Le Censeur</div>
        <div style="text-align:center;">
          <div>${esc(ville)}, le ${dateFr()}</div>
          <div><strong>${esc(STATE.parametres.chef_etablissement_titre || "Le Directeur")}</strong></div>
        </div>
      </div>
    </div>
  `;
}

function printEmploiDuTempsProf() {
  const data = window._lastProfEspace;
  if (!data) return;
  const spec = [data.professeur.matiere_1_nom, data.professeur.matiere_2_nom].filter(Boolean).join(" & ") || data.professeur.specialite;
  openPrintPreviewModal(
    `Emploi du temps — ${data.professeur.nom_complet}`,
    buildEmploiDuTempsOfficialHtml(data.professeur.nom_complet, spec, data.emploi_du_temps || [])
  );
}

// ==========================================================================
// 1. MODULE TABLEAU DE BORD & HUB D'ACTIONS RAPIDES
// ==========================================================================
async function renderDashboard(view) {
  const d = await api("/api/dashboard");
  window._lastDashboardData = d;
  const k = d.kpis;

  const maxMonth = Math.max(...d.courbe_mois.map((m) => m.total), 10000);
  const barsSvg = d.courbe_mois.length
    ? `<svg viewBox="0 0 460 175" width="100%" height="175">
        <line x1="40" y1="140" x2="440" y2="140" stroke="#cbd5e1" stroke-width="1.5"/>
        ${d.courbe_mois.map((m, idx) => {
          const bw = 54;
          const gap = Math.min(85, 360 / Math.max(1, d.courbe_mois.length));
          const x = 65 + idx * gap;
          const h = Math.max(8, Math.round((m.total / maxMonth) * 105));
          const y = 140 - h;
          return `
            <rect x="${x}" y="${y}" width="${bw}" height="${h}" rx="6" fill="#2563eb"/>
            <text x="${x + bw / 2}" y="${y - 6}" text-anchor="middle" font-size="10.5" font-weight="700" fill="#1b365d">${Math.round(m.total / 1000)}k</text>
            <text x="${x + bw / 2}" y="158" text-anchor="middle" font-size="11" fill="#475569">${esc(m.mois)}</text>
          `;
        }).join("")}
      </svg>`
    : `<p style="color:#64748b;padding:24px;">Aucun encaissement enregistré.</p>`;

  const palette = ["#2563eb", "#f59e0b", "#10b981", "#8b5cf6", "#ef4444"];
  const totalModes = d.repartition_modes.reduce((acc, r) => acc + r.total, 0) || 1;
  let cumAngle = 0;
  const rDonut = 54;
  const circ = 2 * Math.PI * rDonut;
  const slices = d.repartition_modes.map((m, idx) => {
    const frac = m.total / totalModes;
    const dash = frac * circ;
    const offset = -cumAngle * circ;
    cumAngle += frac;
    return `<circle cx="75" cy="75" r="${rDonut}" fill="transparent" stroke="${palette[idx % palette.length]}" stroke-width="22" stroke-dasharray="${dash.toFixed(2)} ${(circ - dash).toFixed(2)}" stroke-dashoffset="${offset.toFixed(2)}" transform="rotate(-90 75 75)"/>`;
  }).join("");

  view.innerHTML = `
    <div class="card" style="background:linear-gradient(135deg,#07193d 0%,#1d4ed8 52%,#0d9488 100%) !important;color:#fff !important;border:none !important;margin-bottom:16px;">
      <div class="card-body" style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px;">
        <div>
          <div style="font-size:11.5px;text-transform:uppercase;letter-spacing:1.2px;color:#fbbf24;font-weight:800;">✨ BIOLAB_VISION · Administration Principale (Accès Intégral Directeur)</div>
          <div style="font-size:20px;font-weight:900;margin-top:2px;">COLLÈGE D'ENSEIGNEMENT GÉNÉRAL DE DIABO — Pilotage Global</div>
          <div style="font-size:12.5px;color:#e0f2fe;margin-top:3px;">Scolarité · Gestion des Profs (1–2 matières, Codes &amp; EDT) · Bulletins · Trésorerie · Détection auto d'imprimantes</div>
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;">
          <button class="btn btn-sm" style="background:#fbbf24;color:#0f2342;font-weight:800;border:none;" onclick="navigateTo('enseignants')">👨‍🏫 Profs, Codes &amp; EDT</button>
          <button class="btn btn-sm" style="background:rgba(255,255,255,0.18);color:#fff;border:1px solid rgba(255,255,255,0.35);" onclick="openPrinterManagerModal()">🖨️ Imprimantes</button>
        </div>
      </div>
    </div>

    <div class="quick-hub">
      <button class="hub-btn" onclick="openInscriptionModal()">
        <span>➕</span> <span>Nouvelle Inscription</span>
      </button>
      ${STATE.user?.role !== "INTENDANT" ? `
      <button class="hub-btn navy" onclick="navigateTo('listes')">
        <span>📋</span> <span>Liste / Fiche Notes Classe</span>
      </button>
      <button class="hub-btn navy" onclick="STATE.notesSubtab='saisie';navigateTo('notes')">
        <span>📝</span> <span>Saisir des Notes</span>
      </button>
      <button class="hub-btn amber" onclick="STATE.notesSubtab='bulletins';navigateTo('notes')">
        <span>🎓</span> <span>Éditer les Bulletins</span>
      </button>
      ` : ""}
      ${STATE.user?.role === "DIRECTEUR" || STATE.user?.role === "INTENDANT" ? `
      <button class="hub-btn emerald" onclick="navigateTo('caisse')">
        <span>💳</span> <span>Encaisser Scolarité / APE</span>
      </button>
      ` : ""}
    </div>

    <div class="kpi-grid">
      <div class="kpi-card">
        <div>
          <div class="kpi-label">Effectif Élèves Actifs</div>
          <div class="kpi-value">${k.total_eleves}</div>
          <div class="kpi-sub">${k.filles} Filles · ${k.garcons} Garçons ${k.edi ? `· <span style="color:#d97706;font-weight:700;">${k.edi} EDI</span>` : ""}</div>
        </div>
        <div class="kpi-icon" style="background:#eff6ff;color:#2563eb;">👥</div>
      </div>

      <div class="kpi-card">
        <div>
          <div class="kpi-label">Classes & Corps Enseignant</div>
          <div class="kpi-value">${k.nb_classes} classes · ${k.nb_profs} profs</div>
          <div class="kpi-sub">6e → Tle · dont ${k.nb_vacataires} vacataires</div>
        </div>
        <div class="kpi-icon" style="background:#f3e8ff;color:#7c3aed;">🏫</div>
      </div>

      <div class="kpi-card">
        <div>
          <div class="kpi-label">Encaissements Totaux</div>
          <div class="kpi-value" style="color:#059669;">${fmtFCFA(k.encaisse_total)}</div>
          <div class="kpi-sub">Recouvrement : <strong>${fmtNote(k.taux_recouvrement)}%</strong> (Reste : ${fmtFCFA(k.reste_a_recouvrer)})</div>
        </div>
        <div class="kpi-icon" style="background:#ecfdf5;color:#059669;">💰</div>
      </div>

      <div class="kpi-card">
        <div>
          <div class="kpi-label">Solde Net en Caisse</div>
          <div class="kpi-value">${fmtFCFA(k.solde_caisse)}</div>
          <div class="kpi-sub">Aujourd'hui : +${fmtFCFA(k.paiements_jour)} · Dépenses : ${fmtFCFA(k.depenses_total)}</div>
        </div>
        <div class="kpi-icon" style="background:#fffbeb;color:#d97706;">🏦</div>
      </div>
    </div>

    <div class="grid-2">
      <div class="card">
        <div class="card-header">
          <div>
            <div class="card-title">Bilan par classe & Accès direct aux listes (6e → Tle)</div>
            <div class="card-subtitle">Accédez en 1 clic à la Fiche de notes alphabétique ou aux Bulletins de chaque classe</div>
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
              ${d.bilan_classes.map((c) => `
                <tr>
                  <td><strong>${esc(c.nom)}</strong><div style="font-size:11px;color:#64748b;">${esc(c.serie)}</div></td>
                  <td><strong>${c.inscrits}</strong> <span style="color:#64748b;font-size:12px;">(${c.filles || 0}F / ${c.garcons || 0}G)</span></td>
                  <td><span style="color:#059669;font-weight:700;">${fmtFCFA(c.paye)}</span> <span style="color:#64748b;font-size:11.5px;">/ ${fmtFCFA(c.attendu)}</span></td>
                  <td style="white-space:nowrap;">
                    <button class="btn btn-sm btn-outline" onclick="openListeVerificationClasse(${c.id})">📋 Liste / Fiche</button>
                    <button class="btn btn-sm btn-primary" onclick="STATE.selectedClasseId=${c.id};STATE.notesSubtab='bulletins';navigateTo('notes')">🎓 Bulletins</button>
                  </td>
                </tr>
              `).join("")}
            </tbody>
          </table>
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <div>
            <div class="card-title">Derniers versements enregistrés</div>
            <div class="card-subtitle">Cliquez sur un reçu pour l'afficher ou l'imprimer</div>
          </div>
        </div>
        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>N° Reçu</th>
                <th>Élève</th>
                <th>Montant</th>
                <th>Reçu</th>
              </tr>
            </thead>
            <tbody>
              ${d.derniers_paiements.map((p) => `
                <tr>
                  <td><span class="badge badge-blue">${esc(p.numero_recu)}</span></td>
                  <td><strong>${esc(p.nom)} ${esc(p.prenom)}</strong><br/><span style="font-size:11.5px;color:#64748b;">${esc(p.classe_nom)} · ${esc(p.mode_paiement)}</span></td>
                  <td><strong style="color:#059669;">${fmtFCFA(p.montant)}</strong></td>
                  <td><button class="btn btn-sm btn-outline" onclick="previewRecuById(${p.id})">🖨️ Reçu</button></td>
                </tr>
              `).join("")}
            </tbody>
          </table>
        </div>
      </div>
    </div>

    <div class="grid-2">
      <div class="card">
        <div class="card-header">
          <div>
            <div class="card-title">Évolution des encaissements mensuels (FCFA)</div>
            <div class="card-subtitle">Suivi des entrées de scolarité, cotisations APE et frais annexes</div>
          </div>
        </div>
        <div class="card-body">${barsSvg}</div>
      </div>

      <div class="card">
        <div class="card-header">
          <div>
            <div class="card-title">Répartition par mode de règlement</div>
            <div class="card-subtitle">Espèces, Orange Money, Moov Money…</div>
          </div>
        </div>
        <div class="card-body" style="display:flex;align-items:center;gap:18px;flex-wrap:wrap;">
          <svg width="150" height="150" viewBox="0 0 150 150">${slices}<circle cx="75" cy="75" r="34" fill="#fff"/></svg>
          <div style="flex:1;min-width:160px;">
            ${d.repartition_modes.map((m, idx) => `
              <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:7px;font-size:12.5px;">
                <span><span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:${palette[idx % palette.length]};margin-right:6px;"></span>${esc(m.mode_paiement)}</span>
                <strong>${fmtFCFA(m.total)} (${Math.round((100 * m.total) / totalModes)}%)</strong>
              </div>
            `).join("")}
          </div>
        </div>
      </div>
    </div>
  `;
}

// ==========================================================================
// 2. MODULE ÉLÈVES & GUICHET UNIQUE D'INSCRIPTION
// ==========================================================================
async function renderEleves(view) {
  const res = await api("/api/eleves");
  STATE.eleves = res.eleves || [];
  const role = STATE.user?.role || "DIRECTEUR";
  const isIntendant = role === "INTENDANT";
  const isCenseur = role === "CENSEUR";

  const actifs = STATE.eleves.filter((e) => e.statut_actif === "Actif");
  const nbAJour = actifs.filter((e) => e.reste_a_payer <= 0).length;
  const nbNonAJour = actifs.filter((e) => e.reste_a_payer > 0).length;
  const totalReste = actifs.reduce((s, e) => s + (e.reste_a_payer || 0), 0);

  view.innerHTML = `
    ${isIntendant ? `
      <div class="kpi-grid">
        <div class="kpi-card"><div><div class="kpi-label">Effectif Actif Total</div><div class="kpi-value">${actifs.length} élèves</div></div><div class="kpi-icon">👥</div></div>
        <div class="kpi-card"><div><div class="kpi-label">Élèves À Jour (Soldés)</div><div class="kpi-value">${nbAJour} élèves</div></div><div class="kpi-icon">✅</div></div>
        <div class="kpi-card"><div><div class="kpi-label">Élèves Non À Jour (Impayés)</div><div class="kpi-value">${nbNonAJour} élèves</div></div><div class="kpi-icon">⚠️</div></div>
        <div class="kpi-card"><div><div class="kpi-label">Reste Total à Recouvrer</div><div class="kpi-value">${fmtFCFA(totalReste)}</div></div><div class="kpi-icon">💼</div></div>
      </div>
    ` : ""}

    <div class="card">
      <div class="card-header">
        <div>
          <div class="card-title">${isIntendant ? `Liste des Élèves : Situation Financière (À jour / Non à jour)` : `Fichier général des élèves (${actifs.length} actifs)`}</div>
          <div class="card-subtitle">${isIntendant ? "Consultez qui est à jour ou non à jour par classe et encaissez en 1 clic" : "Recherche instantanée, filtrage par classe, dates de naissance et certificats"}</div>
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;">
          ${isIntendant ? `
            <button class="btn btn-primary" onclick="printSituationFinanciereEleves()">🖨️ Imprimer la liste (À jour / Non à jour)</button>
            <button class="btn btn-outline" onclick="downloadProtectedFile('/api/export/eleves.xlsx', 'Eleves_CEG_Diabo.xlsx')">📤 Exporter Excel (.xlsx)</button>
          ` : `
            <button class="btn btn-outline" onclick="openListeVerificationClasse(document.getElementById('el-filter-classe')?.value || STATE.selectedClasseId)">📋 Fiche de notes de la classe</button>
            <button class="btn btn-emerald" onclick="openImportExcelModal()">📥 Importer Excel (DPEPS)</button>
            <button class="btn btn-outline" onclick="downloadProtectedFile('/api/export/eleves.xlsx', 'Eleves_CEG_Diabo.xlsx')">📤 Exporter Excel (.xlsx)</button>
            <button class="btn btn-primary" onclick="openInscriptionModal()">+ Nouvelle Inscription</button>
          `}
        </div>
      </div>

      <div class="card-body" style="padding-bottom:8px;">
        <div class="form-grid">
          <div class="form-group">
            <label>Rechercher (Nom, Prénom, Matricule, Parent)</label>
            <input type="text" id="el-filter-q" class="input" placeholder="Ex: LOMPO, CEGD-2026..." oninput="filterElevesTable()" />
          </div>
          <div class="form-group">
            <label>Classe</label>
            <select id="el-filter-classe" class="input" onchange="filterElevesTable()">
              <option value="">Toutes les classes (6e → Tle)</option>
              ${STATE.classes.map((c) => `<option value="${c.id}">${esc(c.nom)} (${esc(c.serie)})</option>`).join("")}
            </select>
          </div>
          <div class="form-group">
            <label>${isIntendant ? "Situation financière (À jour / Non à jour)" : "Régime / Situation"}</label>
            <select id="el-filter-regime" class="input" onchange="filterElevesTable()">
              <option value="">Tous les élèves</option>
              <option value="A_JOUR">✅ Élèves À JOUR (Soldés)</option>
              <option value="IMPAYE">⚠️ Élèves NON À JOUR (Avec reste à payer)</option>
              <option value="Affecté État">Affecté de l'État</option>
              <option value="Recruté Complémentaire">Recruté Complémentaire</option>
              ${isIntendant ? "" : `<option value="EDI">Élèves Déplacés Internes (EDI)</option>`}
            </select>
          </div>
          <div class="form-group">
            <label>Effectif</label>
            <select id="el-filter-actif" class="input" onchange="filterElevesTable()">
              <option value="Actif">Élèves Actifs uniquement</option>
              <option value="TOUS">Inclure Archivés / Sortis</option>
            </select>
          </div>
        </div>
      </div>

      <div class="table-wrap">
        <table class="data-table">
          <thead>
            <tr>
              <th>Matricule</th>
              <th>Nom & Prénom(s)</th>
              <th>Date de naissance / Sexe</th>
              <th>Classe</th>
              <th>Régime & Statut</th>
              <th>Parent / Téléphone</th>
              ${isCenseur ? "" : `<th>Situation Financière</th>`}
              <th>Actions</th>
            </tr>
          </thead>
          <tbody id="eleves-tbody"></tbody>
        </table>
      </div>
    </div>
  `;
  filterElevesTable();
}

function filterElevesTable() {
  const role = STATE.user?.role || "DIRECTEUR";
  const isIntendant = role === "INTENDANT";
  const isCenseur = role === "CENSEUR";

  const q = (document.getElementById("el-filter-q")?.value || "").trim().toLowerCase();
  const cid = document.getElementById("el-filter-classe")?.value || "";
  const reg = document.getElementById("el-filter-regime")?.value || "";
  const act = document.getElementById("el-filter-actif")?.value || "Actif";

  const rows = STATE.eleves.filter((e) => {
    if (act === "Actif" && e.statut_actif !== "Actif") return false;
    if (cid && String(e.classe_id) !== cid) return false;
    if (reg === "EDI" && !e.est_edi) return false;
    else if (reg === "A_JOUR" && e.reste_a_payer > 0) return false;
    else if (reg === "IMPAYE" && e.reste_a_payer <= 0) return false;
    else if (reg && !["EDI", "IMPAYE", "A_JOUR"].includes(reg) && e.regime_tarifaire !== reg) return false;
    if (q) {
      const hay = `${e.matricule} ${e.iue} ${e.nom} ${e.prenom} ${e.parent_nom} ${e.parent_telephone} ${e.classe_nom}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });

  window._lastFilteredEleves = rows;
  const tb = document.getElementById("eleves-tbody");
  if (!tb) return;
  const colSpan = isCenseur ? 7 : 8;
  if (!rows.length) {
    tb.innerHTML = `<tr><td colspan="${colSpan}" style="text-align:center;color:#64748b;padding:24px;">Aucun élève ne correspond à ces critères.</td></tr>`;
    return;
  }

  tb.innerHTML = rows.map((e) => {
    const dtNaiss = e.date_naissance_fr || fmtDateNaissance(e.date_naissance);
    const soldeBadge = e.reste_a_payer <= 0
      ? `<span class="badge badge-green">✅ À jour (${fmtFCFA(e.total_paye)})</span>`
      : `<span class="badge badge-amber">⚠️ Non à jour · Reste : ${fmtFCFA(e.reste_a_payer)}</span><div style="font-size:11px;color:#64748b;">Payé : ${fmtFCFA(e.total_paye)} / ${fmtFCFA(e.total_frais_du)}</div>`;

    return `
      <tr style="${e.statut_actif !== 'Actif' ? 'opacity:0.6;' : ''}">
        <td><strong>${esc(e.matricule)}</strong>${e.iue ? `<div style="font-size:11px;color:#64748b;">${esc(e.iue)}</div>` : ""}</td>
        <td><strong>${esc(e.nom)}</strong> ${esc(e.prenom)}<div style="font-size:11px;color:#64748b;">Lieu : ${esc(e.lieu_naissance)}</div></td>
        <td><strong>${esc(dtNaiss)}</strong> · <span class="badge ${e.sexe === 'F' ? 'badge-sky' : 'badge-slate'}">${esc(e.sexe)}</span></td>
        <td><strong>${esc(e.classe_nom)}</strong></td>
        <td>
          <span class="badge badge-blue">${esc(e.regime_tarifaire)}</span>
          ${e.statut_pedagogique === "Redoublant" ? `<span class="badge badge-amber">Redoublant</span>` : ""}
          ${e.est_edi ? `<span class="badge badge-red">EDI</span>` : ""}
          ${e.statut_actif !== "Actif" ? `<span class="badge badge-red">${esc(e.statut_actif)}</span>` : ""}
        </td>
        <td>${esc(e.parent_nom || "—")}<div style="font-size:11.5px;color:#475569;">${esc(e.parent_telephone || "")} · ${esc(e.parent_localite || "")}</div></td>
        ${isCenseur ? "" : `<td>${soldeBadge}</td>`}
        <td style="white-space:nowrap;">
          ${!isCenseur ? `<button class="btn btn-sm btn-emerald" title="Encaisser un versement" onclick="openQuickPaymentModal(${e.id})">💳 Encaisser</button>` : ""}
          ${!isIntendant ? `<button class="btn btn-sm btn-primary" title="Historique du parcours scolaire" onclick="openStudentParcoursModal(${e.id})">📜 Parcours</button>` : ""}
          ${!isIntendant ? `<button class="btn btn-sm btn-outline" title="Photo d'identité pour carte scolaire" onclick="openStudentPhotoModal(${e.id})">📷</button>` : ""}
          ${!isIntendant ? `<button class="btn btn-sm btn-outline" title="Certificat de scolarité officiel" onclick="previewCertificatScolarite(${e.id})">📄 Certif.</button>` : ""}
          ${!isIntendant ? `<button class="btn btn-sm btn-outline" title="Archiver / Changer statut" onclick="openArchiverEleveModal(${e.id})">📦</button>` : ""}
        </td>
      </tr>
    `;
  }).join("");
}

function printSituationFinanciereEleves() {
  const rows = window._lastFilteredEleves || STATE.eleves.filter((e) => e.statut_actif === "Actif");
  const ville = STATE.parametres.ville || "Diabo";
  const html = `
    <div class="official-sheet">
      ${renderOfficialHeaderHtml({ showTopDate: false })}
      <div class="official-doc-title">
        <h2>ÉTAT DES ÉLÈVES À JOUR / NON À JOUR — INTENDANCE (${rows.length} ÉLÈVES)</h2>
      </div>
      <table class="official-table">
        <thead>
          <tr>
            <th>Matricule</th>
            <th style="text-align:left;">Nom et prénoms</th>
            <th>Date de naissance</th>
            <th>Classe</th>
            <th>Total dû</th>
            <th>Payé</th>
            <th>Reste</th>
            <th>Situation</th>
          </tr>
        </thead>
        <tbody>
          ${rows.map((e) => `
            <tr>
              <td style="text-align:center;">${esc(e.matricule)}</td>
              <td><strong>${esc(e.nom)}</strong> ${esc(e.prenom)}</td>
              <td style="text-align:center;">${esc(e.date_naissance_fr || fmtDateNaissance(e.date_naissance))}</td>
              <td style="text-align:center;">${esc(e.classe_nom)}</td>
              <td style="text-align:right;">${fmtFCFA(e.total_frais_du)}</td>
              <td style="text-align:right;">${fmtFCFA(e.total_paye)}</td>
              <td style="text-align:right;font-weight:bold;">${fmtFCFA(e.reste_a_payer)}</td>
              <td style="text-align:center;font-weight:bold;">${e.reste_a_payer <= 0 ? "À JOUR" : "NON À JOUR"}</td>
            </tr>
          `).join("")}
        </tbody>
      </table>
      <div style="display:flex;justify-content:space-between;margin-top:24px;font-size:12.5px;">
        <div>L'Intendant / Économe</div>
        <div>${esc(ville)}, le ${dateFr()}</div>
      </div>
    </div>
  `;
  openPrintPreviewModal("État Financier des Élèves (À jour / Non à jour)", html);
}

function openInscriptionModal() {
  const catalogue = STATE.parametres.catalogue_frais_annexes_parsed || [];
  const defaultClasse = STATE.classes[0] || { id: 1, frais_scolarite: 8000 };

  const body = document.getElementById("form-modal-body");
  const footer = document.getElementById("form-modal-footer");
  document.getElementById("form-modal-title").textContent = "FORMULAIRE D'INSCRIPTION — CEG DE DIABO";

  body.innerHTML = `
    <div class="rule-banner">
      <strong>Guichet unique d'inscription :</strong> Sélectionnez la classe, cochez les frais supplémentaires applicables (APE, Carte, Examen…) et saisissez éventuellement le 1er versement pour éditer le reçu officiel immédiatement.
    </div>
    <div class="grid-equal">
      <div>
        <h4 style="margin-bottom:10px;color:#1b365d;">1. Identité & Scolarité de l'Élève</h4>
        <div class="form-grid">
          <div class="form-group">
            <label>Nom de famille *</label>
            <input type="text" id="ins-nom" class="input" placeholder="Ex: LOMPO" />
          </div>
          <div class="form-group">
            <label>Prénom(s) *</label>
            <input type="text" id="ins-prenom" class="input" placeholder="Ex: Wendyam Clarisse" />
          </div>
          <div class="form-group">
            <label>Sexe</label>
            <select id="ins-sexe" class="input">
              <option value="F">Féminin (F)</option>
              <option value="M">Masculin (M)</option>
            </select>
          </div>
          <div class="form-group">
            <label>Date de naissance</label>
            <input type="date" id="ins-dnaiss" class="input" value="2012-05-15" />
          </div>
          <div class="form-group">
            <label>Lieu de naissance</label>
            <input type="text" id="ins-lieu" class="input" value="Diabo" />
          </div>
          <div class="form-group">
            <label>N° IUE / Matricule National</label>
            <input type="text" id="ins-iue" class="input" placeholder="Optionnel" />
          </div>
          <div class="form-group">
            <label>Classe d'affectation *</label>
            <select id="ins-classe" class="input" onchange="recalcInscriptionTotal()">
              ${STATE.classes.map((c) => `<option value="${c.id}" data-frais="${c.frais_scolarite}">${esc(c.nom)} — ${esc(c.serie)}</option>`).join("")}
            </select>
          </div>
          <div class="form-group">
            <label>Régime tarifaire</label>
            <select id="ins-regime" class="input" onchange="recalcInscriptionTotal()">
              <option value="Affecté État">Affecté de l'État</option>
              <option value="Recruté Complémentaire">Recruté Complémentaire</option>
              <option value="Boursier">Boursier / Exonéré</option>
            </select>
          </div>
          <div class="form-group">
            <label>Statut pédagogique</label>
            <select id="ins-statut-peda" class="input">
              <option value="Nouveau">Nouveau / Passant</option>
              <option value="Redoublant">Redoublant(e)</option>
              <option value="Transféré">Transféré(e)</option>
            </select>
          </div>
          <div class="form-group">
            <label>Établissement d'origine <span style="font-weight:400;color:#64748b;">(optionnel)</span></label>
            <input type="text" id="ins-etab-origine" class="input" placeholder="Ex: École primaire de Tibga, CEG de Fada…" />
          </div>
          <div class="form-group" style="justify-content:center;">
            <label style="display:flex;align-items:center;gap:8px;cursor:pointer;margin-top:18px;">
              <input type="checkbox" id="ins-edi" />
              <span>Élève Déplacé Interne (EDI)</span>
            </label>
          </div>
          <div class="form-group">
            <label>Handicap</label>
            <select id="ins-handicap" class="input">
              <option value="Aucun">Aucun</option>
              <option value="Visuel">Visuel</option>
              <option value="Moteur">Moteur</option>
              <option value="Auditif">Auditif</option>
              <option value="Mental">Mental</option>
            </select>
          </div>
          <div class="form-group">
            <label>Situation d'orphelin</label>
            <select id="ins-orphelin" class="input">
              <option value="Aucun">Aucun</option>
              <option value="Pere">Orphelin de père</option>
              <option value="Mere">Orphelin de mère</option>
              <option value="Total">Orphelin des deux parents</option>
            </select>
          </div>
        </div>

        <h4 style="margin:16px 0 10px;color:#1b365d;">2. Parent / Tuteur légal</h4>
        <div class="form-grid">
          <div class="form-group">
            <label>Nom & Prénom du Parent/Tuteur</label>
            <input type="text" id="ins-parent-nom" class="input" placeholder="Ex: LOMPO Moussa" />
          </div>
          <div class="form-group">
            <label>Téléphone</label>
            <input type="text" id="ins-parent-tel" class="input" placeholder="+226 70 00 00 00" />
          </div>
          <div class="form-group">
            <label>Village / Secteur</label>
            <input type="text" id="ins-parent-loc" class="input" value="Diabo" />
          </div>
        </div>
      </div>

      <div>
        <h4 style="margin-bottom:10px;color:#1b365d;">3. Frais de Scolarité & Frais Supplémentaires (FCFA)</h4>
        <div class="form-group" style="margin-bottom:12px;">
          <label>Frais d'inscription / Scolarité de base (FCFA)</label>
          <input type="number" id="ins-frais-base" class="input" value="${defaultClasse.frais_scolarite}" oninput="recalcInscriptionTotal()" />
        </div>

        <label style="font-size:12px;font-weight:700;color:#475569;display:block;margin-bottom:6px;">Cocher les frais supplémentaires applicables :</label>
        <div style="border:1px solid #cbd5e1;border-radius:8px;padding:10px;background:#f8fafc;margin-bottom:12px;" id="ins-annexes-list">
          ${catalogue.map((f) => `
            <label style="display:flex;justify-content:space-between;align-items:center;padding:5px 4px;border-bottom:1px solid #e2e8f0;cursor:pointer;">
              <span>
                <input type="checkbox" class="ins-annexe-chk" data-des="${esc(f.designation)}" data-mnt="${f.montant}" ${f.defaut ? "checked" : ""} onchange="recalcInscriptionTotal()" />
                <span style="margin-left:6px;">${esc(f.designation)}</span>
              </span>
              <strong>${fmtFCFA(f.montant)}</strong>
            </label>
          `).join("")}
        </div>

        <div style="background:#eff6ff;border:1px solid #bfdbfe;border-radius:9px;padding:12px;margin-bottom:14px;">
          <div style="display:flex;justify-content:space-between;font-size:14px;">
            <span>Total annuel à payer :</span>
            <strong id="ins-total-preview" style="font-size:17px;color:#1b365d;">0 FCFA</strong>
          </div>
        </div>

        <h4 style="margin-bottom:8px;color:#059669;">4. Premier versement immédiat (Optionnel)</h4>
        <div class="form-grid">
          <div class="form-group">
            <label>Montant versé aujourd'hui (FCFA)</label>
            <input type="number" id="ins-paye-init" class="input" value="0" min="0" />
          </div>
          <div class="form-group">
            <label>Mode de règlement</label>
            <select id="ins-mode-paie" class="input">
              <option value="Espèces">Espèces</option>
              <option value="Orange Money">Orange Money</option>
              <option value="Moov Money">Moov Money</option>
              <option value="Wave">Wave</option>
              <option value="Chèque / Banque">Chèque / Banque</option>
            </select>
          </div>
        </div>
      </div>
    </div>
  `;

  footer.innerHTML = `
    <button class="btn btn-outline" onclick="closeFormModal()">Annuler</button>
    <button class="btn btn-primary" onclick="submitInscription()">✅ Valider l'inscription</button>
  `;

  document.getElementById("ins-classe").addEventListener("change", (ev) => {
    const opt = ev.target.selectedOptions[0];
    const base = Number(opt?.dataset.frais || 8000);
    const reg = document.getElementById("ins-regime").value;
    document.getElementById("ins-frais-base").value = reg === "Boursier" ? 0 : (reg === "Recruté Complémentaire" ? base * 2 : base);
    recalcInscriptionTotal();
  });

  document.getElementById("form-modal").classList.add("open");
  recalcInscriptionTotal();
}

function recalcInscriptionTotal() {
  const base = Number(document.getElementById("ins-frais-base")?.value || 0);
  let annexes = 0;
  document.querySelectorAll(".ins-annexe-chk:checked").forEach((chk) => {
    annexes += Number(chk.dataset.mnt || 0);
  });
  const tot = base + annexes;
  const el = document.getElementById("ins-total-preview");
  if (el) el.textContent = fmtFCFA(tot);
}

async function submitInscription() {
  const nom = document.getElementById("ins-nom").value.trim();
  const prenom = document.getElementById("ins-prenom").value.trim();
  if (!nom || !prenom) {
    showToast("Veuillez renseigner le Nom et le Prénom de l'élève.", true);
    return;
  }
  const annexes = [];
  document.querySelectorAll(".ins-annexe-chk:checked").forEach((chk) => {
    annexes.push({ designation: chk.dataset.des, montant: Number(chk.dataset.mnt) });
  });

  const payload = {
    nom,
    prenom,
    sexe: document.getElementById("ins-sexe").value,
    date_naissance: document.getElementById("ins-dnaiss").value,
    lieu_naissance: document.getElementById("ins-lieu").value,
    iue: document.getElementById("ins-iue").value,
    classe_id: Number(document.getElementById("ins-classe").value),
    regime_tarifaire: document.getElementById("ins-regime").value,
    statut_pedagogique: document.getElementById("ins-statut-peda").value,
    etablissement_origine: (document.getElementById("ins-etab-origine")?.value || "").trim(),
    est_edi: document.getElementById("ins-edi").checked,
    type_handicap: document.getElementById("ins-handicap").value,
    situation_orpheline: document.getElementById("ins-orphelin").value,
    parent_nom: document.getElementById("ins-parent-nom").value,
    parent_telephone: document.getElementById("ins-parent-tel").value,
    parent_localite: document.getElementById("ins-parent-loc").value,
    frais_scolarite_du: Number(document.getElementById("ins-frais-base").value || 0),
    frais_annexes: annexes,
    montant_paye_initial: Number(document.getElementById("ins-paye-init").value || 0),
    mode_paiement: document.getElementById("ins-mode-paie").value,
  };

  try {
    const res = await api("/api/eleves", { method: "POST", body: payload });
    closeFormModal();
    await bootstrapApp();
    showToast(`Élève inscrit avec succès (${res.matricule})${res.numero_recu ? ` · Reçu ${res.numero_recu}` : ""}`);
    await renderCurrentPage();
    if (res.numero_recu) {
      const caisseData = await api("/api/caisse");
      const rec = caisseData.paiements.find((p) => p.numero_recu === res.numero_recu);
      if (rec) renderRecuPrint(rec);
    }
  } catch (err) {
    showToast(err.message, true);
  }
}

function openImportExcelModal() {
  document.getElementById("form-modal-title").textContent = "IMPORTATION D'ÉLÈVES DEPUIS EXCEL (.xlsx / .csv) — LISTES DPEPS";
  document.getElementById("form-modal-body").innerHTML = `
    <div class="rule-banner">
      <strong>Gain de temps à la rentrée scolaire :</strong> Téléchargez le modèle Excel ci-dessous (ou utilisez directement la liste nominative Excel reçue de la DPEPS du Gourma), puis sélectionnez votre fichier. Les matricules <code>CEGD-AAAA-XXXX</code> et les frais sont calculés automatiquement.
    </div>
    <div style="margin-bottom:16px;">
      <button class="btn btn-outline" onclick="downloadProtectedFile('/api/export/modele_import_eleves.xlsx', 'Modele_Import_Eleves_CEG_Diabo.xlsx')">📄 Télécharger le Modèle Excel prêt à remplir (.xlsx)</button>
    </div>
    <div class="form-grid">
      <div class="form-group">
        <label>Fichier Excel (.xlsx) ou CSV (.csv) *</label>
        <input type="file" id="imp-xlsx-file" class="input" accept=".xlsx,.csv" />
      </div>
      <div class="form-group">
        <label>Classe par défaut (si la colonne « Classe » est absente du fichier)</label>
        <select id="imp-default-classe" class="input">
          ${STATE.classes.map((c) => `<option value="${c.id}">${esc(c.nom)} — ${esc(c.serie)}</option>`).join("")}
        </select>
      </div>
    </div>
    <div id="imp-result-box" style="margin-top:14px;"></div>
  `;
  document.getElementById("form-modal-footer").innerHTML = `
    <button class="btn btn-outline" onclick="closeFormModal()">Fermer</button>
    <button class="btn btn-primary" id="btn-preview-import" onclick="previewImportExcel()">👁️ Aperçu avant import</button>
    <button class="btn btn-emerald" id="btn-run-import" onclick="submitImportExcel()" disabled title="Faites d'abord un aperçu">📥 Confirmer l'import</button>
  `;
  document.getElementById("form-modal").classList.add("open");
  window._pendingImportPayload = null;
  const invalidate = () => {
    window._pendingImportPayload = null;
    const btn = document.getElementById("btn-run-import");
    if (btn) { btn.disabled = true; btn.title = "Faites d'abord un aperçu"; btn.textContent = "📥 Confirmer l'import"; }
    const box = document.getElementById("imp-result-box");
    if (box) box.innerHTML = "";
  };
  document.getElementById("imp-xlsx-file")?.addEventListener("change", invalidate);
  document.getElementById("imp-default-classe")?.addEventListener("change", invalidate);
}

function readImportFileAsBase64(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      const dataUrl = String(reader.result || "");
      resolve(dataUrl.includes(",") ? dataUrl.split(",")[1] : dataUrl);
    };
    reader.onerror = () => reject(new Error("Lecture du fichier impossible."));
    reader.readAsDataURL(file);
  });
}

function importResumeHtml(res, { confirmed }) {
  const r = res.resume || { valides: res.imported, doublons: 0, erreurs: 0, total_lignes: res.imported + res.skipped };
  const rows = res.lignes || [];
  const toShow = rows.slice(0, 80);
  const statusBadge = (s) => s === "valide" ? `<span class="badge badge-green">Valide</span>` : s === "doublon" ? `<span class="badge badge-amber">Doublon</span>` : `<span class="badge badge-red">Erreur</span>`;
  return `
    <div class="import-preview ${confirmed ? "is-confirmed" : ""}">
      <div class="import-preview-banner">${confirmed ? `✅ <strong>${res.imported} élève(s) importé(s) avec succès.</strong>` : `👁️ <strong>Aperçu avant import</strong> — rien n'a encore été enregistré.`}</div>
      <div class="import-preview-counts">
        <div class="is-valide"><strong>${r.valides}</strong><span>Ligne(s) valide(s)</span></div>
        <div class="is-doublon"><strong>${r.doublons}</strong><span>Doublon(s)</span></div>
        <div class="is-erreur"><strong>${r.erreurs}</strong><span>Erreur(s)</span></div>
        ${res.nb_avertissements ? `<div class="is-avertissement"><strong>${res.nb_avertissements}</strong><span>Avertissement(s)</span></div>` : ""}
      </div>
      ${toShow.length ? `
        <div class="import-preview-table-wrap">
          <table class="data-table import-preview-table">
            <thead><tr><th>Ligne</th><th>Nom &amp; prénom</th><th>Classe / Matricule prévu</th><th>Statut</th><th>Remarque</th></tr></thead>
            <tbody>${toShow.map((l) => `
              <tr class="row-${esc(l.statut)}">
                <td>${l.ligne}</td>
                <td>${esc(l.nom)} ${esc(l.prenom)}</td>
                <td>${l.statut === "valide" ? `${esc(l.classe || "")}<div class="import-preview-matricule">${esc(l.matricule || "")}</div>` : "—"}</td>
                <td>${statusBadge(l.statut)}</td>
                <td>${esc(l.message || "")}</td>
              </tr>`).join("")}</tbody>
          </table>
        </div>
        ${rows.length > toShow.length ? `<div class="import-preview-more">… et ${rows.length - toShow.length} ligne(s) supplémentaire(s).</div>` : ""}
      ` : `<p class="import-preview-empty">Aucune ligne détectée dans le fichier.</p>`}
      ${!confirmed && r.valides > 0 ? `<div class="import-preview-note">Les matricules affichés sont indicatifs : ils seront confirmés à l'enregistrement.</div>` : ""}
    </div>
  `;
}

async function previewImportExcel() {
  const fileInp = document.getElementById("imp-xlsx-file");
  const file = fileInp?.files?.[0];
  if (!file) {
    showToast("Veuillez sélectionner un fichier Excel (.xlsx) ou CSV.", true);
    return;
  }
  const defaultClasseId = Number(document.getElementById("imp-default-classe").value);
  const btn = document.getElementById("btn-preview-import");
  const runBtn = document.getElementById("btn-run-import");
  btn.disabled = true;
  btn.textContent = "Analyse en cours…";
  try {
    const b64 = await readImportFileAsBase64(file);
    const res = await api("/api/import/eleves_xlsx_apercu", {
      method: "POST",
      body: { filename: file.name, content_b64: b64, default_classe_id: defaultClasseId },
    });
    document.getElementById("imp-result-box").innerHTML = importResumeHtml(res, { confirmed: false });
    window._pendingImportPayload = { filename: file.name, content_b64: b64, default_classe_id: defaultClasseId };
    const valides = res.resume?.valides ?? res.imported;
    if (valides > 0) {
      runBtn.disabled = false;
      runBtn.title = "";
      runBtn.textContent = `📥 Confirmer l'import (${valides} élève${valides > 1 ? "s" : ""})`;
    } else {
      runBtn.disabled = true;
      runBtn.title = "Aucune ligne valide à importer";
      runBtn.textContent = "📥 Confirmer l'import";
    }
  } catch (err) {
    showToast(err.message, true);
  } finally {
    btn.disabled = false;
    btn.textContent = "👁️ Aperçu avant import";
  }
}

async function submitImportExcel() {
  const payload = window._pendingImportPayload;
  if (!payload) {
    showToast("Faites d'abord un aperçu avant de confirmer l'import.", true);
    return;
  }
  const btn = document.getElementById("btn-run-import");
  btn.disabled = true;
  btn.textContent = "Importation en cours…";
  try {
    const res = await api("/api/import/eleves_xlsx", { method: "POST", body: payload });
    await bootstrapApp();
    document.getElementById("imp-result-box").innerHTML = importResumeHtml(res, { confirmed: true });
    showToast(`${res.imported} élève(s) importé(s) !`);
    window._pendingImportPayload = null;
    btn.textContent = "📥 Confirmer l'import";
    btn.title = "Faites d'abord un aperçu";
    renderCurrentPage();
  } catch (err) {
    showToast(err.message, true);
    btn.disabled = false;
    btn.textContent = "📥 Confirmer l'import";
  }
}

function openArchiverEleveModal(eleveId) {
  const e = STATE.eleves.find((x) => x.id === eleveId);
  if (!e) return;
  document.getElementById("form-modal-title").textContent = `Statut / Archivage sécurisé — ${e.nom} ${e.prenom}`;
  document.getElementById("form-modal-body").innerHTML = `
    <div class="rule-banner">
      Conformément aux règles de sécurité comptable et pédagogique, un élève n'est jamais supprimé de manière destructive : son changement de statut conserve ses reçus et ses archives.
    </div>
    <div class="form-grid">
      <div class="form-group">
        <label>Nouveau statut</label>
        <select id="arch-statut" class="input">
          <option value="Actif" ${e.statut_actif === "Actif" ? "selected" : ""}>Actif (Présent dans l'établissement)</option>
          <option value="Transféré" ${e.statut_actif === "Transféré" ? "selected" : ""}>Transféré vers un autre établissement</option>
          <option value="Abandon" ${e.statut_actif === "Abandon" ? "selected" : ""}>Abandon constaté</option>
          <option value="Exclu" ${e.statut_actif === "Exclu" ? "selected" : ""}>Exclu (Décision conseil)</option>
          <option value="Diplômé" ${e.statut_actif === "Diplômé" ? "selected" : ""}>Ancien élève / Diplômé</option>
        </select>
      </div>
      <div class="form-group">
        <label>Motif / Observation administrative</label>
        <input type="text" id="arch-motif" class="input" value="${esc(e.motif_sortie || "")}" placeholder="Ex: Affectation parentale à Fada..." />
      </div>
    </div>
  `;
  document.getElementById("form-modal-footer").innerHTML = `
    <button class="btn btn-outline" onclick="closeFormModal()">Annuler</button>
    <button class="btn btn-primary" onclick="submitArchiverEleve(${e.id})">Enregistrer le statut</button>
  `;
  document.getElementById("form-modal").classList.add("open");
}

async function submitArchiverEleve(eleveId) {
  await api(`/api/eleves/${eleveId}/statut`, {
    method: "POST",
    body: {
      statut_actif: document.getElementById("arch-statut").value,
      motif_sortie: document.getElementById("arch-motif").value,
    },
  });
  closeFormModal();
  await bootstrapApp();
  showToast("Statut de l'élève mis à jour.");
  renderCurrentPage();
}

// ==========================================================================
// 3. MODULE CLASSES, SÉRIES & COEFFICIENTS (AVEC ACCÈS LISTE DE CLASSE)
// ==========================================================================
async function renderClasses(view) {
  await bootstrapApp();
  const cid = STATE.selectedClasseId || STATE.classes[0]?.id;
  STATE.selectedClasseId = cid;
  const cmRes = cid ? await api(`/api/classes/${cid}/matieres`) : { matieres_classe: [] };
  const activeClasse = STATE.classes.find((c) => c.id === Number(cid));

  view.innerHTML = `
    <div class="grid-2">
      <div class="card">
        <div class="card-header">
          <div>
            <div class="card-title">Classes ouvertes (6ème → Terminale)</div>
            <div class="card-subtitle">Cliquez sur « 📋 Liste / Fiche » pour ouvrir et imprimer la liste alphabétique de la classe</div>
          </div>
          <button class="btn btn-sm btn-primary" onclick="openNewClasseModal()">+ Ouvrir une classe</button>
        </div>
        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>Classe</th>
                <th>Série</th>
                <th>Effectif</th>
                <th>Prof. Principal</th>
                <th>Liste & Notes</th>
              </tr>
            </thead>
            <tbody>
              ${STATE.classes.map((c) => `
                <tr style="cursor:pointer;${c.id === Number(cid) ? 'background:#eff6ff;' : ''}" onclick="STATE.selectedClasseId=${c.id};renderClasses(document.getElementById('app-view'))">
                  <td><strong>${esc(c.nom)}</strong><div style="font-size:11px;color:#64748b;">${esc(c.salle || "")}</div></td>
                  <td><span class="badge badge-blue">${esc(c.serie)}</span></td>
                  <td><strong>${c.nb_eleves}</strong> / ${c.effectif_max}</td>
                  <td>${esc(c.pp_nom || "—")}</td>
                  <td>
                    <button class="btn btn-sm btn-outline" onclick="event.stopPropagation();openListeVerificationClasse(${c.id})">📋 Liste / Fiche</button>
                  </td>
                </tr>
              `).join("")}
            </tbody>
          </table>
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <div>
            <div class="card-title">Disciplines & Coefficients — ${esc(activeClasse?.nom || "")}</div>
            <div class="card-subtitle">Total des coefficients académiques : <strong>${cmRes.matieres_classe.reduce((s, m) => s + m.coefficient, 0)}</strong> (hors Conduite)</div>
          </div>
          <button class="btn btn-sm btn-emerald" onclick="openListeVerificationClasse(${cid})">🖨️ Fiche de notes ${esc(activeClasse?.nom || "")}</button>
        </div>
        <div class="card-body">
          <div class="form-grid" style="margin-bottom:12px;align-items:end;">
            <div class="form-group">
              <label>Discipline</label>
              <select id="cm-matiere" class="input">
                ${STATE.matieres.map((m) => `<option value="${m.id}">${esc(m.nom)} (${esc(m.code)})</option>`).join("")}
              </select>
            </div>
            <div class="form-group">
              <label>Coefficient</label>
              <input type="number" id="cm-coef" class="input" value="3" min="1" max="10" />
            </div>
            <div class="form-group">
              <label>Professeur affecté</label>
              <select id="cm-prof" class="input">
                <option value="">— Non assigné —</option>
                ${STATE.enseignants.map((p) => `<option value="${p.id}">${esc(p.nom_complet)}</option>`).join("")}
              </select>
            </div>
            <button class="btn btn-primary" onclick="saveClasseMatiere(${cid})">+ Ajouter / MAJ</button>
          </div>

          <div class="table-wrap">
            <table class="data-table">
              <thead>
                <tr>
                  <th>Matière</th>
                  <th>Coef.</th>
                  <th>Enseignant titulaire</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                ${cmRes.matieres_classe.map((m) => `
                  <tr>
                    <td><strong>${esc(m.matiere_nom)}</strong></td>
                    <td><span class="badge badge-blue">Coef. ${m.coefficient}</span></td>
                    <td>${esc(m.enseignant_nom || "—")}</td>
                    <td><button class="btn btn-sm btn-danger-soft" onclick="deleteClasseMatiere(${m.id})">Retirer</button></td>
                  </tr>
                `).join("")}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  `;
}

async function saveClasseMatiere(cid) {
  await api(`/api/classes/${cid}/matieres`, {
    method: "POST",
    body: {
      matiere_id: Number(document.getElementById("cm-matiere").value),
      coefficient: Number(document.getElementById("cm-coef").value || 2),
      enseignant_id: document.getElementById("cm-prof").value || null,
    },
  });
  showToast("Coefficient et affectation enregistrés.");
  renderClasses(document.getElementById("app-view"));
}

async function deleteClasseMatiere(cmId) {
  await api(`/api/classe_matieres/${cmId}`, { method: "DELETE" });
  showToast("Discipline retirée de la classe.");
  renderClasses(document.getElementById("app-view"));
}

function openNewClasseModal() {
  document.getElementById("form-modal-title").textContent = "Ouvrir une nouvelle classe (6ème → Terminale)";
  document.getElementById("form-modal-body").innerHTML = `
    <div class="form-grid">
      <div class="form-group">
        <label>Nom de la classe *</label>
        <input type="text" id="nc-nom" class="input" placeholder="Ex: 6ème B, 2nde A, Tle C..." />
      </div>
      <div class="form-group">
        <label>Cycle officiel</label>
        <select id="nc-cycle" class="input">
          <option value="Post-Primaire (1er Cycle)">Post-Primaire (1er Cycle : 6e–3e)</option>
          <option value="Secondaire (2nd Cycle)">Secondaire Général (2nd Cycle : 2nde–Tle)</option>
        </select>
      </div>
      <div class="form-group">
        <label>Niveau</label>
        <select id="nc-niveau" class="input">
          <option>6ème</option><option>5ème</option><option>4ème</option><option>3ème</option>
          <option>2nde</option><option>1ère</option><option>Terminale</option>
        </select>
      </div>
      <div class="form-group">
        <label>Série</label>
        <select id="nc-serie" class="input">
          <option value="Général">Général (Post-Primaire)</option>
          <option value="Série A">Série A (2nde A)</option>
          <option value="Série C">Série C (Scientifique)</option>
          <option value="Série A4">Série A4 (Lettres)</option>
          <option value="Série D">Série D (Sciences)</option>
        </select>
      </div>
      <div class="form-group">
        <label>Salle</label>
        <input type="text" id="nc-salle" class="input" placeholder="Ex: Salle B5" />
      </div>
      <div class="form-group">
        <label>Frais de scolarité de base (FCFA)</label>
        <input type="number" id="nc-frais" class="input" value="8000" />
      </div>
      <div class="form-group">
        <label>Professeur Principal</label>
        <select id="nc-pp" class="input">
          <option value="">— Choisir —</option>
          ${STATE.enseignants.map((p) => `<option value="${p.id}">${esc(p.nom_complet)}</option>`).join("")}
        </select>
      </div>
    </div>
  `;
  document.getElementById("form-modal-footer").innerHTML = `
    <button class="btn btn-outline" onclick="closeFormModal()">Annuler</button>
    <button class="btn btn-primary" onclick="submitNewClasse()">Créer la classe</button>
  `;
  document.getElementById("form-modal").classList.add("open");
}

async function submitNewClasse() {
  const nom = document.getElementById("nc-nom").value.trim();
  if (!nom) return showToast("Veuillez indiquer le nom de la classe.", true);
  const res = await api("/api/classes", {
    method: "POST",
    body: {
      nom,
      cycle: document.getElementById("nc-cycle").value,
      niveau: document.getElementById("nc-niveau").value,
      serie: document.getElementById("nc-serie").value,
      salle: document.getElementById("nc-salle").value,
      frais_scolarite: Number(document.getElementById("nc-frais").value || 8000),
      prof_principal_id: document.getElementById("nc-pp").value || null,
    },
  });
  closeFormModal();
  STATE.selectedClasseId = res.classe_id;
  await bootstrapApp();
  showToast(`Classe ${nom} ouverte avec succès.`);
  renderClasses(document.getElementById("app-view"));
}

// ==========================================================================
// 4. MODULE GESTION DES PROFS, ATTRIBUTION MOTS DE PASSE, RÉPARTITION & EDT
// ==========================================================================
async function renderEnseignants(view) {
  await bootstrapApp();
  const profsRes = await api("/api/enseignants");
  STATE.enseignants = profsRes.enseignants || [];
  if (!STATE.selectedProfId && STATE.enseignants.length) {
    const pKi = STATE.enseignants.find((x) => x.nom_complet.toUpperCase().includes("KI")) || STATE.enseignants[0];
    STATE.selectedProfId = pKi.id;
  }

  const tab = STATE.profSubtab || "profs";
  view.innerHTML = `
    <div class="card">
      <div class="subtabs">
        <div class="subtab ${tab === 'profs' ? 'active' : ''}" onclick="STATE.profSubtab='profs';renderEnseignants(document.getElementById('app-view'))">
          👨‍🏫 1. Identification des Profs &amp; Mots de passe (${STATE.enseignants.length})
        </div>
        <div class="subtab ${tab === 'repartition' ? 'active' : ''}" onclick="STATE.profSubtab='repartition';renderEnseignants(document.getElementById('app-view'))">
          🏫 2. Répartition des Classes par Professeur
        </div>
        <div class="subtab ${tab === 'edt' ? 'active' : ''}" onclick="STATE.profSubtab='edt';renderEnseignants(document.getElementById('app-view'))">
          🗓️ 3. Emplois du Temps des Professeurs
        </div>
      </div>
      <div class="card-body" id="profs-inner-body">Chargement…</div>
    </div>
  `;

  const inner = document.getElementById("profs-inner-body");
  if (tab === "profs") {
    renderProfsIdentificationTab(inner);
  } else if (tab === "repartition") {
    renderProfsRepartitionTab(inner);
  } else {
    await renderProfsEdtTab(inner);
  }
}

function renderProfsIdentificationTab(container) {
  container.innerHTML = `
    <div class="teachers-header">
      <div class="teachers-header-copy"><h3>Identification des enseignants</h3><p>Chaque professeur accède uniquement à ses classes et matières attribuées avec son code personnel.</p></div>
      <button type="button" class="btn btn-primary" onclick="openNewProfModal()">+ Nouveau professeur</button>
    </div>
    <div class="teacher-mobile-list">
      ${STATE.enseignants.map((p) => {
        const mats = [p.matiere_1_nom, p.matiere_2_nom].filter(Boolean);
        const sallesTxt = (p.classes_tenues || []).map((c) => `${c.classe_nom} (${c.matiere_code})`).join(", ") || "Aucune salle attribuée";
        return `
          <article class="teacher-mobile-card">
            <div class="teacher-mobile-card-top"><code>${esc(p.matricule)}</code><span class="badge ${p.statut.includes('Vacataire') ? 'badge-amber' : 'badge-slate'}">${esc(p.statut)}</span></div>
            <div class="teacher-mobile-name">${esc(p.nom_complet)}</div>
            <div class="teacher-mobile-meta">${esc(p.telephone || "Téléphone non renseigné")} · ${esc(p.compte_identifiant || p.nom_utilisateur || p.nom_complet)}</div>
            <div class="teacher-mobile-badges">${mats.length ? mats.map((m) => `<span class="badge badge-blue">${esc(m)}</span>`).join("") : esc(p.specialite || "—")}</div>
            <div class="teacher-mobile-classes"><span>Classes tenues</span>${esc(sallesTxt)}</div>
            <div class="teacher-mobile-actions">
              <button type="button" class="btn btn-sm btn-emerald" onclick="openSetProfPasswordModal(${p.id})">🔑 Mot de passe</button>
              <button type="button" class="btn btn-sm btn-primary" onclick="STATE.selectedProfId=${p.id};STATE.profSubtab='repartition';renderEnseignants(document.getElementById('app-view'))">🏫 Classes</button>
              <button type="button" class="btn btn-sm btn-outline" onclick="STATE.selectedProfId=${p.id};STATE.profSubtab='edt';renderEnseignants(document.getElementById('app-view'))">🗓️ EDT (${p.nb_creneaux_edt || 0})</button>
              <button type="button" class="btn btn-sm btn-outline" onclick="openEditProfModal(${p.id})">✏️ Modifier</button>
            </div>
          </article>`;
      }).join("")}
    </div>
    <div class="table-wrap teachers-table-wrap">
      <table class="data-table">
        <thead>
          <tr>
            <th>Matricule</th>
            <th>Nom du Professeur</th>
            <th>Nom d'utilisateur</th>
            <th>Matière(s) dispensée(s) (1 ou 2)</th>
            <th>Classes tenues</th>
            <th>Statut</th>
            <th>Actions (Mot de passe / Salles / EDT)</th>
          </tr>
        </thead>
        <tbody>
          ${STATE.enseignants.map((p) => {
            const mats = [p.matiere_1_nom, p.matiere_2_nom].filter(Boolean);
            const matsHtml = mats.length
              ? mats.map((m) => `<span class="badge badge-blue" style="margin-right:4px;">${esc(m)}</span>`).join("")
              : esc(p.specialite || "—");
            const sallesTxt = (p.classes_tenues || []).map((c) => `${c.classe_nom} (${c.matiere_code})`).join(", ") || "Aucune salle";
            return `
              <tr>
                <td><strong>${esc(p.matricule)}</strong></td>
                <td><strong>${esc(p.nom_complet)}</strong><div style="font-size:11px;color:#64748b;">${esc(p.telephone || "")}</div></td>
                <td><code>${esc(p.compte_identifiant || p.nom_utilisateur || p.nom_complet)}</code></td>
                <td>${matsHtml}</td>
                <td><span style="font-size:12px;font-weight:700;color:#047857;">${esc(sallesTxt)}</span></td>
                <td><span class="badge ${p.statut.includes('Vacataire') ? 'badge-amber' : 'badge-slate'}">${esc(p.statut)}</span></td>
                <td style="white-space:nowrap;">
                  <button class="btn btn-sm btn-emerald" onclick="openSetProfPasswordModal(${p.id})" title="Attribuer ou modifier le mot de passe en son nom">🔑 Mot de passe</button>
                  <button class="btn btn-sm btn-primary" onclick="STATE.selectedProfId=${p.id};STATE.profSubtab='repartition';renderEnseignants(document.getElementById('app-view'))">🏫 Salles</button>
                  <button class="btn btn-sm btn-outline" onclick="STATE.selectedProfId=${p.id};STATE.profSubtab='edt';renderEnseignants(document.getElementById('app-view'))">🗓️ EDT (${p.nb_creneaux_edt || 0})</button>
                  <button class="btn btn-sm btn-outline" onclick="openEditProfModal(${p.id})" title="Modifier les matières ou infos">✏️</button>
                </td>
              </tr>
            `;
          }).join("")}
        </tbody>
      </table>
    </div>
  `;
}

function openSetProfPasswordModal(profId) {
  const p = STATE.enseignants.find((x) => x.id === profId);
  if (!p) return;
  const curIdent = p.compte_identifiant || p.nom_utilisateur || p.nom_complet;
  document.getElementById("form-modal-title").textContent = `Attribution de Mot de Passe / Code — ${p.nom_complet}`;
  document.getElementById("form-modal-body").innerHTML = `
    <div class="rule-banner">
      Dès que <strong>${esc(p.nom_complet)}</strong> saisira son nom (ou son code dans le <em>Volet Professeur</em>), il accédera uniquement à ses salles attribuées :
      <strong>${esc((p.classes_tenues || []).map((c) => c.classe_nom).join(", ") || "à attribuer dans l'onglet 2")}</strong>.
    </div>
    <div class="form-grid">
      <div class="form-group">
        <label>Nom d'utilisateur (au nom du professeur) *</label>
        <input type="text" id="ppw-ident" class="input" value="${esc(curIdent)}" />
      </div>
      <div class="form-group">
        <label>Nouveau Mot de passe / Code personnel *</label>
        <input type="text" id="ppw-code" class="input" placeholder="Mot de passe provisoire (min. 8 caractères)" />
      </div>
    </div>
  `;
  document.getElementById("form-modal-footer").innerHTML = `
    <button class="btn btn-outline" onclick="closeFormModal()">Annuler</button>
    <button class="btn btn-emerald" onclick="submitSetProfPassword(${p.id}, true)">🔑 Enregistrer &amp; Imprimer la Fiche Confidentielle</button>
    <button class="btn btn-primary" onclick="submitSetProfPassword(${p.id}, false)">💾 Enregistrer</button>
  `;
  document.getElementById("form-modal").classList.add("open");
}

async function submitSetProfPassword(profId, printSlip = false) {
  const nom_utilisateur = document.getElementById("ppw-ident").value.trim();
  const password = document.getElementById("ppw-code").value.trim();
  if (password.length < 8) {
    return showToast("Le mot de passe provisoire du professeur doit contenir au moins 8 caractères (changement obligatoire à sa 1re connexion).", true);
  }
  const p = STATE.enseignants.find((x) => x.id === profId);
  await api(`/api/enseignants/${profId}/mot_de_passe`, {
    method: "POST",
    body: { nom_utilisateur, password },
  });
  closeFormModal();
  showToast(`Mot de passe personnel attribué à ${p?.nom_complet || nom_utilisateur} !`);
  await renderEnseignants(document.getElementById("app-view"));

  if (printSlip && p) {
    const salles = (p.classes_tenues || []).map((c) => `${c.classe_nom} (${c.matiere_nom})`).join(", ") || "—";
    const ville = STATE.parametres.ville || "Diabo";
    const html = `
      <div class="official-sheet" style="padding:26px;">
        ${renderOfficialHeaderHtml({ showTopDate: false })}
        <div class="official-doc-title"><h2>FICHE CONFIDENTIELLE D'ACCÈS PROFESSEUR — BIOLAB_VISION</h2></div>
        <div style="border:2px solid #000;padding:16px;margin:18px 0;font-size:14px;line-height:1.9;">
          <div><strong>Professeur identifié :</strong> ${esc(p.nom_complet)} (${esc(p.matricule)})</div>
          <div><strong>Nom d'utilisateur :</strong> <code>${esc(nom_utilisateur)}</code></div>
          <div><strong>Code / Mot de passe personnel :</strong> <strong><code>${esc(password)}</code></strong></div>
          <div><strong>Classes &amp; Matière(s) attribuées :</strong> ${esc(salles)}</div>
        </div>
        <p style="font-size:12.5px;">Ce code personnel est strictement individuel et donne accès uniquement aux salles et matières ci-dessus dans le logiciel local <strong>BIOLAB_VISION</strong>.</p>
        <div style="text-align:right;margin-top:28px;font-size:12.5px;">
          <div>${esc(ville)}, le ${dateFr()}</div>
          <div><strong>${esc(STATE.parametres.chef_etablissement_titre || "Le Directeur")}</strong></div>
        </div>
      </div>
    `;
    openPrintPreviewModal(`Fiche d'accès confidentielle — ${p.nom_complet}`, html);
  }
}

function renderProfsRepartitionTab(container) {
  const pid = Number(STATE.selectedProfId || STATE.enseignants[0]?.id);
  const prof = STATE.enseignants.find((x) => x.id === pid);
  if (!prof) {
    container.innerHTML = `<p>Aucun professeur enregistré.</p>`;
    return;
  }

  // Matières du professeur (1 ou 2 matières principales, ou à défaut toutes les matières)
  let profMatIds = [prof.matiere_id_1, prof.matiere_id_2].filter(Boolean);
  if (!profMatIds.length) {
    profMatIds = STATE.matieres.map((m) => m.id);
  }
  const profMats = STATE.matieres.filter((m) => profMatIds.includes(m.id));
  const heldSet = new Set((prof.classes_tenues || []).map((x) => `${x.classe_id}_${x.matiere_id}`));
  const vhMap = {};
  (prof.classes_tenues || []).forEach((x) => { vhMap[`${x.classe_id}_${x.matiere_id}`] = x.volume_horaire; });
  const totalVh = (prof.classes_tenues || []).reduce((sum, x) => sum + Number(x.volume_horaire || 0), 0);

  container.innerHTML = `
    <div class="assignment-header">
      <div class="form-group">
        <label for="rep-prof">Professeur à configurer</label>
        <select id="rep-prof" class="input" onchange="STATE.selectedProfId=Number(this.value);renderEnseignants(document.getElementById('app-view'))">
          ${STATE.enseignants.map((p) => `<option value="${p.id}" ${p.id === pid ? "selected" : ""}>${esc(p.nom_complet)} — ${esc([p.matiere_1_nom, p.matiere_2_nom].filter(Boolean).join(" & ") || p.specialite)}</option>`).join("")}
        </select>
      </div>
      <div class="assignment-actions">
        <button type="button" class="btn btn-outline" onclick="openEditProfModal(${prof.id})">✏️ Modifier les matières</button>
        <button type="button" class="btn btn-emerald" onclick="saveRepartitionProf(${prof.id})">💾 Enregistrer la répartition</button>
      </div>
    </div>
    <div class="assignment-meta"><span class="badge badge-sky">${heldSet.size} affectation(s)</span><span class="badge badge-slate">${totalVh} h / semaine</span></div>
    <div class="assignment-info">Cochez les classes tenues par <strong>${esc(prof.nom_complet)}</strong> pour chacune de ses matières (<strong>${esc(profMats.map((m) => m.nom).join(" & "))}</strong>). Le professeur ne verra que les salles cochées ici.</div>

    <div class="grid-2 assignment-grid ${profMats.length === 1 ? "single" : ""}">
      ${profMats.map((mat) => `
        <div class="card assignment-card" style="margin-bottom:0;">
          <div class="card-header">
            <div class="card-title">📘 ${esc(mat.nom)} <span class="badge badge-slate">${esc(mat.code)}</span></div>
          </div>
          <div class="table-wrap">
            <table class="data-table rep-table">
              <thead><tr><th>Tenue ?</th><th>Classe</th><th>Salle</th><th>Volume horaire (h/sem)</th></tr></thead>
              <tbody>
                ${STATE.classes.map((c) => {
                  const key = `${c.id}_${mat.id}`;
                  const checked = heldSet.has(key);
                  const vh = vhMap[key] || 3;
                  return `
                    <tr class="${checked ? "is-held" : ""}">
                      <td data-label="Classe tenue"><input type="checkbox" class="rep-chk" data-cid="${c.id}" data-mid="${mat.id}" ${checked ? "checked" : ""} aria-label="${esc(c.nom)} — ${esc(mat.nom)}" /></td>
                      <td data-label="Classe"><strong>${esc(c.nom)}</strong> <span class="rep-class-serie">(${esc(c.serie)})</span></td>
                      <td data-label="Salle">${esc(c.salle || "—")}</td>
                      <td data-label="Heures / semaine"><input type="number" class="input rep-vh" id="vh-${key}" value="${vh}" min="1" max="12" style="width:76px;padding:4px 7px;" aria-label="Volume horaire ${esc(c.nom)} — ${esc(mat.nom)}" /></td>
                    </tr>
                  `;
                }).join("")}
              </tbody>
            </table>
          </div>
        </div>
      `).join("")}
    </div>
  `;
}

async function saveRepartitionProf(profId) {
  const affectations = [];
  document.querySelectorAll(".rep-chk:checked").forEach((chk) => {
    const cid = Number(chk.dataset.cid);
    const mid = Number(chk.dataset.mid);
    const vh = Number(document.getElementById(`vh-${cid}_${mid}`)?.value || 3);
    affectations.push({ classe_id: cid, matiere_id: mid, volume_horaire: vh });
  });
  await api(`/api/enseignants/${profId}/affectations`, { method: "POST", body: { affectations } });
  showToast("Répartition des classes enregistrée avec succès !");
  renderEnseignants(document.getElementById("app-view"));
}

async function renderProfsEdtTab(container) {
  const pid = Number(STATE.selectedProfId || STATE.enseignants[0]?.id);
  const prof = STATE.enseignants.find((x) => x.id === pid);
  if (!prof) {
    container.innerHTML = `<p>Aucun professeur enregistré.</p>`;
    return;
  }

  const edtRes = await api(`/api/emplois_du_temps?enseignant_id=${pid}`);
  const creneaux = edtRes.creneaux || [];
  window._lastAdminEdt = { prof, creneaux };
  const classesTenues = prof.classes_tenues || [];

  const creneauxTypes = [
    ["1", "07h00 - 08h00"],
    ["1", "07h00 - 09h00"],
    ["2", "08h00 - 10h00"],
    ["3", "10h15 - 11h15"],
    ["3", "10h15 - 12h15"],
    ["5", "15h00 - 16h00"],
    ["5", "15h00 - 17h00"],
  ];

  container.innerHTML = `
    <div style="display:flex;justify-content:space-between;align-items:end;flex-wrap:wrap;gap:12px;margin-bottom:16px;">
      <div class="form-group" style="min-width:300px;">
        <label>Choisir le professeur</label>
        <select class="input" onchange="STATE.selectedProfId=Number(this.value);renderEnseignants(document.getElementById('app-view'))">
          ${STATE.enseignants.map((p) => `<option value="${p.id}" ${p.id === pid ? "selected" : ""}>${esc(p.nom_complet)} (${p.nb_creneaux_edt || 0} séances)</option>`).join("")}
        </select>
      </div>
      <button class="btn btn-emerald" onclick="printAdminEdtProf()">🖨️ Imprimer l'Emploi du Temps de ${esc(prof.nom_complet)}</button>
    </div>

    ${classesTenues.length ? `
      <div class="form-grid" style="background:#f8fafc;border:1px solid #cbd5e1;padding:14px;border-radius:10px;margin-bottom:16px;align-items:end;">
        <div class="form-group">
          <label>Jour</label>
          <select id="edt-jour" class="input">
            <option>Lundi</option><option>Mardi</option><option>Mercredi</option>
            <option>Jeudi</option><option>Vendredi</option><option>Samedi</option>
          </select>
        </div>
        <div class="form-group">
          <label>Créneau horaire</label>
          <select id="edt-creneau" class="input">
            ${creneauxTypes.map(([ord, lbl]) => `<option value="${lbl}" data-ord="${ord}">${lbl}</option>`).join("")}
          </select>
        </div>
        <div class="form-group">
          <label>Classe &amp; Matière tenue</label>
          <select id="edt-cm" class="input">
            ${classesTenues.map((ct) => `<option value="${ct.classe_id}_${ct.matiere_id}" data-salle="${esc(ct.salle || '')}">${esc(ct.classe_nom)} — ${esc(ct.matiere_nom)}</option>`).join("")}
          </select>
        </div>
        <div class="form-group">
          <label>Salle</label>
          <input type="text" id="edt-salle" class="input" value="${esc(classesTenues[0]?.salle || '')}" placeholder="Ex: Salle B4" />
        </div>
        <button class="btn btn-primary" onclick="addEdtSlot(${prof.id})">+ Ajouter au planning</button>
      </div>
    ` : `
      <div class="rule-banner">Veuillez d'abord attribuer au moins une classe à <strong>${esc(prof.nom_complet)}</strong> dans l'onglet <em>2. Répartition des Classes</em>.</div>
    `}

    ${renderEdtTableHtml(creneaux, true)}
  `;
}

async function addEdtSlot(profId) {
  const jour = document.getElementById("edt-jour").value;
  const selCr = document.getElementById("edt-creneau");
  const creneau = selCr.value;
  const ordre_creneau = Number(selCr.selectedOptions[0]?.dataset.ord || 1);
  const [cid, mid] = document.getElementById("edt-cm").value.split("_").map(Number);
  const salle = document.getElementById("edt-salle").value.trim();

  try {
    await api("/api/emplois_du_temps", {
      method: "POST",
      body: { enseignant_id: profId, classe_id: cid, matiere_id: mid, jour, creneau, ordre_creneau, salle },
    });
    showToast("Créneau ajouté à l'emploi du temps !");
    renderEnseignants(document.getElementById("app-view"));
  } catch (err) {
    showToast(err.message, true);
  }
}

async function deleteEdtSlot(edtId) {
  await api(`/api/emplois_du_temps/${edtId}`, { method: "DELETE" });
  showToast("Créneau retiré de l'emploi du temps.");
  renderEnseignants(document.getElementById("app-view"));
}

function printAdminEdtProf() {
  const ctx = window._lastAdminEdt;
  if (!ctx) return;
  const spec = [ctx.prof.matiere_1_nom, ctx.prof.matiere_2_nom].filter(Boolean).join(" & ") || ctx.prof.specialite;
  openPrintPreviewModal(
    `Emploi du temps — ${ctx.prof.nom_complet}`,
    buildEmploiDuTempsOfficialHtml(ctx.prof.nom_complet, spec, ctx.creneaux)
  );
}

function openNewProfModal() {
  document.getElementById("form-modal-title").textContent = "Identifier un Nouveau Professeur & Attribuer son Mot de Passe";
  document.getElementById("form-modal-body").innerHTML = `
    <div class="form-grid">
      <div class="form-group">
        <label>Nom complet du professeur *</label>
        <input type="text" id="np-nom" class="input" placeholder="Ex: M. KI Boureima" oninput="document.getElementById('np-user').value=this.value" />
      </div>
      <div class="form-group">
        <label>Nom d'utilisateur (pour se connecter) *</label>
        <input type="text" id="np-user" class="input" placeholder="Ex: M. KI" />
      </div>
      <div class="form-group">
        <label>1ère Matière dispensée *</label>
        <select id="np-m1" class="input">
          ${STATE.matieres.map((m) => `<option value="${m.id}">${esc(m.nom)} (${esc(m.code)})</option>`).join("")}
        </select>
      </div>
      <div class="form-group">
        <label>2ème Matière éventuelle (optionnel)</label>
        <select id="np-m2" class="input">
          <option value="">— Aucune 2ème matière —</option>
          ${STATE.matieres.map((m) => `<option value="${m.id}">${esc(m.nom)} (${esc(m.code)})</option>`).join("")}
        </select>
      </div>
      <div class="form-group">
        <label>Mot de passe / Code personnel attribué *</label>
        <input type="text" id="np-pwd" class="input" placeholder="Provisoire, min. 8 caractères (laisser vide = généré)" />
      </div>
      <div class="form-group">
        <label>Statut administratif</label>
        <select id="np-statut" class="input">
          <option value="Fonctionnaire État">Fonctionnaire de l'État</option>
          <option value="Vacataire APE">Vacataire APE</option>
          <option value="Vacataire Commune">Vacataire Commune</option>
        </select>
      </div>
      <div class="form-group">
        <label>Téléphone</label>
        <input type="text" id="np-tel" class="input" placeholder="+226 70 00 00 00" />
      </div>
      <div class="form-group">
        <label>Taux horaire si vacataire (FCFA/h)</label>
        <input type="number" id="np-taux" class="input" value="0" />
      </div>
    </div>
  `;
  document.getElementById("form-modal-footer").innerHTML = `
    <button class="btn btn-outline" onclick="closeFormModal()">Annuler</button>
    <button class="btn btn-primary" onclick="submitNewProf()">✅ Enregistrer le professeur &amp; son code</button>
  `;
  document.getElementById("form-modal").classList.add("open");
}

async function submitNewProf() {
  const nom = document.getElementById("np-nom").value.trim();
  const nom_utilisateur = document.getElementById("np-user").value.trim() || nom;
  const pwd = document.getElementById("np-pwd").value.trim();
  if (!nom) return showToast("Le nom du professeur est obligatoire.", true);
  if (pwd && pwd.length < 8) return showToast("Le mot de passe provisoire doit contenir au moins 8 caractères (ou laissez vide pour en générer un).", true);

  const res = await api("/api/enseignants", {
    method: "POST",
    body: {
      nom_complet: nom,
      nom_utilisateur,
      matiere_id_1: Number(document.getElementById("np-m1").value),
      matiere_id_2: document.getElementById("np-m2").value ? Number(document.getElementById("np-m2").value) : null,
      mot_de_passe_prof: pwd,
      statut: document.getElementById("np-statut").value,
      telephone: document.getElementById("np-tel").value,
      taux_horaire: Number(document.getElementById("np-taux").value || 0),
      heures_mois: 0,
    },
  });
  closeFormModal();
  STATE.selectedProfId = res.enseignant_id;
  STATE.profSubtab = "repartition";
  if (res.mot_de_passe_provisoire) {
    alert(`Compte créé pour ${nom}.\n\nIdentifiant : ${res.identifiant}\nMot de passe provisoire : ${res.mot_de_passe_provisoire}\n\nRemettez-le en main propre : le professeur devra le changer à sa première connexion.`);
  }
  showToast(`Professeur ${nom} identifié ! Attribuez-lui maintenant ses classes.`);
  renderEnseignants(document.getElementById("app-view"));
}

function openEditProfModal(profId) {
  const p = STATE.enseignants.find((x) => x.id === profId);
  if (!p) return;
  document.getElementById("form-modal-title").textContent = `Modifier les disciplines / infos — ${p.nom_complet}`;
  document.getElementById("form-modal-body").innerHTML = `
    <div class="form-grid">
      <div class="form-group">
        <label>Nom complet *</label>
        <input type="text" id="ep-nom" class="input" value="${esc(p.nom_complet)}" />
      </div>
      <div class="form-group">
        <label>Nom d'utilisateur</label>
        <input type="text" id="ep-user" class="input" value="${esc(p.compte_identifiant || p.nom_utilisateur || p.nom_complet)}" />
      </div>
      <div class="form-group">
        <label>1ère Matière dispensée</label>
        <select id="ep-m1" class="input">
          <option value="">— Choisir —</option>
          ${STATE.matieres.map((m) => `<option value="${m.id}" ${p.matiere_id_1 === m.id ? "selected" : ""}>${esc(m.nom)}</option>`).join("")}
        </select>
      </div>
      <div class="form-group">
        <label>2ème Matière éventuelle</label>
        <select id="ep-m2" class="input">
          <option value="">— Aucune 2ème matière —</option>
          ${STATE.matieres.map((m) => `<option value="${m.id}" ${p.matiere_id_2 === m.id ? "selected" : ""}>${esc(m.nom)}</option>`).join("")}
        </select>
      </div>
      <div class="form-group">
        <label>Statut administratif</label>
        <select id="ep-statut" class="input">
          <option value="Fonctionnaire État" ${p.statut === "Fonctionnaire État" ? "selected" : ""}>Fonctionnaire de l'État</option>
          <option value="Vacataire APE" ${p.statut === "Vacataire APE" ? "selected" : ""}>Vacataire APE</option>
          <option value="Vacataire Commune" ${p.statut === "Vacataire Commune" ? "selected" : ""}>Vacataire Commune</option>
        </select>
      </div>
      <div class="form-group">
        <label>Téléphone</label>
        <input type="text" id="ep-tel" class="input" value="${esc(p.telephone || '')}" />
      </div>
    </div>
  `;
  document.getElementById("form-modal-footer").innerHTML = `
    <button class="btn btn-outline" onclick="closeFormModal()">Annuler</button>
    <button class="btn btn-primary" onclick="submitEditProf(${p.id})">💾 Enregistrer</button>
  `;
  document.getElementById("form-modal").classList.add("open");
}

async function submitEditProf(profId) {
  const p = STATE.enseignants.find((x) => x.id === profId);
  if (!p) return;
  await api(`/api/enseignants/${profId}`, {
    method: "PUT",
    body: {
      ...p,
      nom_complet: document.getElementById("ep-nom").value.trim(),
      nom_utilisateur: document.getElementById("ep-user").value.trim(),
      matiere_id_1: document.getElementById("ep-m1").value ? Number(document.getElementById("ep-m1").value) : null,
      matiere_id_2: document.getElementById("ep-m2").value ? Number(document.getElementById("ep-m2").value) : null,
      statut: document.getElementById("ep-statut").value,
      telephone: document.getElementById("ep-tel").value.trim(),
    },
  });
  closeFormModal();
  showToast("Fiche professeur mise à jour !");
  renderEnseignants(document.getElementById("app-view"));
}

// ==========================================================================
// 5A. MODULE DÉDIÉ : LISTES DES ÉLÈVES & FICHES DE NOTES PAR CLASSE (ALPHABÉTIQUE)
// ==========================================================================
async function renderListesPage(view) {
  await bootstrapApp();
  const trim = getActiveTrimestre();
  const cid = Number(STATE.selectedClasseId || STATE.classes[0]?.id);
  STATE.selectedClasseId = cid;

  const cmRes = await api(`/api/classes/${cid}/matieres`);
  const matieresClasse = cmRes.matieres_classe || [];

  view.innerHTML = `
    <div class="card">
      <div class="card-header">
        <div>
          <div class="card-title">Accès direct aux Listes des Élèves & Fiches de Notes par Classe (6e → Tle)</div>
          <div class="card-subtitle">Cliquez sur une classe ci-dessous pour afficher et imprimer directement sa fiche par ordre alphabétique</div>
        </div>
      </div>
      <div class="card-body">
        <div class="class-pills-bar">
          ${STATE.classes.map((c) => `
            <button class="class-pill ${c.id === cid ? "active" : ""}" onclick="STATE.selectedClasseId=${c.id};STATE.ficheMatiereId=0;renderListesPage(document.getElementById('app-view'))">
              ${esc(c.nom)} (${c.nb_eleves})
            </button>
          `).join("")}
        </div>
        <div id="listes-page-inner">Chargement…</div>
      </div>
    </div>
  `;

  await renderListeVerificationTab(document.getElementById("listes-page-inner"), cid, matieresClasse, trim, true);
}

// ==========================================================================
// 5B. MODULE PHARE : NOTES, VÉRIFICATION & BULLETINS OFFICIELS (CEG DE DIABO)
// ==========================================================================
function centerActiveNotesTab() {
  const tabs = document.querySelector(".notes-tabs");
  const active = tabs?.querySelector(".notes-tab.active");
  if (!tabs || !active || tabs.scrollWidth <= tabs.clientWidth) return;
  tabs.scrollTo({
    left: Math.max(0, active.offsetLeft - (tabs.clientWidth - active.offsetWidth) / 2),
    behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth",
  });
}

function handleNotesTabKeydown(ev) {
  const keys = ["ArrowLeft", "ArrowRight", "Home", "End"];
  if (!keys.includes(ev.key)) return;
  const tabs = [...ev.currentTarget.querySelectorAll(".notes-tab")];
  if (!tabs.length) return;
  const current = Math.max(0, tabs.indexOf(document.activeElement));
  let next = current;
  if (ev.key === "ArrowLeft") next = (current - 1 + tabs.length) % tabs.length;
  if (ev.key === "ArrowRight") next = (current + 1) % tabs.length;
  if (ev.key === "Home") next = 0;
  if (ev.key === "End") next = tabs.length - 1;
  ev.preventDefault();
  window._notesFocusTabId = tabs[next].id;
  tabs[next].click();
}

async function renderNotes(view) {
  const trim = getActiveTrimestre();
  const cid = Number(STATE.selectedClasseId || STATE.classes[0]?.id);
  STATE.selectedClasseId = cid;

  const cmRes = await api(`/api/classes/${cid}/matieres`);
  const matieresClasse = cmRes.matieres_classe || [];
  if (!matieresClasse.some((m) => m.matiere_id === Number(STATE.selectedMatiereId))) {
    const mathM = matieresClasse.find((m) => m.code === "MATH") || matieresClasse[0];
    STATE.selectedMatiereId = mathM ? mathM.matiere_id : 0;
  }

  const notesTabs = [
    ["saisie", "📝", "Saisie", "Saisie des notes"],
    ["liste_verif", "📋", "Vérification", "Liste de classe et fiche de vérification"],
    ["bulletins", "🎓", "Bulletins", "Bulletins de notes officiels"],
    ["controle", "🛡️", "Contrôle", "Assistant de contrôle pédagogique"],
    ["statistiques", "📊", "Statistiques", "Statistiques par matière et par classe"],
    ["conseil_palmares", "🏅", "Palmarès", "Conseil, tableau d'honneur et palmarès"],
    ["examens", "🧭", "Examens", "Examens BEPC, BAC et orientation"],
  ];

  view.innerHTML = `
    <div class="card notes-workspace">
      <div class="subtabs notes-tabs" role="tablist" aria-label="Notes et bulletins" onkeydown="handleNotesTabKeydown(event)">
        ${notesTabs.map(([id, icon, label, fullLabel], idx) => `
          <button type="button" class="subtab notes-tab ${STATE.notesSubtab === id ? "active" : ""}"
            id="notes-tab-${id}" data-tab="${id}" role="tab" aria-selected="${STATE.notesSubtab === id}"
            aria-controls="notes-inner-body" aria-label="${esc(fullLabel)}" tabindex="${STATE.notesSubtab === id ? "0" : "-1"}"
            onclick="STATE.notesSubtab='${id}';renderNotes(document.getElementById('app-view'))">
            <span class="notes-tab-number">${String(idx + 1).padStart(2, "0")}</span>
            <span class="notes-tab-icon" aria-hidden="true">${icon}</span>
            <span>${esc(label)}</span>
          </button>
        `).join("")}
      </div>
      <div class="card-body" id="notes-inner-body" role="tabpanel" aria-labelledby="notes-tab-${esc(STATE.notesSubtab)}">Chargement…</div>
    </div>
  `;

  const inner = document.getElementById("notes-inner-body");
  if (STATE.notesSubtab === "saisie") {
    await renderNotesSaisieTab(inner, cid, matieresClasse, trim);
  } else if (STATE.notesSubtab === "liste_verif") {
    await renderListeVerificationTab(inner, cid, matieresClasse, trim, false);
  } else if (STATE.notesSubtab === "controle" && typeof renderPedagogicalControlTab === "function") {
    await renderPedagogicalControlTab(inner, cid, trim);
  } else if (STATE.notesSubtab === "statistiques" && typeof renderStatistiquesPedagogiquesTab === "function") {
    await renderStatistiquesPedagogiquesTab(inner, cid, trim, false);
  } else if (STATE.notesSubtab === "conseil_palmares" && typeof renderConseilEtPalmaresTab === "function") {
    await renderConseilEtPalmaresTab(inner, cid, trim);
  } else if (STATE.notesSubtab === "examens" && typeof renderExamensEtOrientationTab === "function") {
    await renderExamensEtOrientationTab(inner, cid, trim);
  } else {
    await renderBulletinsClasseTab(inner, cid, trim);
  }

  const focusTabId = window._notesFocusTabId || "";
  window._notesFocusTabId = "";
  requestAnimationFrame(() => {
    centerActiveNotesTab();
    if (focusTabId) document.getElementById(focusTabId)?.focus({ preventScroll: true });
  });
}

async function renderNotesSaisieTab(container, cid, matieresClasse, trim) {
  if (!matieresClasse.length) {
    container.innerHTML = `<p>Aucune matière configurée pour cette classe. Allez dans « Classes & Coefficients ».</p>`;
    return;
  }
  const mid = Number(STATE.selectedMatiereId);
  const g = await api(`/api/notes_grille?classe_id=${cid}&matiere_id=${mid}&trimestre=${trim}`);
  const cfg = g.config;
  const isLocked = Boolean(g.trimestre_verrouille);

  container.innerHTML = `
    ${isLocked ? `
      <div style="background:#fef2f2;border:1px solid #fecaca;color:#991b1b;padding:10px 14px;border-radius:9px;margin-bottom:12px;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;">
        <span>🔒 <strong>Trimestre ${trim} clôturé et verrouillé</strong> ${g.verrouille_par ? `par <em>${esc(g.verrouille_par)}</em> (${esc(g.verrouille_le)})` : ""} — les notes sont protégées en lecture seule.</span>
        ${STATE.user?.role === "DIRECTEUR" ? `<button class="btn btn-sm btn-outline" onclick="toggleTrimestreVerrou(${cid}, ${trim}, false)">🔓 Déverrouiller (Directeur)</button>` : ""}
      </div>
    ` : ""}
    <section class="notes-formula-panel" aria-label="Règles de calcul des moyennes">
      <div class="notes-formula-head">
        <div>
          <span class="notes-formula-icon" aria-hidden="true">⚡</span>
          <div>
            <strong>Calcul automatique CEG de Diabo</strong>
            <span>Les résultats sont actualisés à chaque saisie.</span>
          </div>
        </div>
        <span class="badge badge-green">Temps réel</span>
      </div>
      <div class="notes-formula-main">
        <span>Moyenne /20</span><strong>=</strong><span>(Moyenne des devoirs + Composition)</span><strong>÷ 2</strong>
      </div>
      <div class="notes-rule-chips">
        <span>Sans composition : moyenne des devoirs</span>
        <span><code>AJ</code> : absence ignorée</span>
        <span><code>ANJ</code> : 0/20 retenu</span>
      </div>
      <details class="notes-help">
        <summary>Afficher les autres règles et le contenu du bulletin</summary>
          <p>1 seul devoir = <strong>Moyenne des devoirs</strong>. L'absence non justifiée <strong><code>ANJ</code></strong> maintient <strong>00/20 au diviseur</strong>.</p>
          <p>Sur le bulletin imprimé, seules <strong>Disciplines, Moyenne /20, Coef., Note pondérée, Appréciation, Professeur et Signature</strong> apparaissent.</p>
      </details>
    </section>

    <div class="notes-entry-toolbar">
      <div class="notes-entry-fields">
        <div class="form-group">
          <label for="notes-classe-select">Classe</label>
          <select id="notes-classe-select" class="input" onchange="STATE.selectedClasseId=Number(this.value);renderNotes(document.getElementById('app-view'))">
            ${STATE.classes.map((c) => `<option value="${c.id}" ${c.id === cid ? "selected" : ""}>${esc(c.nom)} (${c.nb_eleves} élèves)</option>`).join("")}
          </select>
        </div>
        <div class="form-group">
          <label for="notes-matiere-select">Matière (Coef. ${g.coefficient})</label>
          <select id="notes-matiere-select" class="input" onchange="STATE.selectedMatiereId=Number(this.value);renderNotes(document.getElementById('app-view'))">
            ${matieresClasse.map((m) => `<option value="${m.matiere_id}" ${m.matiere_id === mid ? "selected" : ""}>${esc(m.matiere_nom)} (Coef. ${m.coefficient})</option>`).join("")}
          </select>
        </div>
        <div class="form-group">
          <label for="cfg-nb-dev">Devoirs ce trimestre</label>
          <select id="cfg-nb-dev" class="input" ${isLocked ? "disabled" : ""} onchange="refreshLiveNotesGrid(${g.coefficient})">
            <option value="1" ${cfg.nb_devoirs === 1 ? "selected" : ""}>1 seul devoir</option>
            <option value="2" ${cfg.nb_devoirs === 2 ? "selected" : ""}>2 devoirs</option>
            <option value="3" ${cfg.nb_devoirs === 3 ? "selected" : ""}>3 devoirs</option>
          </select>
        </div>
        <div class="form-group notes-compo-toggle">
          <label for="cfg-has-compo">
            <input type="checkbox" id="cfg-has-compo" ${isLocked ? "disabled" : ""} ${cfg.has_compo ? "checked" : ""} onchange="refreshLiveNotesGrid(${g.coefficient})" />
            <strong>Composition organisée</strong>
          </label>
        </div>
      </div>
      <div class="notes-entry-actions">
        ${isLocked ? "" : `<button type="button" class="btn btn-primary" onclick="saveNotesGrille(${cid}, ${mid}, ${trim})">💾 Enregistrer</button>`}
        <button type="button" class="btn btn-outline" onclick="STATE.ficheMatiereId=${mid};STATE.notesSubtab='liste_verif';renderNotes(document.getElementById('app-view'))">🖨️ Vérification</button>
      </div>
    </div>

    <div class="notes-grid-heading">
      <div><strong>Grille de saisie</strong><span>${g.lignes.length} élève(s) · Trimestre ${trim}</span></div>
      <span class="badge badge-sky">Coefficient ${g.coefficient}</span>
    </div>
    <div class="table-scroll-hint" aria-hidden="true">Faites glisser le tableau pour voir toutes les colonnes →</div>
    <div class="table-wrap notes-entry-table-wrap">
      <table class="data-table" id="grille-notes-table">
        <thead>
          <tr>
            <th>Nom et Prénoms</th>
            <th id="th-d1">Note 1 /20</th>
            <th id="th-d2">Note 2 /20</th>
            <th id="th-d3">Note 3 /20</th>
            <th id="th-compo">Compo /20</th>
            <th>Disp.</th>
            <th>Moyenne /20</th>
            <th>Note pondérée (×${g.coefficient})</th>
            <th>Appréciation</th>
            <th>Calcul en arrière-plan</th>
          </tr>
        </thead>
        <tbody>
          ${g.lignes.map((ln, idx) => `
            <tr data-eleve-id="${ln.eleve_id}">
              <td><strong>${esc(ln.nom)}</strong> ${esc(ln.prenom)}<div style="font-size:11px;color:#64748b;">Né(e) le ${esc(fmtDateNaissance(ln.date_naissance || ln.date_naissance_fr))} · ${esc(ln.sexe)}</div></td>
              <td class="col-d1"><input type="text" class="note-input inp-d1" ${isLocked ? "disabled" : ""} data-row="${idx}" data-col="0" value="${esc(ln.devoir1)}" placeholder="0-20/AJ/ANJ" aria-label="Note 1 — ${esc(ln.nom)} ${esc(ln.prenom)}" oninput="refreshLiveNotesGrid(${g.coefficient})" /></td>
              <td class="col-d2"><input type="text" class="note-input inp-d2" ${isLocked ? "disabled" : ""} data-row="${idx}" data-col="1" value="${esc(ln.devoir2)}" placeholder="0-20/AJ/ANJ" aria-label="Note 2 — ${esc(ln.nom)} ${esc(ln.prenom)}" oninput="refreshLiveNotesGrid(${g.coefficient})" /></td>
              <td class="col-d3"><input type="text" class="note-input inp-d3" ${isLocked ? "disabled" : ""} data-row="${idx}" data-col="2" value="${esc(ln.devoir3)}" placeholder="0-20/AJ/ANJ" aria-label="Note 3 — ${esc(ln.nom)} ${esc(ln.prenom)}" oninput="refreshLiveNotesGrid(${g.coefficient})" /></td>
              <td class="col-compo"><input type="text" class="note-input inp-compo" ${isLocked ? "disabled" : ""} data-row="${idx}" data-col="3" value="${esc(ln.composition)}" placeholder="0-20/AJ/ANJ" aria-label="Composition — ${esc(ln.nom)} ${esc(ln.prenom)}" oninput="refreshLiveNotesGrid(${g.coefficient})" /></td>
              <td><input type="checkbox" class="inp-disp" ${isLocked ? "disabled" : ""} ${ln.dispense ? "checked" : ""} onchange="refreshLiveNotesGrid(${g.coefficient})" title="Dispensé(e)" aria-label="Dispensé — ${esc(ln.nom)} ${esc(ln.prenom)}" /></td>
              <td><span class="badge badge-blue cell-moy-trim" style="font-size:13px;">—</span></td>
              <td><strong class="cell-points">—</strong></td>
              <td class="cell-appr" style="font-weight:600;">—</td>
              <td style="font-size:11.5px;color:#64748b;" class="cell-detail"></td>
            </tr>
          `).join("")}
        </tbody>
      </table>
    </div>
  `;

  container.querySelectorAll(".note-input").forEach((inp) => {
    inp.addEventListener("keydown", (ev) => {
      const r = Number(inp.dataset.row);
      const c = Number(inp.dataset.col);
      if (ev.key === "Enter" || ev.key === "ArrowDown") {
        ev.preventDefault();
        const nxt = container.querySelector(`.note-input[data-row="${r + 1}"][data-col="${c}"]`);
        if (nxt) { nxt.focus(); nxt.select(); }
      } else if (ev.key === "ArrowUp") {
        ev.preventDefault();
        const prv = container.querySelector(`.note-input[data-row="${r - 1}"][data-col="${c}"]`);
        if (prv) { prv.focus(); prv.select(); }
      }
    });
  });

  refreshLiveNotesGrid(g.coefficient);
}

function refreshLiveNotesGrid(coef) {
  const nbDev = Number(document.getElementById("cfg-nb-dev")?.value || 2);
  const hasCompo = document.getElementById("cfg-has-compo")?.checked ?? true;

  const thD2 = document.getElementById("th-d2");
  const thD3 = document.getElementById("th-d3");
  const thCompo = document.getElementById("th-compo");
  if (thD2) thD2.style.display = nbDev >= 2 ? "" : "none";
  if (thD3) thD3.style.display = nbDev >= 3 ? "" : "none";
  if (thCompo) thCompo.style.display = hasCompo ? "" : "none";

  document.querySelectorAll("#grille-notes-table tbody tr").forEach((tr) => {
    const cD2 = tr.querySelector(".col-d2");
    const cD3 = tr.querySelector(".col-d3");
    const cComp = tr.querySelector(".col-compo");
    if (cD2) cD2.style.display = nbDev >= 2 ? "" : "none";
    if (cD3) cD3.style.display = nbDev >= 3 ? "" : "none";
    if (cComp) cComp.style.display = hasCompo ? "" : "none";

    const i1 = tr.querySelector(".inp-d1");
    const i2 = tr.querySelector(".inp-d2");
    const i3 = tr.querySelector(".inp-d3");
    const ic = tr.querySelector(".inp-compo");
    const disp = Boolean(tr.querySelector(".inp-disp")?.checked);

    [i1, i2, i3, ic].forEach((inp) => {
      if (!inp) return;
      const v = inp.value.trim().toUpperCase();
      inp.classList.toggle("is-aj", v === "AJ" || v === "J");
      inp.classList.toggle("is-anj", v === "ANJ" || v === "N");
    });

    const res = computeDiaboClient(i1?.value || "", i2?.value || "", i3?.value || "", ic?.value || "", nbDev, hasCompo, disp);
    const badgeTrim = tr.querySelector(".cell-moy-trim");
    const apprCell = tr.querySelector(".cell-appr");
    const ptsCell = tr.querySelector(".cell-points");
    const detCell = tr.querySelector(".cell-detail");

    if (res.status === "DISP") {
      if (badgeTrim) { badgeTrim.textContent = "DISP"; badgeTrim.className = "badge badge-slate cell-moy-trim"; }
      if (apprCell) apprCell.textContent = "Dispensé(e)";
    } else if (res.moyTrim !== null) {
      if (badgeTrim) {
        badgeTrim.textContent = fmtNote(res.moyTrim);
        badgeTrim.className = `badge ${res.moyTrim >= 10 ? "badge-green" : "badge-red"} cell-moy-trim`;
      }
      if (apprCell) apprCell.textContent = appreciationAutoClient(res.moyTrim);
    } else {
      if (badgeTrim) { badgeTrim.textContent = "—"; badgeTrim.className = "badge badge-slate cell-moy-trim"; }
      if (apprCell) apprCell.textContent = "—";
    }
    if (ptsCell) ptsCell.textContent = res.moyTrim !== null ? fmtNote(roundSchool(res.moyTrim * coef)) : "—";
    if (detCell) detCell.textContent = res.detail;
  });
}

async function saveNotesGrille(cid, mid, trim) {
  const nbDev = Number(document.getElementById("cfg-nb-dev").value || 2);
  const hasCompo = document.getElementById("cfg-has-compo").checked;
  const lignes = [];
  document.querySelectorAll("#grille-notes-table tbody tr").forEach((tr) => {
    lignes.push({
      eleve_id: Number(tr.dataset.eleveId),
      devoir1: tr.querySelector(".inp-d1").value,
      devoir2: tr.querySelector(".inp-d2").value,
      devoir3: tr.querySelector(".inp-d3").value,
      composition: tr.querySelector(".inp-compo").value,
      dispense: tr.querySelector(".inp-disp").checked,
    });
  });

  await api("/api/notes_grille", {
    method: "POST",
    body: { classe_id: cid, matiere_id: mid, trimestre: trim, nb_devoirs: nbDev, has_compo: hasCompo, lignes },
  });
  showToast("Grille de notes enregistrée avec succès !");
  if (STATE.user?.role === "PROFESSEUR" || STATE.page === "espace_prof") {
    renderEspaceProf(document.getElementById("app-view"));
  } else {
    renderNotes(document.getElementById("app-view"));
  }
}

// ---------- LISTE ALPHABÉTIQUE DE CLASSE & FICHE DE NOTES IMPRIMABLE ----------
async function renderListeVerificationTab(container, cid, matieresClasse, trim, fromDedicatedPage = false) {
  const fMid = Number(STATE.ficheMatiereId || 0);
  const data = await api(`/api/fiche_classe?classe_id=${cid}&matiere_id=${fMid}&trimestre=${trim}`);
  window._lastFicheClasseData = data;
  const refreshFn = fromDedicatedPage ? "renderListesPage(document.getElementById('app-view'))" : "renderNotes(document.getElementById('app-view'))";

  container.innerHTML = `
    <div class="rule-banner">
      <strong>Fiche de notes par ordre alphabétique (${esc(data.classe.nom)}) :</strong>
      Colonnes réglementaires <strong>Nom et prénoms · Date de naissance · Sexe · Note 1 · Note 2 · Note 3 · Compo</strong>.
      Choisissez <em>« Fiche vierge »</em> pour le relevé de notes en classe, ou sélectionnez une matière pour pré-remplir les notes saisies et faire la vérification en classe avec les élèves.
    </div>

    <div style="display:flex;justify-content:space-between;align-items:end;flex-wrap:wrap;gap:12px;margin-bottom:16px;">
      <div style="display:flex;gap:12px;flex-wrap:wrap;align-items:end;">
        <div class="form-group">
          <label>Classe</label>
          <select class="input" onchange="STATE.selectedClasseId=Number(this.value);STATE.ficheMatiereId=0;${refreshFn}">
            ${STATE.classes.map((c) => `<option value="${c.id}" ${c.id === cid ? "selected" : ""}>${esc(c.nom)} (${c.nb_eleves} élèves)</option>`).join("")}
          </select>
        </div>
        <div class="form-group">
          <label>Mode de la fiche (Vierge ou Vérification d'une matière)</label>
          <select class="input" onchange="STATE.ficheMatiereId=Number(this.value);${refreshFn}">
            <option value="0" ${fMid === 0 ? "selected" : ""}>📄 Fiche de notes vierge (colonnes Note 1..Compo vides)</option>
            ${matieresClasse.map((m) => `<option value="${m.matiere_id}" ${m.matiere_id === fMid ? "selected" : ""}>✅ Vérification des notes saisies — ${esc(m.matiere_nom)}</option>`).join("")}
          </select>
        </div>
      </div>

      <div style="display:flex;gap:8px;flex-wrap:wrap;">
        <button class="btn btn-outline" onclick="previewPrintFicheClasse(false)">👁️ Aperçu officiel</button>
        <button class="btn btn-emerald" onclick="previewPrintFicheClasse(true)">
          🖨️ Imprimer directement (${data.eleves.length} élèves)
        </button>
      </div>
    </div>

    <div class="table-wrap">
      <table class="data-table">
        <thead>
          <tr>
            <th>Nom et prénoms</th>
            <th>Date de naissance</th>
            <th>Sexe</th>
            <th style="text-align:center;">Note 1</th>
            <th style="text-align:center;">Note 2</th>
            <th style="text-align:center;">Note 3</th>
            <th style="text-align:center;">Compo</th>
          </tr>
        </thead>
        <tbody>
          ${data.eleves.length ? data.eleves.map((e) => `
            <tr>
              <td><strong>${esc(e.nom)}</strong> ${esc(e.prenom)}</td>
              <td>${esc(fmtDateNaissance(e.date_naissance || e.date_naissance_fr))}</td>
              <td><span class="badge ${e.sexe === 'F' ? 'badge-sky' : 'badge-slate'}">${esc(e.sexe)}</span></td>
              <td style="text-align:center;font-weight:700;">${esc(e.note1 || "")}</td>
              <td style="text-align:center;font-weight:700;">${esc(e.note2 || "")}</td>
              <td style="text-align:center;font-weight:700;">${esc(e.note3 || "")}</td>
              <td style="text-align:center;font-weight:700;">${esc(e.compo || "")}</td>
            </tr>
          `).join("") : `<tr><td colspan="7" style="text-align:center;padding:20px;color:#64748b;">Aucun élève inscrit dans cette classe.</td></tr>`}
        </tbody>
      </table>
    </div>
  `;
}

function buildFicheClassePrintHtml(data) {
  const cl = data.classe;
  const mInfo = data.matiere;
  const trimLbl = data.trimestre === 1 ? "1er Trimestre" : `${data.trimestre}e Trimestre`;
  const ville = STATE.parametres.ville || "Diabo";

  return `
    <div class="official-sheet">
      ${renderOfficialHeaderHtml({ showTopDate: false })}
      <div class="official-doc-title">
        <h2>LISTE DES ÉLÈVES & FICHE DE NOTES — CLASSE DE ${esc(cl.nom)}</h2>
      </div>
      <div style="display:flex;justify-content:space-between;font-size:12px;margin-bottom:8px;border:1px solid #000;padding:6px 10px;">
        <div><strong>Classe :</strong> ${esc(cl.nom)} (${esc(cl.serie)}) &nbsp;|&nbsp; <strong>Effectif :</strong> ${data.eleves.length} élèves</div>
        <div><strong>Discipline :</strong> ${mInfo ? `<strong>${esc(mInfo.matiere_nom)}</strong> (Coef. ${mInfo.coefficient})` : "_________________________"}</div>
        <div><strong>Période :</strong> ${trimLbl}</div>
      </div>
      <div style="font-size:11.5px;margin-bottom:6px;">
        <strong>Professeur :</strong> ${mInfo ? esc(mInfo.prof_nom || "___________________________") : "___________________________"}
      </div>

      <table class="official-table">
        <thead>
          <tr>
            <th style="text-align:left;width:34%;">Nom et prénoms</th>
            <th style="width:14%;">Date de naissance</th>
            <th style="width:6%;">Sexe</th>
            <th style="width:11.5%;">Note 1</th>
            <th style="width:11.5%;">Note 2</th>
            <th style="width:11.5%;">Note 3</th>
            <th style="width:11.5%;">Compo</th>
          </tr>
        </thead>
        <tbody>
          ${data.eleves.map((e) => `
            <tr>
              <td><strong>${esc(e.nom)}</strong> ${esc(e.prenom)}</td>
              <td style="text-align:center;">${esc(fmtDateNaissance(e.date_naissance || e.date_naissance_fr))}</td>
              <td style="text-align:center;">${esc(e.sexe)}</td>
              <td style="text-align:center;font-weight:bold;height:22px;">${esc(e.note1 || "")}</td>
              <td style="text-align:center;font-weight:bold;height:22px;">${esc(e.note2 || "")}</td>
              <td style="text-align:center;font-weight:bold;height:22px;">${esc(e.note3 || "")}</td>
              <td style="text-align:center;font-weight:bold;height:22px;">${esc(e.compo || "")}</td>
            </tr>
          `).join("")}
        </tbody>
      </table>

      <div style="display:flex;justify-content:space-between;margin-top:18px;font-size:12px;">
        <div>Signature du Professeur : ______________________</div>
        <div>${esc(ville)}, le ${dateFr()}</div>
      </div>
    </div>
  `;
}

function previewPrintFicheClasse(autoPrint = false) {
  const data = window._lastFicheClasseData;
  if (!data) return;
  const html = buildFicheClassePrintHtml(data);
  if (autoPrint) {
    openAndPrintImmediately(`Fiche de notes par ordre alphabétique — ${data.classe.nom}`, html);
  } else {
    document.getElementById("print-modal-title").textContent = `Fiche de notes par ordre alphabétique — ${data.classe.nom}`;
    document.getElementById("print-modal-body").innerHTML = html;
    document.getElementById("print-modal").classList.add("open");
  }
}

// ---------- ONGLET 3 : BULLETINS OFFICIELS CONFORMES AU MODÈLE DU CEG DE DIABO ----------
async function renderBulletinsClasseTab(container, cid, trim) {
  const data = await api(`/api/bulletins?classe_id=${cid}&trimestre=${trim}`);
  window._lastBulletinsData = data;
  const st = data.stats_classe;

  container.innerHTML = `
    <div class="bulletins-toolbar">
      <div class="bulletins-context">
        <div class="form-group">
          <label for="bulletins-classe-select">Classe</label>
          <select id="bulletins-classe-select" class="input" onchange="STATE.selectedClasseId=Number(this.value);renderNotes(document.getElementById('app-view'))">
            ${STATE.classes.map((c) => `<option value="${c.id}" ${c.id === cid ? "selected" : ""}>${esc(c.nom)} — ${esc(c.serie)}</option>`).join("")}
          </select>
        </div>
        <div class="bulletins-badges">
          <span class="badge badge-blue">${trim === 1 ? "1er Trimestre" : trim + "e Trimestre"}</span>
          <span class="badge ${data.trimestre_verrouille ? 'badge-red' : 'badge-green'}">${data.trimestre_verrouille ? "🔒 Trimestre clôturé" : "🔓 Saisie ouverte"}</span>
          <span class="badge badge-slate">Moyenne annuelle : (T1 + T2 + T3) / 3</span>
        </div>
      </div>
      <div class="bulletins-actions">
        ${STATE.user?.role === "DIRECTEUR" ? (
          data.trimestre_verrouille
            ? `<button type="button" class="btn btn-outline" onclick="toggleTrimestreVerrou(${cid}, ${trim}, false)">🔓 Déverrouiller la classe</button>`
            : `<button type="button" class="btn btn-danger-soft" onclick="toggleTrimestreVerrou(${cid}, ${trim}, true)">🔒 Clôturer ce trimestre</button>`
        ) : ""}
        <button type="button" class="btn btn-outline" onclick="previewPVConseilClasse()">📋 Procès-Verbal du Conseil</button>
        <button type="button" class="btn btn-outline" onclick="previewBulletinsEtablissement()">🏫 Tout l'établissement</button>
        <button type="button" class="btn btn-emerald" onclick="previewBulletinsClasse(null)">🖨️ Imprimer les ${data.bulletins.length} bulletins</button>
      </div>
    </div>

    <div class="kpi-grid bulletins-kpis" style="margin-bottom:16px;">
      <div class="kpi-card"><div><div class="kpi-label">Moyenne générale de la classe</div><div class="kpi-value">${fmtNote(st.moyenne_classe)} / 20</div></div></div>
      <div class="kpi-card"><div><div class="kpi-label">Plus forte / Plus faible moyenne</div><div class="kpi-value">${fmtNote(st.moyenne_max)} · ${fmtNote(st.moyenne_min)}</div></div></div>
      <div class="kpi-card"><div><div class="kpi-label">Élèves ayant ≥ 10/20</div><div class="kpi-value" style="color:#059669;">${st.nb_moyenne_10} / ${st.evalues} (${fmtNote(st.taux_reussite)}%)</div></div></div>
    </div>

    <div class="bulletin-mobile-list">
      ${data.bulletins.map((b) => `
        <article class="bulletin-mobile-card">
          <div class="bulletin-mobile-top">
            <span class="badge badge-blue">Rang ${esc(b.rang_label)}</span>
            <span class="badge ${b.moyenne !== null && b.moyenne >= 10 ? "badge-green" : "badge-red"} bulletin-mobile-average">${fmtNote(b.moyenne)} / 20</span>
          </div>
          <div class="bulletin-mobile-name">${esc(b.eleve.nom)} ${esc(b.eleve.prenom)}</div>
          <div class="bulletin-mobile-matricule">${esc(b.eleve.matricule)}</div>
          <dl class="bulletin-mobile-details">
            <div><dt>Moyenne annuelle</dt><dd>${b.moyenne_annuelle !== null ? fmtNote(b.moyenne_annuelle) + " (" + esc(b.rang_annuel_label) + ")" : "Au 3e trimestre"}</dd></div>
            <div><dt>Conduite</dt><dd>${esc(b.conduite)}</dd></div>
            <div><dt>Appréciation</dt><dd>${esc(b.appreciation_generale)}</dd></div>
            <div><dt>Note pondérée</dt><dd>${fmtNote(b.total_points)} · Coef. ${b.total_coef}</dd></div>
          </dl>
          <button type="button" class="btn btn-primary" onclick="previewBulletinsClasse(${b.eleve_id})">📄 Voir / Imprimer le bulletin</button>
        </article>
      `).join("")}
    </div>

    <div class="table-wrap bulletins-table-wrap">
      <table class="data-table">
        <thead>
          <tr>
            <th>Rang</th>
            <th>Matricule & Élève</th>
            <th>Total Coef.</th>
            <th>Note pondérée totale</th>
            <th>Moy. Trim. ${trim}</th>
            <th>Moy. Annuelle ((T1+T2+T3)/3)</th>
            <th>Conduite</th>
            <th>Appréciation Générale</th>
            <th>Bulletin Officiel</th>
          </tr>
        </thead>
        <tbody>
          ${data.bulletins.map((b) => `
            <tr>
              <td><span class="badge badge-blue" style="font-size:13px;">${esc(b.rang_label)}</span></td>
              <td><strong>${esc(b.eleve.nom)}</strong> ${esc(b.eleve.prenom)}<div style="font-size:11px;color:#64748b;">${esc(b.eleve.matricule)}</div></td>
              <td>${b.total_coef}</td>
              <td><strong>${fmtNote(b.total_points)}</strong></td>
              <td><span class="badge ${b.moyenne !== null && b.moyenne >= 10 ? "badge-green" : "badge-red"}" style="font-size:13px;">${fmtNote(b.moyenne)} / 20</span></td>
              <td><strong>${b.moyenne_annuelle !== null ? fmtNote(b.moyenne_annuelle) + " (" + esc(b.rang_annuel_label) + ")" : "Au 3e Trim."}</strong></td>
              <td><span class="badge ${b.conduite === 'Bonne' ? 'badge-green' : 'badge-amber'}">${esc(b.conduite)}</span></td>
              <td><strong>${esc(b.appreciation_generale)}</strong></td>
              <td><button class="btn btn-sm btn-primary" onclick="previewBulletinsClasse(${b.eleve_id})">📄 Voir / Imprimer</button></td>
            </tr>
          `).join("")}
        </tbody>
      </table>
    </div>
  `;
}

// CONSTRUCTION EXACTE DU BULLETIN SELON LES DIRECTIVES DU CEG DE DIABO :
// 1) Pas de "Diabo, le..." en haut : placé en bas au-dessus de la signature du Directeur
// 2) Pas de Visa des parents ni Signature du Professeur Principal (seul Le Directeur signe en bas)
// 3) Pas de matière "Conduite / Vie scolaire" dans le tableau des disciplines
// 4) Colonnes exactes : Disciplines | Moyenne /20 | Coef. | Note pondérée | Appréciation | Professeur | Signature
// 5) Pas de rang par matière
// 6) CONDUITE affichée en haut de Distinction / Conseil de classe ('Bonne' si rien n'est signalé)
// 7) Appréciation générale : Faible, Insuffisant, Passable, Bien, Très bien
function buildSingleBulletinHtml(b, classe, stats, trim, params) {
  const trimTitle = trim === 1
    ? "BULLETIN DE NOTES DU PREMIER TRIMESTRE"
    : trim === 2
    ? "BULLETIN DE NOTES DU DEUXIÈME TRIMESTRE"
    : "BULLETIN DE NOTES DU TROISIÈME TRIMESTRE";
  const ville = params.ville || "Diabo";

  return `
    <div class="official-sheet">
      ${renderOfficialHeaderHtml({ showTopDate: false })}
      <div class="official-doc-title">
        <h2>${trimTitle}</h2>
      </div>

      <div style="display:flex;justify-content:space-between;align-items:center;border:1px solid #000;padding:7px 10px;margin-bottom:8px;font-size:12px;">
        <div>
          <div><strong>Nom et Prénoms :</strong> ${esc(b.eleve.nom)} ${esc(b.eleve.prenom)}</div>
          <div><strong>Sexe :</strong> ${esc(b.eleve.sexe)} &nbsp;|&nbsp; <strong>Date de naissance :</strong> ${esc(fmtDateNaissance(b.eleve.date_naissance || b.eleve.date_naissance_fr))} à ${esc(b.eleve.lieu_naissance)}</div>
          <div><strong>Matricule :</strong> ${esc(b.eleve.matricule)} ${b.eleve.iue ? `&nbsp;|&nbsp; <strong>IUE :</strong> ${esc(b.eleve.iue)}` : ""} &nbsp;|&nbsp; <strong>Statut :</strong> ${esc(b.eleve.statut_pedagogique)}</div>
        </div>
        <div style="text-align:right;">
          <div><strong>Classe :</strong> ${esc(classe.nom)} (${esc(classe.serie)})</div>
          <div><strong>Effectif :</strong> ${stats.effectif} élèves</div>
        </div>
      </div>

      <table class="official-table">
        <thead>
          <tr>
            <th style="text-align:left;width:24%;">Disciplines</th>
            <th style="width:11%;">Moyenne /20</th>
            <th style="width:7%;">Coef.</th>
            <th style="width:13%;">Note pondérée</th>
            <th style="width:14%;">Appréciation</th>
            <th style="width:19%;">Professeur</th>
            <th style="width:12%;">Signature</th>
          </tr>
        </thead>
        <tbody>
          ${b.lignes.map((ln) => `
            <tr>
              <td style="font-weight:bold;">${esc(ln.matiere_nom)}</td>
              <td style="text-align:center;font-weight:bold;">${ln.status === "DISP" ? "Dispensé(e)" : fmtNote(ln.moyenne)}</td>
              <td style="text-align:center;">${ln.status === "DISP" ? "—" : ln.coefficient}</td>
              <td style="text-align:center;font-weight:bold;">${ln.status === "DISP" ? "—" : fmtNote(ln.points)}</td>
              <td style="text-align:center;">${esc(ln.appreciation)}</td>
              <td style="font-size:11px;">${esc(ln.prof_nom)}</td>
              <td class="sig-cell"></td>
            </tr>
          `).join("")}
          <tr style="background:#f1f5f9;font-weight:bold;">
            <td style="text-align:right;">TOTAUX${(b.retrait_absences_pts > 0 || b.retrait_indiscipline_pts > 0) ? " (avant retraits)" : ""} :</td>
            <td style="text-align:center;">—</td>
            <td style="text-align:center;">${b.total_coef}</td>
            <td style="text-align:center;">${fmtNote(b.total_points_brut)}</td>
            <td colspan="3"></td>
          </tr>
          ${b.retrait_absences_pts > 0 ? `
          <tr>
            <td style="text-align:right;" colspan="3">Retrait pour absences (${b.retrait_absences_jours} jour(s) non justifié(s) × -0,5 pt) :</td>
            <td style="text-align:center;color:#b91c1c;">- ${fmtNote(b.retrait_absences_pts)}</td>
            <td colspan="3"></td>
          </tr>` : ""}
          ${b.retrait_indiscipline_pts > 0 ? `
          <tr>
            <td style="text-align:right;" colspan="3">Retrait pour indiscipline :</td>
            <td style="text-align:center;color:#b91c1c;">- ${fmtNote(b.retrait_indiscipline_pts)}</td>
            <td colspan="3"></td>
          </tr>` : ""}
          ${(b.retrait_absences_pts > 0 || b.retrait_indiscipline_pts > 0) ? `
          <tr style="background:#f1f5f9;font-weight:bold;">
            <td style="text-align:right;">TOTAL APRÈS RETRAITS (définitif) :</td>
            <td style="text-align:center;">—</td>
            <td style="text-align:center;">${b.total_coef}</td>
            <td style="text-align:center;">${fmtNote(b.total_points)}</td>
            <td colspan="3"></td>
          </tr>` : ""}
        </tbody>
      </table>

      <div style="display:grid;grid-template-columns:1.1fr 0.9fr;gap:10px;margin-top:10px;font-size:12px;">
        <div style="border:1px solid #000;padding:8px 10px;line-height:1.6;">
          <div style="font-size:13.5px;font-weight:bold;">
            MOYENNE TRIMESTRIELLE${(b.retrait_absences_pts > 0 || b.retrait_indiscipline_pts > 0) ? " APRÈS DÉFINITIVE" : ""} : ${fmtNote(b.moyenne)} / 20 &nbsp;—&nbsp; RANG : ${esc(b.rang_label)} sur ${stats.evalues}
          </div>
          ${(b.retrait_absences_pts > 0 || b.retrait_indiscipline_pts > 0) ? `<div style="font-size:11px;color:#64748b;">Moyenne brute avant retraits : ${fmtNote(b.moyenne_brute)} / 20</div>` : ""}
          <div>Moyenne de la classe : <strong>${fmtNote(stats.moyenne_classe)} / 20</strong> &nbsp;|&nbsp; Max : <strong>${fmtNote(stats.moyenne_max)}</strong> &nbsp;|&nbsp; Min : <strong>${fmtNote(stats.moyenne_min)}</strong></div>
          ${trim > 1 ? `<div>Rappel : T1 = <strong>${fmtNote(b.moy_t1)}</strong> ${trim === 3 ? `&nbsp;|&nbsp; T2 = <strong>${fmtNote(b.moy_t2)}</strong> &nbsp;|&nbsp; T3 = <strong>${fmtNote(b.moy_t3)}</strong>` : ""}</div>` : ""}
          ${trim === 3 ? `<div style="margin-top:3px;font-weight:bold;">MOYENNE ANNUELLE (${esc(b.formule_annuelle_label)}) : ${fmtNote(b.moyenne_annuelle)} / 20 &nbsp;(${esc(b.rang_annuel_label)}) — ${esc(b.decision_conseil)}</div>` : ""}
        </div>

        <div style="border:1px solid #000;padding:8px 10px;line-height:1.65;">
          <div><strong>CONDUITE :</strong> <strong>${esc(b.conduite)}</strong></div>
          <div><strong>Distinction / Conseil de classe :</strong> ${esc(b.mention)}</div>
          <div><strong>Appréciation générale :</strong> <strong>${esc(b.appreciation_generale)}</strong></div>
        </div>
      </div>

      <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:8px;font-size:12px;">
        <div style="border:1px solid #000;padding:6px 10px;">
          <strong>BILAN LITTÉRATURE</strong> (${b.bilan_litteraire.nb_matieres} matière(s), coef. ${b.bilan_litteraire.total_coef}) :
          <strong>${fmtNote(b.bilan_litteraire.moyenne)} / 20</strong>
        </div>
        <div style="border:1px solid #000;padding:6px 10px;">
          <strong>BILAN SCIENTIFIQUE</strong> (${b.bilan_scientifique.nb_matieres} matière(s), coef. ${b.bilan_scientifique.total_coef}) :
          <strong>${fmtNote(b.bilan_scientifique.moyenne)} / 20</strong>
        </div>
      </div>

      <div style="display:flex;justify-content:flex-end;margin-top:18px;font-size:12px;">
        <div style="width:42%;text-align:center;">
          <div style="margin-bottom:4px;">${esc(ville)}, le ${dateFr()}</div>
          <div style="font-weight:bold;">${esc(params.chef_etablissement_titre || "Le Directeur")}</div>
          <div style="height:54px;"></div>
          ${params.chef_etablissement_nom ? `<div style="font-weight:bold;">${esc(params.chef_etablissement_nom)}</div>` : ""}
        </div>
      </div>
    </div>
  `;
}

function previewBulletinsClasse(onlyEleveId = null) {
  const data = window._lastBulletinsData;
  if (!data) return;
  const list = onlyEleveId ? data.bulletins.filter((b) => b.eleve_id === onlyEleveId) : data.bulletins;
  if (!list.length) return showToast("Aucun bulletin à afficher.", true);

  document.getElementById("print-modal-title").textContent = onlyEleveId
    ? `Bulletin officiel — ${list[0].eleve.nom} ${list[0].eleve.prenom}`
    : `Lot complet des Bulletins — ${data.classe.nom} (${list.length} élèves)`;
  document.getElementById("print-modal-body").innerHTML = list
    .map((b) => buildSingleBulletinHtml(b, data.classe, data.stats_classe, data.trimestre, data.parametres))
    .join("");
  document.getElementById("print-modal").classList.add("open");
}

async function previewBulletinsEtablissement() {
  const trim = getActiveTrimestre();
  const trimLabel = trim === 1 ? "1er trimestre" : `${trim}e trimestre`;
  let data;
  try {
    data = await api(`/api/bulletins_etablissement?trimestre=${trim}`);
  } catch (err) {
    return showToast(err.message, true);
  }
  if (!data.total_eleves) {
    return showToast(`Aucun bulletin calculable pour le ${trimLabel} dans l'établissement.`, true);
  }
  const confirmMsg = `Générer les bulletins de tout l'établissement — ${trimLabel}\n\n`
    + `${data.total_eleves} élève(s) dans ${data.total_classes} classe(s) : environ ${data.total_eleves} page(s) A4.\n\n`
    + `Continuer ?`;
  if (!confirm(confirmMsg)) return;
  document.getElementById("print-modal-title").textContent = `Bulletins de tout l'établissement — ${trimLabel} (${data.total_eleves} élèves · ${data.total_classes} classes)`;
  document.getElementById("print-modal-body").innerHTML = data.classes
    .map((cl) => cl.bulletins.map((b) => buildSingleBulletinHtml(b, cl.classe, cl.stats_classe, data.trimestre, cl.parametres)).join(""))
    .join("");
  document.getElementById("print-modal").classList.add("open");
}

function previewPVConseilClasse() {
  const data = window._lastBulletinsData;
  if (!data) return;
  const st = data.stats_classe;
  const ville = data.parametres.ville || "Diabo";
  document.getElementById("print-modal-title").textContent = `Procès-Verbal du Conseil de Classe — ${data.classe.nom}`;
  document.getElementById("print-modal-body").innerHTML = `
    <div class="official-sheet">
      ${renderOfficialHeaderHtml({ showTopDate: false })}
      <div class="official-doc-title">
        <h2>PROCÈS-VERBAL DU CONSEIL DE CLASSE — ${esc(data.classe.nom)} (${data.trimestre === 1 ? "1er" : data.trimestre + "e"} TRIMESTRE)</h2>
      </div>
      <p style="font-size:12px;margin-bottom:8px;">
        <strong>Effectif :</strong> ${st.effectif} &nbsp;|&nbsp; <strong>Évalués :</strong> ${st.evalues} &nbsp;|&nbsp;
        <strong>Moyenne de la classe :</strong> ${fmtNote(st.moyenne_classe)}/20 &nbsp;|&nbsp;
        <strong>Taux de moyenne ≥ 10/20 :</strong> ${fmtNote(st.taux_reussite)}% (${st.nb_moyenne_10}/${st.evalues})
      </p>
      <table class="official-table">
        <thead>
          <tr><th>Rang</th><th>Matricule</th><th>Nom & Prénoms</th><th>Sexe</th><th>Moy. Trim.</th><th>Conduite</th><th>Appréciation Générale</th><th>Distinction / Conseil</th></tr>
        </thead>
        <tbody>
          ${data.bulletins.map((b) => `
            <tr>
              <td style="text-align:center;font-weight:bold;">${esc(b.rang_label)}</td>
              <td>${esc(b.eleve.matricule)}</td>
              <td><strong>${esc(b.eleve.nom)}</strong> ${esc(b.eleve.prenom)}</td>
              <td style="text-align:center;">${esc(b.sexe)}</td>
              <td style="text-align:center;font-weight:bold;">${fmtNote(b.moyenne)}</td>
              <td style="text-align:center;">${esc(b.conduite)}</td>
              <td style="text-align:center;">${esc(b.appreciation_generale)}</td>
              <td>${esc(b.mention)}</td>
            </tr>
          `).join("")}
        </tbody>
      </table>
      <div style="display:flex;justify-content:flex-end;margin-top:24px;font-size:12px;">
        <div style="text-align:center;width:40%;">
          <div>${esc(ville)}, le ${dateFr()}</div>
          <div style="font-weight:bold;margin-top:4px;">${esc(data.parametres.chef_etablissement_titre || "Le Directeur")}</div>
        </div>
      </div>
    </div>
  `;
  document.getElementById("print-modal").classList.add("open");
}

// ==========================================================================
// 6. MODULE VIE SCOLAIRE & SIGNALEMENT DE CONDUITE
// ==========================================================================
async function renderVieScolaire(view) {
  const trim = getActiveTrimestre();
  const cid = Number(STATE.selectedClasseId || STATE.classes[0]?.id);
  STATE.selectedClasseId = cid;
  const res = await api(`/api/vie_scolaire?classe_id=${cid}&trimestre=${trim}`);

  view.innerHTML = `
    <div class="card">
      <div class="card-header">
        <div>
          <div class="card-title">Vie Scolaire, Assiduité & Conduite — Trimestre ${trim}</div>
          <div class="card-subtitle">La Conduite n'est pas une matière : elle s'affiche automatiquement à <strong>« Bonne »</strong> sur le bulletin lorsque rien n'est signalé ici</div>
        </div>
        <div style="display:flex;gap:10px;align-items:center;">
          <select class="input" onchange="STATE.selectedClasseId=Number(this.value);renderVieScolaire(document.getElementById('app-view'))">
            ${STATE.classes.map((c) => `<option value="${c.id}" ${c.id === cid ? "selected" : ""}>${esc(c.nom)}</option>`).join("")}
          </select>
          <button class="btn btn-primary" onclick="saveVieScolaire(${trim})">💾 Enregistrer Vie Scolaire</button>
        </div>
      </div>
      <div class="table-wrap">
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
                <td><strong>${esc(l.nom)}</strong> ${esc(l.prenom)}<div style="font-size:11px;color:#64748b;">${esc(l.matricule)}</div></td>
                <td><input type="number" class="input vs-aj" style="width:74px;" min="0" value="${l.absences_justifiees_h}" /></td>
                <td><input type="number" class="input vs-anj" style="width:74px;" min="0" value="${l.absences_non_justifiees_h}" /></td>
                <td><input type="number" class="input vs-ret" style="width:70px;" min="0" value="${l.retards}" /></td>
                <td>
                  <select class="input vs-statut">
                    <option value="RAS" ${l.conduite_statut === "RAS" ? "selected" : ""}>Rien à signaler (Bonne)</option>
                    <option value="Passable" ${l.conduite_statut === "Passable" ? "selected" : ""}>Passable</option>
                    <option value="Médiocre (Avertissement)" ${l.conduite_statut.includes("Médiocre") ? "selected" : ""}>Médiocre (Avertissement)</option>
                    <option value="Mauvaise (Blâme)" ${l.conduite_statut.includes("Mauvaise") ? "selected" : ""}>Mauvaise (Blâme)</option>
                  </select>
                </td>
                <td><input type="text" class="input vs-sanc" value="${esc(l.sanctions)}" placeholder="Néant (aucun signalement)" /></td>
                <td><span class="badge ${l.conduite_bulletin === 'Bonne' ? 'badge-green' : 'badge-amber'}">${esc(l.conduite_bulletin)}</span></td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      </div>
    </div>
  `;
}

async function toggleTrimestreVerrou(cid, trim, lock) {
  const msg = lock
    ? `Confirmer la clôture et le verrouillage des notes du Trimestre ${trim} pour cette classe ?`
    : `Déverrouiller la saisie des notes du Trimestre ${trim} pour cette classe ?`;
  if (!confirm(msg)) return;
  await api("/api/trimestre_verrou", {
    method: "POST",
    body: { classe_id: cid, trimestre: trim, verrouille: lock },
  });
  showToast(lock ? "Trimestre clôturé et verrouillé !" : "Trimestre déverrouillé !");
  renderCurrentPage();
}

async function saveVieScolaire(trim) {
  const lignes = [];
  document.querySelectorAll("#vs-table tbody tr").forEach((tr) => {
    lignes.push({
      eleve_id: Number(tr.dataset.eleveId),
      absences_justifiees_h: Number(tr.querySelector(".vs-aj").value || 0),
      absences_non_justifiees_h: Number(tr.querySelector(".vs-anj").value || 0),
      retards: Number(tr.querySelector(".vs-ret").value || 0),
      conduite_statut: tr.querySelector(".vs-statut").value,
      sanctions: tr.querySelector(".vs-sanc").value,
    });
  });
  await api("/api/vie_scolaire", { method: "POST", body: { classe_id: STATE.selectedClasseId, trimestre: trim, lignes } });
  showToast("Vie scolaire enregistrée !");
  renderVieScolaire(document.getElementById("app-view"));
}

// ==========================================================================
// 7. MODULE CAISSE DE L'ÉTABLISSEMENT & PAIE (FCFA)
// ==========================================================================
function centerActiveCaisseTab() {
  const tabs = document.querySelector(".caisse-tabs");
  const active = tabs?.querySelector(".caisse-tab.active");
  if (!tabs || !active || tabs.scrollWidth <= tabs.clientWidth) return;
  tabs.scrollTo({
    left: Math.max(0, active.offsetLeft - (tabs.clientWidth - active.offsetWidth) / 2),
    behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth",
  });
}

function handleCaisseTabKeydown(ev) {
  const keys = ["ArrowLeft", "ArrowRight", "Home", "End"];
  if (!keys.includes(ev.key)) return;
  const tabs = [...ev.currentTarget.querySelectorAll(".caisse-tab")];
  if (!tabs.length) return;
  const current = Math.max(0, tabs.indexOf(document.activeElement));
  let next = current;
  if (ev.key === "ArrowLeft") next = (current - 1 + tabs.length) % tabs.length;
  if (ev.key === "ArrowRight") next = (current + 1) % tabs.length;
  if (ev.key === "Home") next = 0;
  if (ev.key === "End") next = tabs.length - 1;
  ev.preventDefault();
  window._caisseFocusTabId = tabs[next].id;
  tabs[next].click();
}

async function renderCaisse(view) {
  const [caisseRes, elRes] = await Promise.all([api("/api/caisse"), api("/api/eleves")]);
  STATE.eleves = elRes.eleves || [];
  window._lastCaisseData = caisseRes;

  const paiementsActifs = caisseRes.paiements.filter((p) => !p.annule);
  const depensesActives = caisseRes.depenses.filter((d) => !d.annule);
  const totalEncaisse = paiementsActifs.reduce((s, p) => s + p.montant, 0);
  const totalDepenses = depensesActives.reduce((s, d) => s + d.montant, 0);
  const impayes = STATE.eleves.filter((e) => e.statut_actif === "Actif" && e.reste_a_payer > 0);
  const totalReste = impayes.reduce((s, e) => s + (e.reste_a_payer || 0), 0);
  const caisseTabs = [
    ["encaissement", "💳", "Encaisser", "Encaisser et consulter les reçus"],
    ["relances", "🔔", `Relances (${impayes.length})`, "Relances des impayés"],
    ["depenses", "📤", "Dépenses", "Dépenses de fonctionnement"],
    ["vacataires", "👨‍🏫", "Vacataires", "Paie des vacataires"],
    ["audit", "🛡️", "Audit", "Journal d'audit financier"],
    ["clotures", "🔒", "Clôtures", "Clôtures financières"],
  ];

  view.innerHTML = `
    <div class="kpi-grid caisse-kpis">
      <div class="kpi-card kpi-emerald"><div><div class="kpi-label">Encaissé validé</div><div class="kpi-value finance-money" style="color:#10B981;">${fmtFCFA(totalEncaisse)}</div><div class="kpi-sub">${paiementsActifs.length} reçu(s) actif(s)</div></div><div class="kpi-icon" style="color:#6EE7B7;border-color:rgba(16,185,129,0.4);background:rgba(16,185,129,0.15);">💳</div></div>
      <div class="kpi-card kpi-amber"><div><div class="kpi-label">Dépenses validées</div><div class="kpi-value finance-money" style="color:#F87171;">${fmtFCFA(totalDepenses)}</div><div class="kpi-sub">${depensesActives.length} pièce(s) active(s)</div></div><div class="kpi-icon" style="color:#FCA5A5;border-color:rgba(239,68,68,0.4);background:rgba(239,68,68,0.12);">📤</div></div>
      <div class="kpi-card"><div><div class="kpi-label">Solde net en caisse</div><div class="kpi-value finance-money">${fmtFCFA(totalEncaisse - totalDepenses)}</div><div class="kpi-sub">Recettes − dépenses</div></div><div class="kpi-icon">🏦</div></div>
      <div class="kpi-card kpi-amber"><div><div class="kpi-label">Dossiers à recouvrer</div><div class="kpi-value" style="color:#F59E0B;">${impayes.length} élève(s)</div><div class="kpi-sub">${fmtFCFA(totalReste)} restant(s)</div></div><div class="kpi-icon" style="color:#FCD34D;border-color:rgba(245,158,11,0.4);background:rgba(245,158,11,0.15);">🔔</div></div>
    </div>

    <div class="card caisse-workspace">
      <div class="subtabs caisse-tabs" role="tablist" aria-label="Caisse et trésorerie" onkeydown="handleCaisseTabKeydown(event)">
        ${caisseTabs.map(([id, icon, label, fullLabel], idx) => `
          <button type="button" class="subtab caisse-tab ${STATE.caisseSubtab === id ? "active" : ""}"
            id="caisse-tab-${id}" data-tab="${id}" role="tab" aria-selected="${STATE.caisseSubtab === id}"
            aria-controls="caisse-inner" aria-label="${esc(fullLabel)}" tabindex="${STATE.caisseSubtab === id ? "0" : "-1"}"
            onclick="STATE.caisseSubtab='${id}';navigateTo('caisse')">
            <span class="caisse-tab-number">${String(idx + 1).padStart(2, "0")}</span>
            <span class="caisse-tab-icon" aria-hidden="true">${icon}</span><span>${esc(label)}</span>
          </button>
        `).join("")}
      </div>
      <div class="card-body" id="caisse-inner" role="tabpanel" aria-labelledby="caisse-tab-${esc(STATE.caisseSubtab)}"></div>
    </div>
  `;

  const inner = document.getElementById("caisse-inner");
  const actEleves = STATE.eleves.filter((e) => e.statut_actif === "Actif");

  if (STATE.caisseSubtab === "encaissement") {
    inner.innerHTML = `
      <div class="grid-2 caisse-entry-grid">
        <section class="payment-panel">
          <div class="payment-panel-head">
            <div>
              <span class="payment-panel-icon" aria-hidden="true">💳</span>
              <div><h3>Nouveau versement</h3><p>Le reçu officiel sera créé après validation.</p></div>
            </div>
            <span class="badge badge-sky">FCFA</span>
          </div>
          <div class="form-group payment-student-field">
            <label for="pay-eleve">Élève concerné *</label>
            <select id="pay-eleve" class="input" onchange="updatePayEleveInfo()">
              ${actEleves.map((e) => `<option value="${e.id}" data-reste="${e.reste_a_payer}" data-du="${e.total_frais_du}" data-paye="${e.total_paye}">${esc(e.nom)} ${esc(e.prenom)} (${esc(e.classe_nom)}) — Reste: ${fmtFCFA(e.reste_a_payer)}</option>`).join("")}
            </select>
          </div>
          <div id="pay-eleve-banner" class="payment-student-summary"></div>
          <div class="payment-form-grid">
            <div class="form-group">
              <label for="pay-montant">Montant reçu (FCFA) *</label>
              <input type="number" id="pay-montant" class="input payment-amount" value="5000" min="100" />
            </div>
            <div class="form-group">
              <label for="pay-date">Date du paiement</label>
              <input type="date" id="pay-date" class="input" value="${new Date().toISOString().slice(0, 10)}" />
            </div>
            <div class="form-group">
              <label for="pay-mode">Mode de règlement</label>
              <select id="pay-mode" class="input">
                <option value="Espèces">Espèces</option>
                <option value="Orange Money">Orange Money</option>
                <option value="Moov Money">Moov Money</option>
                <option value="Wave">Wave</option>
                <option value="Chèque / Banque">Chèque / Banque</option>
              </select>
            </div>
            <div class="form-group">
              <label for="pay-ref">Référence transaction / chèque</label>
              <input type="text" id="pay-ref" class="input" placeholder="Optionnel (ex: ID Orange Money)" />
            </div>
          </div>
          <div class="form-group payment-label-field">
            <label for="pay-libelle">Libellé sur le reçu</label>
            <input type="text" id="pay-libelle" class="input" value="Règlement Frais scolaires & Cotisation APE" />
          </div>
          <button type="button" class="btn btn-emerald payment-submit" onclick="submitPaiementCaisse()">
            ✅ Enregistrer et créer le reçu officiel
          </button>
        </section>

        <section class="receipts-panel">
          <div class="receipts-panel-head">
            <div><h3>Reçus émis</h3><span>${caisseRes.paiements.length} opération(s) dans le registre</span></div>
            <button type="button" class="btn btn-sm btn-outline" onclick="previewEcoDeuxRecusParA4()">🍃 Planche Éco-Papier (2 reçus / A4)</button>
          </div>
          <div class="receipt-mobile-list">
            ${caisseRes.paiements.map((p) => `
              <article class="finance-mobile-card ${p.annule ? "is-cancelled" : ""}">
                <div class="finance-mobile-card-top">
                  <span class="badge ${p.annule ? "badge-red" : "badge-blue"}">${esc(p.numero_recu)}</span>
                  <strong class="finance-mobile-amount">${fmtFCFA(p.montant)}</strong>
                </div>
                <div class="finance-mobile-person">${esc(p.nom)} ${esc(p.prenom)}</div>
                <div class="finance-mobile-meta">${esc(p.date_paiement)} · ${esc(p.classe_nom)} · ${esc(p.mode_paiement)}</div>
                ${p.annule
                  ? `<div class="finance-mobile-cancel">Annulé : ${esc(p.motif_annulation)}</div>`
                  : `<div class="finance-mobile-actions"><button type="button" class="btn btn-outline" onclick="previewRecuById(${p.id})">🖨️ Voir le reçu</button><button type="button" class="btn btn-danger-soft" onclick="annulerRecuPrompt(${p.id})">Annuler</button></div>`}
              </article>
            `).join("")}
          </div>
          <div class="table-wrap receipts-table-wrap">
            <table class="data-table">
              <thead>
                <tr><th>N° Reçu</th><th>Date</th><th>Élève</th><th>Montant</th><th>Actions</th></tr>
              </thead>
              <tbody>
                ${caisseRes.paiements.map((p) => `
                  <tr style="${p.annule ? 'opacity:0.5;text-decoration:line-through;' : ''}">
                    <td><span class="badge ${p.annule ? 'badge-red' : 'badge-blue'}">${esc(p.numero_recu)}</span></td>
                    <td>${esc(p.date_paiement)}</td>
                    <td><strong>${esc(p.nom)} ${esc(p.prenom)}</strong><div style="font-size:11px;color:#64748b;">${esc(p.classe_nom)} · ${esc(p.mode_paiement)}</div></td>
                    <td><strong style="color:#059669;">${fmtFCFA(p.montant)}</strong></td>
                    <td>
                      ${p.annule
                        ? `<span class="badge badge-red">Annulé : ${esc(p.motif_annulation)}</span>`
                        : `<button class="btn btn-sm btn-outline" onclick="previewRecuById(${p.id})">🖨️ Reçu</button>
                           <button class="btn btn-sm btn-danger-soft" onclick="annulerRecuPrompt(${p.id})">Annuler</button>`
                      }
                    </td>
                  </tr>
                `).join("")}
              </tbody>
            </table>
          </div>
        </section>
      </div>
    `;
    updatePayEleveInfo();
  } else if (STATE.caisseSubtab === "relances") {
    inner.innerHTML = `
      <div class="relances-header">
        <div><h3>Relances financières</h3><p>${impayes.length} dossier(s) non soldé(s) · ${fmtFCFA(totalReste)} à recouvrer</p></div>
        <div class="relances-actions">
          <button type="button" class="btn btn-emerald" onclick="exportIntendanceRelancesSmsCsv()">📲 Exporter SMS / WhatsApp (.csv)</button>
          <button type="button" class="btn btn-primary" onclick="previewBilletsRelance()">🖨️ Imprimer les ${impayes.length} billets</button>
        </div>
      </div>
      <div class="relance-mobile-list">
        ${impayes.map((e) => `
          <article class="finance-mobile-card">
            <div class="finance-mobile-card-top"><span class="badge badge-sky">${esc(e.classe_nom)}</span><strong class="finance-mobile-due">${fmtFCFA(e.reste_a_payer)}</strong></div>
            <div class="finance-mobile-person">${esc(e.nom)} ${esc(e.prenom)}</div>
            <div class="finance-mobile-meta">${esc(e.matricule)}</div>
            <div class="finance-mobile-parent">${esc(e.parent_nom)} · ${esc(e.parent_telephone)}</div>
            <dl class="finance-mobile-details">
              <div><dt>Total dû</dt><dd>${fmtFCFA(e.total_frais_du)}</dd></div>
              <div><dt>Déjà payé</dt><dd class="is-paid">${fmtFCFA(e.total_paye)}</dd></div>
            </dl>
            <button type="button" class="btn btn-emerald finance-mobile-main-action" onclick="openQuickPaymentModal(${e.id})">💳 Encaisser maintenant</button>
          </article>
        `).join("")}
      </div>
      <div class="table-wrap relances-table-wrap">
        <table class="data-table">
          <thead><tr><th>Matricule</th><th>Élève</th><th>Classe</th><th>Parent & Tél.</th><th>Total Dû</th><th>Déjà Payé</th><th>Reste à Payer</th><th>Action</th></tr></thead>
          <tbody>
            ${impayes.map((e) => `
              <tr>
                <td>${esc(e.matricule)}</td>
                <td><strong>${esc(e.nom)} ${esc(e.prenom)}</strong></td>
                <td>${esc(e.classe_nom)}</td>
                <td>${esc(e.parent_nom)} (${esc(e.parent_telephone)})</td>
                <td>${fmtFCFA(e.total_frais_du)}</td>
                <td style="color:#059669;">${fmtFCFA(e.total_paye)}</td>
                <td><span class="badge badge-amber">${fmtFCFA(e.reste_a_payer)}</span></td>
                <td><button class="btn btn-sm btn-emerald" onclick="openQuickPaymentModal(${e.id})">💳 Encaisser</button></td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      </div>
    `;
  } else if (STATE.caisseSubtab === "depenses") {
    inner.innerHTML = `
      <section class="expense-form-panel">
        <div class="finance-section-heading"><div><h3>Nouvelle dépense</h3><p>Renseignez la pièce et son bénéficiaire.</p></div><span class="badge badge-slate">Fonctionnement</span></div>
        <div class="expense-form-grid">
          <div class="form-group">
            <label for="dep-cat">Catégorie</label>
            <select id="dep-cat" class="input">
              <option>Pédagogie & Fournitures</option>
              <option>Examens & Devoirs</option>
              <option>Entretien & Réparations</option>
              <option>Eau / Électricité / Communication</option>
              <option>Activités APE & Divers</option>
            </select>
          </div>
          <div class="form-group">
            <label for="dep-des">Désignation de la dépense *</label>
            <input type="text" id="dep-des" class="input" placeholder="Ex: Rames papier A4 composition..." />
          </div>
          <div class="form-group">
            <label for="dep-ben">Bénéficiaire / Fournisseur</label>
            <input type="text" id="dep-ben" class="input" placeholder="Nom du fournisseur" />
          </div>
          <div class="form-group">
            <label for="dep-mnt">Montant (FCFA) *</label>
            <input type="number" id="dep-mnt" class="input" placeholder="15000" />
          </div>
          <button type="button" class="btn btn-primary expense-submit" onclick="submitDepense()">+ Enregistrer dépense</button>
        </div>
      </section>

      <div class="expense-mobile-list">
        ${caisseRes.depenses.map((d) => `
          <article class="finance-mobile-card">
            <div class="finance-mobile-card-top"><span class="badge badge-slate">${esc(d.reference_piece)}</span><strong class="finance-mobile-expense">${fmtFCFA(d.montant)}</strong></div>
            <div class="finance-mobile-person">${esc(d.designation)}</div>
            <div class="finance-mobile-meta">${esc(d.date_depense)} · ${esc(d.categorie)}</div>
            <div class="finance-mobile-parent">${esc(d.beneficiaire)}</div>
          </article>
        `).join("")}
      </div>
      <div class="table-wrap expenses-table-wrap">
        <table class="data-table">
          <thead><tr><th>Réf. Pièce</th><th>Date</th><th>Catégorie</th><th>Désignation</th><th>Bénéficiaire</th><th>Montant</th></tr></thead>
          <tbody>
            ${caisseRes.depenses.map((d) => `
              <tr>
                <td><span class="badge badge-slate">${esc(d.reference_piece)}</span></td>
                <td>${esc(d.date_depense)}</td>
                <td>${esc(d.categorie)}</td>
                <td><strong>${esc(d.designation)}</strong></td>
                <td>${esc(d.beneficiaire)}</td>
                <td><strong style="color:#dc2626;">${fmtFCFA(d.montant)}</strong></td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      </div>
    `;
  } else if (STATE.caisseSubtab === "vacataires") {
    const vacs = (caisseRes.vacataires || STATE.enseignants || []).filter((p) => p.taux_horaire > 0 || (p.statut || "").includes("Vacataire"));
    const totalVac = vacs.reduce((s, p) => s + p.taux_horaire * p.heures_mois, 0);
    inner.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;">
        <div>Total mensuel des vacations à verser : <strong style="color:#059669;font-size:16px;">${fmtFCFA(totalVac)}</strong></div>
        <button class="btn btn-primary" onclick="previewEtatVacataires()">🖨️ État d'Émargement des Vacataires</button>
      </div>
      <div class="table-wrap">
        <table class="data-table">
          <thead><tr><th>Matricule</th><th>Enseignant</th><th>Statut</th><th>Spécialité</th><th>Taux Horaire</th><th>Heures effectuées</th><th>Net à payer</th></tr></thead>
          <tbody>
            ${vacs.map((v) => `
              <tr>
                <td>${esc(v.matricule)}</td>
                <td><strong>${esc(v.nom_complet)}</strong></td>
                <td><span class="badge badge-amber">${esc(v.statut)}</span></td>
                <td>${esc(v.specialite)}</td>
                <td>${fmtFCFA(v.taux_horaire)}/h</td>
                <td><strong>${v.heures_mois} h</strong></td>
                <td><strong style="color:#059669;">${fmtFCFA(v.taux_horaire * v.heures_mois)}</strong></td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      </div>
    `;
  } else if (STATE.caisseSubtab === "clotures" && typeof renderCloturesFinancieresTab === "function") {
    await renderCloturesFinancieresTab(inner);
  } else {
    inner.innerHTML = `
      <div class="table-wrap">
        <table class="data-table">
          <thead><tr><th>Horodatage</th><th>Acteur</th><th>Opération</th><th>Détails enregistrés</th></tr></thead>
          <tbody>
            ${caisseRes.audit.map((a) => `
              <tr>
                <td style="font-size:12px;color:#64748b;">${esc(a.horodatage)}</td>
                <td><strong>${esc(a.utilisateur)}</strong></td>
                <td><span class="badge badge-blue">${esc(a.action)}</span></td>
                <td>${esc(a.details)}</td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      </div>
    `;
  }

  const focusTabId = window._caisseFocusTabId || "";
  window._caisseFocusTabId = "";
  requestAnimationFrame(() => {
    centerActiveCaisseTab();
    if (focusTabId) document.getElementById(focusTabId)?.focus({ preventScroll: true });
  });
}

function updatePayEleveInfo() {
  const sel = document.getElementById("pay-eleve");
  const ban = document.getElementById("pay-eleve-banner");
  if (!sel || !ban) return;
  const opt = sel.selectedOptions[0];
  if (!opt) return;
  const reste = Number(opt.dataset.reste || 0);
  ban.innerHTML = `
    <div><span>Total annuel</span><strong>${fmtFCFA(opt.dataset.du)}</strong></div>
    <div><span>Déjà versé</span><strong class="is-paid">${fmtFCFA(opt.dataset.paye)}</strong></div>
    <div><span>Reste à payer</span><strong class="is-due">${fmtFCFA(reste)}</strong></div>
  `;
  document.getElementById("pay-montant").value = reste > 0 ? reste : "";
}

async function submitPaiementCaisse() {
  const eleve_id = Number(document.getElementById("pay-eleve").value);
  const montant = Number(document.getElementById("pay-montant").value || 0);
  if (montant <= 0) return showToast("Veuillez saisir un montant valide.", true);
  const res = await api("/api/paiements", {
    method: "POST",
    body: {
      eleve_id,
      montant,
      date_paiement: document.getElementById("pay-date").value,
      mode_paiement: document.getElementById("pay-mode").value,
      reference: document.getElementById("pay-ref").value,
      libelle: document.getElementById("pay-libelle").value,
    },
  });
  showToast(`Reçu ${res.numero_recu} enregistré !`);
  await renderCaisse(document.getElementById("app-view"));
  await previewRecuById(res.paiement_id);
}

async function openQuickPaymentModal(eleveId) {
  STATE.caisseSubtab = "encaissement";
  await navigateTo("caisse");
  const sel = document.getElementById("pay-eleve");
  if (sel) {
    sel.value = String(eleveId);
    updatePayEleveInfo();
    sel.focus({ preventScroll: true });
  }
}

async function annulerRecuPrompt(pid) {
  const motif = prompt("Motif obligatoire d'annulation (traçabilité d'audit) :", "Erreur de saisie sur le montant");
  if (!motif) return;
  await api(`/api/paiements/${pid}/annuler`, { method: "POST", body: { motif } });
  showToast("Reçu annulé avec trace dans le journal d'audit.");
  renderCaisse(document.getElementById("app-view"));
}

async function submitDepense() {
  const des = document.getElementById("dep-des").value.trim();
  const mnt = Number(document.getElementById("dep-mnt").value || 0);
  if (!des || mnt <= 0) return showToast("Renseignez la désignation et le montant de la dépense.", true);
  await api("/api/depenses", {
    method: "POST",
    body: {
      categorie: document.getElementById("dep-cat").value,
      designation: des,
      beneficiaire: document.getElementById("dep-ben").value,
      montant: mnt,
    },
  });
  showToast("Dépense enregistrée.");
  renderCaisse(document.getElementById("app-view"));
}

async function previewRecuById(pid) {
  const caisseRes = await api("/api/caisse");
  const rec = caisseRes.paiements.find((p) => p.id === pid);
  if (rec) renderRecuPrint(rec);
}

function renderRecuPrint(rec) {
  const qr = renderQrSvg(`${rec.numero_recu}|${rec.matricule}|${rec.montant}`, 64);
  const ville = STATE.parametres.ville || "Diabo";
  const souche = (titreSouche) => `
    <div style="border:1.5px solid #000;padding:12px 14px;margin-bottom:14px;">
      ${renderOfficialHeaderHtml({ showTopDate: true, customDateLabel: `${esc(ville)}, le ${esc(rec.date_paiement)}` })}
      <div style="display:flex;justify-content:space-between;align-items:center;border-top:1px solid #000;border-bottom:1px solid #000;padding:5px 0;margin:6px 0;">
        <strong style="font-size:13.5px;">REÇU DE CAISSE N° ${esc(rec.numero_recu)}</strong>
        <span style="font-size:11px;font-style:italic;">(${titreSouche})</span>
        <strong style="font-size:14px;">MONTANT : ${fmtFCFA(rec.montant)}</strong>
      </div>
      <div style="display:flex;justify-content:space-between;align-items:center;font-size:12px;">
        <div>
          <div><strong>Élève :</strong> ${esc(rec.nom)} ${esc(rec.prenom)} (${esc(rec.matricule)}) — <strong>Classe :</strong> ${esc(rec.classe_nom)}</div>
          <div><strong>Objet du versement :</strong> ${esc(rec.libelle)}</div>
          <div><strong>Mode de règlement :</strong> ${esc(rec.mode_paiement)} ${rec.reference ? `(${esc(rec.reference)})` : ""}</div>
          <div style="margin-top:4px;"><strong>Situation actualisée :</strong> Total payé = ${fmtFCFA(rec.cumul_paye_eleve ?? rec.montant)} &nbsp;|&nbsp; <strong>Reste à payer = ${fmtFCFA(rec.reste_actuel ?? 0)}</strong></div>
        </div>
        <div style="text-align:center;">
          ${qr}
          <div style="font-size:9.5px;margin-top:2px;">Contrôle authentique</div>
        </div>
      </div>
      <div style="display:flex;justify-content:space-between;margin-top:10px;font-size:11px;">
        <div>Signature du déposant : _______________</div>
        <div>Le Caissier / L'Intendant : _______________</div>
      </div>
    </div>
  `;

  document.getElementById("print-modal-title").textContent = `Reçu officiel ${rec.numero_recu}`;
  document.getElementById("print-modal-body").innerHTML = `
    <div class="official-sheet">
      ${souche("Exemplaire Parent / Élève")}
      <div style="text-align:center;font-size:10px;margin:6px 0;letter-spacing:2px;">✂ — — — — — — — — — — — — — — — — — — — — — — — — — — — — ✂</div>
      ${souche("Souche Archive Caisse CEG de Diabo")}
    </div>
  `;
  document.getElementById("print-modal").classList.add("open");
}

function previewBilletsRelance() {
  const impayes = STATE.eleves.filter((e) => e.statut_actif === "Actif" && e.reste_a_payer > 0);
  document.getElementById("print-modal-title").textContent = "Billets de Relance Financière";
  document.getElementById("print-modal-body").innerHTML = `
    <div class="official-sheet">
      ${impayes.map((e) => `
        <div style="border:1px dashed #000;padding:10px 14px;margin-bottom:12px;page-break-inside:avoid;">
          <div style="display:flex;justify-content:space-between;font-weight:bold;font-size:12px;margin-bottom:4px;">
            <span>${esc(STATE.parametres.nom_etablissement || "COLLÈGE D'ENSEIGNEMENT GÉNÉRAL DE DIABO")}</span>
            <span>AVIS DE RAPPEL DE SCOLARITÉ / APE</span>
          </div>
          <p style="font-size:12px;">
            Cher parent / tuteur <strong>${esc(e.parent_nom || "")}</strong>, sauf erreur de notre part, le dossier de l'élève
            <strong>${esc(e.nom)} ${esc(e.prenom)}</strong> (${esc(e.classe_nom)}, Matricule ${esc(e.matricule)}) présente un solde restant à régler de
            <strong>${fmtFCFA(e.reste_a_payer)}</strong> (sur ${fmtFCFA(e.total_frais_du)}). Nous vous prions de bien vouloir régulariser auprès de l'intendance.
          </p>
        </div>
      `).join("")}
    </div>
  `;
  document.getElementById("print-modal").classList.add("open");
}

function previewEtatVacataires() {
  const srcList = window._lastCaisseData?.vacataires || STATE.enseignants || [];
  const vacs = srcList.filter((p) => p.taux_horaire > 0 || (p.statut || "").includes("Vacataire"));
  const total = vacs.reduce((s, p) => s + p.taux_horaire * p.heures_mois, 0);
  const ville = STATE.parametres.ville || "Diabo";
  document.getElementById("print-modal-title").textContent = "État d'Émargement des Vacataires";
  document.getElementById("print-modal-body").innerHTML = `
    <div class="official-sheet">
      ${renderOfficialHeaderHtml({ showTopDate: false })}
      <div class="official-doc-title"><h2>ÉTAT MENSUEL DE RÈGLEMENT DES HEURES DE VACATION</h2></div>
      <table class="official-table">
        <thead><tr><th>Matricule</th><th>Nom & Prénom(s)</th><th>Statut</th><th>Spécialité</th><th>Taux Horaire</th><th>Heures</th><th>Montant Net</th><th>Émargement</th></tr></thead>
        <tbody>
          ${vacs.map((v) => `
            <tr>
              <td>${esc(v.matricule)}</td>
              <td><strong>${esc(v.nom_complet)}</strong></td>
              <td>${esc(v.statut)}</td>
              <td>${esc(v.specialite)}</td>
              <td style="text-align:right;">${fmtFCFA(v.taux_horaire)}</td>
              <td style="text-align:center;">${v.heures_mois} h</td>
              <td style="text-align:right;font-weight:bold;">${fmtFCFA(v.taux_horaire * v.heures_mois)}</td>
              <td style="width:110px;"></td>
            </tr>
          `).join("")}
          <tr style="font-weight:bold;background:#f1f5f9;">
            <td colspan="6" style="text-align:right;">TOTAL À PAYER :</td>
            <td style="text-align:right;">${fmtFCFA(total)}</td>
            <td></td>
          </tr>
        </tbody>
      </table>
      <div style="text-align:right;margin-top:16px;font-size:12px;">${esc(ville)}, le ${dateFr()}</div>
    </div>
  `;
  document.getElementById("print-modal").classList.add("open");
}

// ==========================================================================
// 8. MODULE DOCUMENTS OFFICIELS & RAPPORTS DPEPS GOURMA
// ==========================================================================
async function renderDocuments(view) {
  const dpeps = await api("/api/rapports/dpeps");
  window._lastDpeps = dpeps;
  const rows = dpeps.statistiques_classes;
  const tot = rows.reduce((a, r) => ({
    total: a.total + (r.total || 0),
    filles: a.filles + (r.filles || 0),
    garcons: a.garcons + (r.garcons || 0),
    redoublants: a.redoublants + (r.redoublants || 0),
    affectes: a.affectes + (r.affectes || 0),
    recrutes: a.recrutes + (r.recrutes || 0),
    edi: a.edi + (r.edi || 0),
  }), { total: 0, filles: 0, garcons: 0, redoublants: 0, affectes: 0, recrutes: 0, edi: 0 });

  view.innerHTML = `
    <div class="grid-equal">
      <div class="card">
        <div class="card-header">
          <div>
            <div class="card-title">Générateur de Listes & Documents par Classe</div>
            <div class="card-subtitle">Prêts à imprimer par ordre alphabétique avec le timbre du CEG de Diabo</div>
          </div>
        </div>
        <div class="card-body">
          <div class="form-group" style="margin-bottom:14px;">
            <label>Sélectionner la classe cible</label>
            <select id="doc-classe-sel" class="input">
              ${STATE.classes.map((c) => `<option value="${c.id}">${esc(c.nom)} — ${esc(c.serie)} (${c.nb_eleves} élèves)</option>`).join("")}
            </select>
          </div>
          <div style="display:grid;gap:10px;">
            <button class="btn btn-primary" style="justify-content:flex-start;padding:11px 14px;" onclick="previewFicheNotesViergeDirect()">📝 Imprimer la Fiche de Notes Alphabétique (Nom et prénoms, Date de naissance, Sexe, Note 1, Note 2, Note 3, Compo)</button>
            <button class="btn btn-outline" style="justify-content:flex-start;padding:11px 14px;" onclick="openListeVerificationClasse(document.getElementById('doc-classe-sel').value)">✅ Ouvrir la Fiche avec Notes pré-remplies pour vérification en classe</button>
            <button class="btn btn-outline" style="justify-content:flex-start;padding:11px 14px;" onclick="previewListeAppel()">📋 Générer la Liste d'Appel Hebdomadaire</button>
            <button class="btn btn-outline" style="justify-content:flex-start;padding:11px 14px;" onclick="previewCartesScolaires()">🪪 Générer la Planche des Cartes d'Identité Scolaires (QR Code)</button>
          </div>
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <div>
            <div class="card-title">Canevas Statistique Officiel — DPEPS du Gourma</div>
            <div class="card-subtitle">Synthèse réglementaire (Sexe, Redoublants, Affectés État, EDI)</div>
          </div>
          <button class="btn btn-primary" onclick="previewRapportDPEPS()">🖨️ Version Officielle DPEPS</button>
        </div>
        <div class="card-body">
          <p style="font-size:13px;margin-bottom:10px;">
            Effectif total recensé : <strong>${tot.total} élèves</strong> dont <strong>${tot.filles} Filles</strong> et <strong>${tot.garcons} Garçons</strong> ·
            Affectés État : <strong>${tot.affectes}</strong> · Redoublants : <strong>${tot.redoublants}</strong> · EDI : <strong>${tot.edi}</strong>.
          </p>
          <button class="btn btn-outline" onclick="downloadProtectedFile('/api/export/eleves.xlsx', 'Eleves_CEG_Diabo.xlsx')">📥 Télécharger le fichier nominatif Excel (.xlsx)</button>
        </div>
      </div>
    </div>

    <div class="card">
      <div class="card-header"><div class="card-title">Aperçu du Tableau Statistique par Classe (6e → Tle)</div></div>
      <div class="table-wrap">
        <table class="data-table">
          <thead>
            <tr><th>Classe</th><th>Cycle</th><th>Filles</th><th>Garçons</th><th>Total</th><th>Redoublants</th><th>Affectés État</th><th>Recrutés</th><th>Dont EDI</th></tr>
          </thead>
          <tbody>
            ${rows.map((r) => `
              <tr>
                <td><strong>${esc(r.nom)}</strong></td>
                <td>${esc(r.cycle)}</td>
                <td>${r.filles || 0}</td>
                <td>${r.garcons || 0}</td>
                <td><strong>${r.total || 0}</strong></td>
                <td>${r.redoublants || 0}</td>
                <td>${r.affectes || 0}</td>
                <td>${r.recrutes || 0}</td>
                <td>${r.edi ? `<span class="badge badge-red">${r.edi}</span>` : 0}</td>
              </tr>
            `).join("")}
            <tr style="background:#f1f5f9;font-weight:bold;">
              <td colspan="2">TOTAL ÉTABLISSEMENT</td>
              <td>${tot.filles}</td><td>${tot.garcons}</td><td>${tot.total}</td>
              <td>${tot.redoublants}</td><td>${tot.affectes}</td><td>${tot.recrutes}</td><td>${tot.edi}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <div id="nebula-doc-archives-host"></div>
  `;
  if (typeof loadArchivesDocumentairesSection === "function") {
    await loadArchivesDocumentairesSection();
  }
}

async function previewFicheNotesViergeDirect() {
  const cid = Number(document.getElementById("doc-classe-sel").value);
  const trim = getActiveTrimestre();
  const data = await api(`/api/fiche_classe?classe_id=${cid}&matiere_id=0&trimestre=${trim}`);
  document.getElementById("print-modal-title").textContent = `Fiche de notes alphabétique — ${data.classe.nom}`;
  document.getElementById("print-modal-body").innerHTML = buildFicheClassePrintHtml(data);
  document.getElementById("print-modal").classList.add("open");
}

function previewCertificatScolarite(eleveId) {
  const e = STATE.eleves.find((x) => x.id === eleveId);
  if (!e) return;
  const qr = renderQrSvg(`CERT-${e.matricule}-${STATE.parametres.annee_scolaire}`, 74);
  const ville = STATE.parametres.ville || "Diabo";
  document.getElementById("print-modal-title").textContent = `Certificat de scolarité — ${e.nom} ${e.prenom}`;
  document.getElementById("print-modal-body").innerHTML = `
    <div class="official-sheet" style="padding:28px;">
      ${renderOfficialHeaderHtml({ showTopDate: false })}
      <div class="official-doc-title" style="margin:24px 0;"><h2>CERTIFICAT DE SCOLARITÉ</h2></div>
      <p style="font-size:14px;line-height:1.9;text-align:justify;margin:20px 0;">
        Je soussigné(e), <strong>${esc(STATE.parametres.chef_etablissement_titre || "Le Directeur")}</strong> du
        <strong>${esc(STATE.parametres.nom_etablissement || "COLLÈGE D'ENSEIGNEMENT GÉNÉRAL DE DIABO")}</strong>, certifie que l'élève :
      </p>
      <div style="border:1px solid #000;padding:14px 18px;margin:16px 0;font-size:14px;line-height:1.75;">
        <div><strong>Nom et Prénom(s) :</strong> ${esc(e.nom)} ${esc(e.prenom)}</div>
        <div><strong>Sexe :</strong> ${e.sexe === "F" ? "Féminin" : "Masculin"} &nbsp;&nbsp;|&nbsp;&nbsp; <strong>Date de naissance :</strong> ${esc(fmtDateNaissance(e.date_naissance || e.date_naissance_fr))} à ${esc(e.lieu_naissance)}</div>
        <div><strong>Matricule :</strong> ${esc(e.matricule)} ${e.iue ? `&nbsp;|&nbsp; <strong>IUE :</strong> ${esc(e.iue)}` : ""}</div>
        <div><strong>Fils / Fille de :</strong> ${esc(e.parent_nom || "—")}</div>
        <div><strong>Est régulièrement inscrit(e) en classe de :</strong> <strong>${esc(e.classe_nom)}</strong> au titre de l'année scolaire <strong>${esc(STATE.parametres.annee_scolaire || "2026-2027")}</strong>.</div>
      </div>
      <p style="font-size:14px;margin:18px 0;">En foi de quoi, le présent certificat lui est délivré pour servir et valoir ce que de droit.</p>
      <div style="display:flex;justify-content:space-between;align-items:flex-end;margin-top:36px;">
        <div>${qr}<div style="font-size:10px;">Vérification ${esc(e.matricule)}</div></div>
        <div style="text-align:center;font-size:13px;">
          <div style="margin-bottom:4px;">${esc(ville)}, le ${dateFr()}</div>
          <div><strong>${esc(STATE.parametres.chef_etablissement_titre || "Le Directeur")}</strong></div>
          ${STATE.parametres.chef_etablissement_nom ? `<div style="margin-top:52px;"><strong>${esc(STATE.parametres.chef_etablissement_nom)}</strong></div>` : ""}
        </div>
      </div>
    </div>
  `;
  document.getElementById("print-modal").classList.add("open");
}

function previewListeAppel() {
  const cid = Number(document.getElementById("doc-classe-sel").value);
  const cl = STATE.classes.find((c) => c.id === cid);
  const ville = STATE.parametres.ville || "Diabo";
  const list = STATE.eleves
    .filter((e) => e.classe_id === cid && e.statut_actif === "Actif")
    .sort((a, b) => `${a.nom} ${a.prenom}`.localeCompare(`${b.nom} ${b.prenom}`, "fr"));

  document.getElementById("print-modal-title").textContent = `Liste d'appel — ${cl?.nom || ""}`;
  document.getElementById("print-modal-body").innerHTML = `
    <div class="official-sheet">
      ${renderOfficialHeaderHtml({ showTopDate: false })}
      <div class="official-doc-title"><h2>LISTE D'APPEL HEBDOMADAIRE — CLASSE DE ${esc(cl?.nom || "")} (${list.length} ÉLÈVES)</h2></div>
      <table class="official-table">
        <thead>
          <tr><th>N°</th><th style="text-align:left;">Nom et prénoms</th><th>Date de naissance</th><th>Sexe</th><th>Lun</th><th>Mar</th><th>Mer</th><th>Jeu</th><th>Ven</th><th>Sam</th><th>Observations</th></tr>
        </thead>
        <tbody>
          ${list.map((e, i) => `
            <tr>
              <td style="text-align:center;">${i + 1}</td>
              <td><strong>${esc(e.nom)}</strong> ${esc(e.prenom)}</td>
              <td style="text-align:center;">${esc(fmtDateNaissance(e.date_naissance || e.date_naissance_fr))}</td>
              <td style="text-align:center;">${esc(e.sexe)}</td>
              <td style="width:28px;"></td><td style="width:28px;"></td><td style="width:28px;"></td><td style="width:28px;"></td><td style="width:28px;"></td><td style="width:28px;"></td>
              <td style="width:90px;"></td>
            </tr>
          `).join("")}
        </tbody>
      </table>
      <div style="text-align:right;margin-top:14px;font-size:12px;">${esc(ville)}, le ${dateFr()}</div>
    </div>
  `;
  document.getElementById("print-modal").classList.add("open");
}

function previewCartesScolaires() {
  const cid = Number(document.getElementById("doc-classe-sel").value);
  const cl = STATE.classes.find((c) => c.id === cid);
  const list = STATE.eleves.filter((e) => e.classe_id === cid && e.statut_actif === "Actif");
  document.getElementById("print-modal-title").textContent = `Cartes d'identité scolaires — ${cl?.nom || ""}`;
  document.getElementById("print-modal-body").innerHTML = `
    <div class="official-sheet">
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:14px;">
        ${list.map((e) => `
          <div style="border:1.5px solid #1b365d;border-radius:8px;padding:10px;page-break-inside:avoid;font-size:11px;">
            <div style="background:#1b365d;color:#fff;padding:5px 8px;border-radius:5px;text-align:center;font-weight:bold;margin-bottom:8px;">
              <div>BURKINA FASO — DPEPS DU GOURMA</div>
              <div style="font-size:11.5px;">${esc(STATE.parametres.nom_etablissement || "CEG DE DIABO")}</div>
              <div style="font-size:9.5px;color:#93c5fd;">CARTE D'IDENTITÉ SCOLAIRE ${esc(STATE.parametres.annee_scolaire || "2026-2027")}</div>
            </div>
            <div style="display:flex;justify-content:space-between;gap:8px;">
              <div>
                <div><strong>Nom :</strong> ${esc(e.nom)}</div>
                <div><strong>Prénom(s) :</strong> ${esc(e.prenom)}</div>
                <div><strong>Né(e) le :</strong> ${esc(e.date_naissance || "—")} à ${esc(e.lieu_naissance)}</div>
                <div><strong>Classe :</strong> <strong>${esc(cl?.nom || "")}</strong> (${esc(e.sexe)})</div>
                <div><strong>Matricule :</strong> ${esc(e.matricule)}</div>
                <div><strong>Contact urgence :</strong> ${esc(e.parent_telephone || "—")}</div>
              </div>
              <div style="text-align:center;">
                <div style="width:56px;height:64px;border:1px solid #94a3b8;display:flex;align-items:center;justify-content:center;font-size:9px;color:#64748b;margin-bottom:4px;">PHOTO</div>
                ${renderQrSvg(e.matricule, 48)}
              </div>
            </div>
          </div>
        `).join("")}
      </div>
    </div>
  `;
  document.getElementById("print-modal").classList.add("open");
}

function previewRapportDPEPS() {
  const d = window._lastDpeps;
  if (!d) return;
  const rows = d.statistiques_classes;
  const ville = STATE.parametres.ville || "Diabo";
  const tot = rows.reduce((a, r) => ({
    total: a.total + (r.total || 0), filles: a.filles + (r.filles || 0), garcons: a.garcons + (r.garcons || 0),
    redoublants: a.redoublants + (r.redoublants || 0), affectes: a.affectes + (r.affectes || 0), recrutes: a.recrutes + (r.recrutes || 0), edi: a.edi + (r.edi || 0),
  }), { total: 0, filles: 0, garcons: 0, redoublants: 0, affectes: 0, recrutes: 0, edi: 0 });

  document.getElementById("print-modal-title").textContent = "État Statistique Officiel — DPEPS du Gourma";
  document.getElementById("print-modal-body").innerHTML = `
    <div class="official-sheet">
      ${renderOfficialHeaderHtml({ showTopDate: false })}
      <div class="official-doc-title"><h2>ÉTAT STATISTIQUE DES EFFECTIFS PAR CLASSE, SEXE ET STATUT</h2></div>
      <table class="official-table">
        <thead>
          <tr><th>Classe</th><th>Cycle</th><th>Filles</th><th>Garçons</th><th>Total</th><th>Redoublants</th><th>Affectés État</th><th>Recrutés</th><th>Dont EDI</th></tr>
        </thead>
        <tbody>
          ${rows.map((r) => `
            <tr>
              <td><strong>${esc(r.nom)}</strong></td>
              <td>${esc(r.cycle)}</td>
              <td style="text-align:center;">${r.filles || 0}</td>
              <td style="text-align:center;">${r.garcons || 0}</td>
              <td style="text-align:center;font-weight:bold;">${r.total || 0}</td>
              <td style="text-align:center;">${r.redoublants || 0}</td>
              <td style="text-align:center;">${r.affectes || 0}</td>
              <td style="text-align:center;">${r.recrutes || 0}</td>
              <td style="text-align:center;">${r.edi || 0}</td>
            </tr>
          `).join("")}
          <tr style="font-weight:bold;background:#e2e8f0;">
            <td colspan="2">TOTAL GÉNÉRAL</td>
            <td style="text-align:center;">${tot.filles}</td>
            <td style="text-align:center;">${tot.garcons}</td>
            <td style="text-align:center;">${tot.total}</td>
            <td style="text-align:center;">${tot.redoublants}</td>
            <td style="text-align:center;">${tot.affectes}</td>
            <td style="text-align:center;">${tot.recrutes}</td>
            <td style="text-align:center;">${tot.edi}</td>
          </tr>
        </tbody>
      </table>
      <div style="display:flex;justify-content:flex-end;margin-top:28px;font-size:12.5px;">
        <div style="text-align:center;width:40%;">
          <div style="margin-bottom:4px;">${esc(ville)}, le ${dateFr()}</div>
          <strong>${esc(STATE.parametres.chef_etablissement_titre || "Le Directeur")}</strong><br/><br/><br/>
          ${STATE.parametres.chef_etablissement_nom ? `<strong>${esc(STATE.parametres.chef_etablissement_nom)}</strong>` : ""}
        </div>
      </div>
    </div>
  `;
  document.getElementById("print-modal").classList.add("open");
}

// ==========================================================================
// 8B. MODULE SYNCHRONISATION TRAVAIL À DOMICILE ↔ POSTE CENTRAL COLLÈGE
// ==========================================================================
function renderColleagueHomeSyncCards(nomAuteur, roleAuteur) {
  const savedHost = localStorage.getItem("biolab_central_host") || "";
  const labelQuoi = roleAuteur === "PROFESSEUR"
    ? "les notes de vos seules classes et matières"
    : roleAuteur === "INTENDANT"
    ? "vos encaissements, reçus et dépenses de caisse"
    : "vos mises à jour pédagogiques, élèves et emplois du temps";

  return `
    <div class="grid-equal">
      <div class="card">
        <div class="card-header">
          <div>
            <div class="card-title">🏠 Mode 1 — 100 % Sans Connexion (Clé USB / WhatsApp)</div>
            <div class="card-subtitle">Travaillez chez vous sans Internet puis transmettez votre fichier signé (.biolab)</div>
          </div>
        </div>
        <div class="card-body">
          <div class="rule-banner">
            Votre fichier <code>.biolab</code> est signé cryptographiquement au nom de <strong>${esc(nomAuteur)}</strong> et contient uniquement <strong>${labelQuoi}</strong>. Lors de la fusion au collège, il n'écrase jamais le travail des autres collègues.
          </div>
          <div style="display:grid;gap:12px;">
            <button class="btn btn-emerald" style="justify-content:center;padding:12px;" onclick="exportMyWorkBiolab()">
              📤 1. Exporter mon travail actualisé (.biolab pour Clé USB / WhatsApp)
            </button>

            <div style="border-top:1px dashed #cbd5e1;padding-top:12px;">
              <div style="font-size:12.5px;color:#475569;margin-bottom:8px;">
                <strong>Mettre à jour mon PC à domicile :</strong> Si le Directeur ou le Censeur vous a remis un nouveau <code>Pack_Ecole_CEG_Diabo.biolab</code> (nouveaux élèves, EDT mis à jour), chargez-le ici <em>(vos notes saisies ne seront pas effacées)</em> :
              </div>
              <input type="file" id="home-pack-input" accept=".biolab,.json" style="display:none;" onchange="handleMergeBiolabFiles(this)" />
              <button class="btn btn-outline" style="width:100%;justify-content:center;" onclick="document.getElementById('home-pack-input').click()">
                📥 2. Charger un « Pack École (.biolab) » reçu de la Direction
              </button>
            </div>
          </div>
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <div>
            <div class="card-title">📡 Mode 2 — Actualisation Directe en 1 Clic (Wi-Fi au Collège)</div>
            <div class="card-subtitle">Dès que votre ordinateur portable est connecté au même Wi-Fi / partage de connexion que le Directeur ou Censeur</div>
          </div>
        </div>
        <div class="card-body">
          <div class="form-group" style="margin-bottom:10px;">
            <label>Adresse du Poste Central Directeur / Censeur *</label>
            <input type="text" id="sync-central-host" class="input" value="${esc(savedHost)}" placeholder="Ex : 192.168.1.15:8088 (affichée sur l'écran du Directeur)" />
          </div>
          <div class="form-group" style="margin-bottom:12px;">
            <label>Votre Mot de passe / Code personnel (pour signer l'envoi) *</label>
            <input type="password" id="sync-own-pwd" class="input" placeholder="Saisissez votre code personnel..." />
          </div>
          <button class="btn btn-primary" style="width:100%;justify-content:center;padding:12px;" onclick="pushMyWorkOverWifi()">
            🚀 Envoyer mon travail &amp; récupérer les listes à jour en 1 clic
          </button>
          <div id="wifi-sync-feedback" style="display:none;margin-top:12px;padding:10px 12px;border-radius:8px;font-size:12.5px;"></div>
        </div>
      </div>
    </div>
  `;
}

async function renderSync(view) {
  const info = await api("/api/sync/infos");
  window._lastSyncInfo = info;
  const role = STATE.user?.role || "DIRECTEUR";
  const isCentralAdmin = role === "DIRECTEUR" || role === "CENSEUR";
  const urlsHtml = (info.urls_reseau && info.urls_reseau.length)
    ? info.urls_reseau.map((u) => `<code style="background:#fff;color:#0f2342;padding:4px 9px;border-radius:6px;font-weight:800;margin-right:6px;">${esc(u)}</code>`).join("")
    : `<span style="color:#fde68a;">Connectez ce PC à un routeur Wi-Fi ou partage de connexion téléphone (même sans forfait Internet) pour obtenir une adresse réseau locale.</span>`;

  view.innerHTML = `
    <div class="card" style="background:linear-gradient(135deg,#07193d 0%,#1d4ed8 52%,#0d9488 100%) !important;color:#fff !important;border:none !important;margin-bottom:18px;">
      <div class="card-body" style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:14px;">
        <div>
          <div style="font-size:11.5px;text-transform:uppercase;letter-spacing:1px;color:#fbbf24;font-weight:800;">🔄 Travail à Domicile &amp; Fusion Multi-Postes Sans Écrasement</div>
          <div style="font-size:19px;font-weight:900;margin-top:3px;">Adresse Réseau Local de ce Poste : ${urlsHtml}</div>
          <div style="font-size:12.5px;color:#e0f2fe;margin-top:5px;">
            Au collège, les collègues sur le même Wi-Fi peuvent ouvrir directement cette adresse dans leur navigateur OU envoyer en 1 clic le travail fait chez eux. Sans Wi-Fi, utilisez les fichiers <code>.biolab</code> par Clé USB ou WhatsApp !
          </div>
        </div>
        ${isCentralAdmin ? `
          <button class="btn btn-sm" style="background:#fbbf24;color:#0f2342;font-weight:800;border:none;padding:10px 14px;" onclick="exportSchoolPackBiolab()">
            📦 Télécharger le « Pack École (.biolab) » pour les Profs
          </button>
        ` : ""}
      </div>
    </div>

    ${isCentralAdmin ? `
      <div class="card">
        <div class="card-header">
          <div>
            <div class="card-title">📥 Poste Central (${role === "DIRECTEUR" ? "Directeur" : "Censeur"}) — Fusionner le Travail des Professeurs &amp; Collègues</div>
            <div class="card-subtitle">Sélectionnez un ou plusieurs fichiers <code>.biolab</code> reçus sur Clé USB ou par WhatsApp pour actualiser la base centrale</div>
          </div>
        </div>
        <div class="card-body">
          <div class="rule-banner">
            <strong>Fusion intelligente et sécurisée :</strong> Chaque fichier <code>.biolab</code> d'un professeur ne met à jour <strong>que ses propres classes et matières attribuées</strong> (sans jamais toucher aux notes des autres professeurs ni aux trimestres clôturés). Vous pouvez importer plusieurs fichiers de professeurs en une seule fois !
          </div>
          <div style="display:flex;gap:12px;align-items:center;flex-wrap:wrap;">
            <input type="file" id="central-merge-files" accept=".biolab,.json" multiple class="input" style="max-width:420px;" />
            <button class="btn btn-emerald" style="padding:11px 18px;" onclick="handleMergeBiolabFiles(document.getElementById('central-merge-files'))">
              🔄 Fusionner et Actualiser la Base Centrale maintenant
            </button>
          </div>
          <div id="central-merge-results" style="margin-top:14px;"></div>
        </div>
      </div>
    ` : ""}

    <div style="margin:14px 0 8px;font-weight:800;color:#0f2342;font-size:14px;">
      💻 Vous travaillez vous-même sur un ordinateur secondaire / à domicile (${esc(STATE.user?.nom_complet || "")}) ?
    </div>
    ${renderColleagueHomeSyncCards(STATE.user?.nom_complet || "", role)}

    <div class="card">
      <div class="card-header">
        <div>
          <div class="card-title">📜 Journal des Actualisations &amp; Synchronisations reçues (${(info.historique || []).length})</div>
          <div class="card-subtitle">Traçabilité complète des mises à jour des professeurs, du Censorat et de l'Intendance</div>
        </div>
      </div>
      <div class="table-wrap">
        <table class="data-table">
          <thead>
            <tr><th>Date &amp; Heure</th><th>Auteur du travail</th><th>Profil</th><th>Canal</th><th>Notes MAJ</th><th>Détails de l'actualisation</th><th>Validé par</th></tr>
          </thead>
          <tbody>
            ${(info.historique || []).length ? info.historique.map((h) => `
              <tr>
                <td style="font-size:12px;color:#64748b;white-space:nowrap;">${esc(h.horodatage)}</td>
                <td><strong>${esc(h.auteur_nom)}</strong></td>
                <td><span class="badge badge-blue">${esc(h.auteur_role)}</span></td>
                <td><span class="badge ${h.canal.includes('Wi-Fi') ? 'badge-green' : 'badge-amber'}">${esc(h.canal)}</span></td>
                <td><strong>${h.nb_notes_maj || 0}</strong></td>
                <td>${esc(h.details)}</td>
                <td style="font-size:12px;">${esc(h.importe_par)}</td>
              </tr>
            `).join("") : `<tr><td colspan="7" style="text-align:center;padding:20px;color:#64748b;">Aucune synchronisation enregistrée pour le moment.</td></tr>`}
          </tbody>
        </table>
      </div>
    </div>
  `;
}

function exportMyWorkBiolab() {
  const stamp = new Date().toISOString().slice(0, 10);
  downloadProtectedFile("/api/sync/export_travail", `Travail_BIOLAB_${stamp}.biolab`);
  showToast("Fichier d'actualisation (.biolab) généré ! Envoyez-le par Clé USB ou WhatsApp au Directeur/Censeur.");
}

function exportSchoolPackBiolab() {
  // v7.4 : un Pack École par professeur (clé de signature personnelle, aucun mot de passe exporté)
  if (typeof openPerTeacherSchoolPackModal === "function") return openPerTeacherSchoolPackModal();
}

async function handlePublicSchoolPackImport(fileInput) {
  const f = fileInput?.files?.[0];
  if (!f) return;
  const errBox = document.getElementById("login-error");
  try {
    const txt = await f.text();
    const pkg = JSON.parse(txt);
    const res = await fetch("/api/sync/importer_pack_ecole_public", {
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json", "X-Requested-With": "BIOLAB-NEBULA" },
      body: JSON.stringify({ package: pkg }),
    });
    const data = await res.json();
    if (!res.ok || !data.ok) throw new Error(data.error || "Fichier Pack École invalide.");
    showToast(`Pack École chargé (${data.nb_eleves} élèves) ! Activez maintenant votre compte en choisissant votre mot de passe personnel.`);
    await openLoginScreen(STATE.loginMode);
  } catch (err) {
    if (errBox) {
      errBox.textContent = err.message;
      errBox.style.display = "block";
    } else {
      showToast(err.message, true);
    }
  } finally {
    fileInput.value = "";
  }
}

async function handleMergeBiolabFiles(fileInput) {
  const files = Array.from(fileInput?.files || []);
  if (!files.length) return showToast("Veuillez d'abord sélectionner au moins un fichier .biolab.", true);
  try {
    const packages = [];
    for (const f of files) {
      const txt = await f.text();
      packages.push(JSON.parse(txt));
    }
    const res = await api("/api/sync/fusionner_fichiers", { method: "POST", body: { packages } });
    await bootstrapApp();
    const resBox = document.getElementById("central-merge-results");
    if (resBox && res.resultats) {
      resBox.innerHTML = `
        <div style="background:#ecfdf5;border:1px solid #6ee7b7;border-radius:10px;padding:12px 14px;color:#065f46;">
          <strong>✅ ${res.resultats.length} fichier(s) fusionné(s) avec succès :</strong>
          <ul style="margin:6px 0 0 18px;line-height:1.6;">
            ${res.resultats.map((r) => `<li><strong>${esc(r.author_nom)}</strong> (${esc(r.author_role)}) : ${esc(r.details)}</li>`).join("")}
          </ul>
        </div>
      `;
    }
    showToast(`${res.resultats.length} fichier(s) .biolab fusionné(s) avec succès !`);
    if (STATE.page === "sync" && !resBox) {
      await renderSync(document.getElementById("app-view"));
    } else if (STATE.page === "espace_prof") {
      await renderEspaceProf(document.getElementById("app-view"));
    }
  } catch (err) {
    showToast("Erreur de fusion : " + err.message, true);
  } finally {
    if (fileInput) fileInput.value = "";
  }
}

async function pushMyWorkOverWifi() {
  const central_host = (document.getElementById("sync-central-host")?.value || "").trim();
  const password = (document.getElementById("sync-own-pwd")?.value || "").trim();
  const fb = document.getElementById("wifi-sync-feedback");
  if (!central_host) return showToast("Indiquez l'adresse du poste Directeur/Censeur (ex: 192.168.1.15:8088).", true);
  if (!password) return showToast("Saisissez votre mot de passe ou code personnel.", true);

  localStorage.setItem("biolab_central_host", central_host);
  if (fb) {
    fb.style.display = "block";
    fb.style.background = "#eff6ff";
    fb.style.color = "#1e40af";
    fb.textContent = "📡 Connexion au poste central en cours…";
  }
  try {
    const res = await api("/api/sync/pousser_reseau", { method: "POST", body: { central_host, password } });
    await bootstrapApp();
    if (fb) {
      fb.style.background = "#ecfdf5";
      fb.style.color = "#065f46";
      fb.innerHTML = `<strong>✅ Synchronisation réussie !</strong><br/>• Envoyé au poste central : ${esc(res.merge?.details || "OK")}<br/>• Reçu en retour : ${esc(res.pull_summary || "Listes à jour")}`;
    }
    showToast("Travail envoyé au poste central et listes mises à jour !");
  } catch (err) {
    if (fb) {
      fb.style.background = "#fef2f2";
      fb.style.color = "#991b1b";
      fb.textContent = "❌ " + err.message;
    }
    showToast(err.message, true);
  }
}

// ==========================================================================
// 9. MODULE PARAMÈTRES, COMPTES UTILISATEURS, PASSAGE D'ANNÉE & SAUVEGARDE USB
// ==========================================================================
async function renderParametres(view) {
  const p = STATE.parametres;
  const tab = STATE.paramSubtab || "timbre";

  view.innerHTML = `
    <div class="card">
      <div class="subtabs">
        <div class="subtab ${tab === 'timbre' ? 'active' : ''}" onclick="STATE.paramSubtab='timbre';renderParametres(document.getElementById('app-view'))">🏛️ 1. Timbre & Formule Annuelle</div>
        <div class="subtab ${tab === 'comptes' ? 'active' : ''}" onclick="STATE.paramSubtab='comptes';renderParametres(document.getElementById('app-view'))">👥 2. Comptes & Codes PIN</div>
        <div class="subtab ${tab === 'passage' ? 'active' : ''}" onclick="STATE.paramSubtab='passage';renderParametres(document.getElementById('app-view'))">🎓 3. Passage d'Année Scolaire</div>
        <div class="subtab ${tab === 'sauvegarde' ? 'active' : ''}" onclick="STATE.paramSubtab='sauvegarde';renderParametres(document.getElementById('app-view'))">💾 4. Sauvegarde Clé USB & Production</div>
      </div>
      <div class="card-body" id="param-inner-body">Chargement…</div>
    </div>
  `;

  const inner = document.getElementById("param-inner-body");

  if (tab === "timbre") {
    inner.innerHTML = `
      <div class="form-grid">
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
          <label>Nom & Prénom du Directeur (optionnel sous la signature)</label>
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
  } else if (tab === "comptes") {
    const uRes = await api("/api/utilisateurs");
    inner.innerHTML = `
      <div class="rule-banner">
        <strong>Gestion des comptes et profils BIOLAB_VISION (Séparation stricte) :</strong>
        • <strong>DIRECTEUR</strong> : Administrateur principal — seul profil ayant accès à l'intégralité du logiciel.<br/>
        • <strong>CENSEUR</strong> : Accès exclusif au Censorat &amp; Scolarité (élèves, classes, profs &amp; codes, EDT, notes, bulletins, statistiques).<br/>
        • <strong>INTENDANT</strong> : Accès exclusif à la Caisse &amp; Trésorerie + Liste des élèves à jour ou non à jour.<br/>
        • <strong>PROFESSEUR</strong> : Volet à accès codé (attribué dans « Gestion des Profs ») limité à ses salles, ses 1–2 matières et son EDT.
      </div>

      <div class="form-grid" style="margin-bottom:16px;align-items:end;background:#f8fafc;padding:14px;border-radius:10px;border:1px solid #e2e8f0;">
        <div class="form-group">
          <label>Nom d'utilisateur (connexion) *</label>
          <input type="text" id="nu-ident" class="input" placeholder="Ex: Censeur Adjoint" />
        </div>
        <div class="form-group">
          <label>Nom complet / Fonction *</label>
          <input type="text" id="nu-nom" class="input" placeholder="Ex: M. YONLI — Censeur Adjoint" />
        </div>
        <div class="form-group">
          <label>Profil d'accès</label>
          <select id="nu-role" class="input">
            <option value="CENSEUR">CENSEUR (Censorat &amp; Scolarité uniquement)</option>
            <option value="INTENDANT">INTENDANT (Caisse &amp; Élèves à jour/non à jour)</option>
            <option value="DIRECTEUR">DIRECTEUR (Administrateur — Accès total)</option>
          </select>
        </div>
        <div class="form-group">
          <label>Mot de passe / Code *</label>
          <input type="password" id="nu-pwd" class="input" placeholder="Provisoire, min. 8 caractères" />
        </div>
        <button class="btn btn-primary" onclick="createNewUserAccount()">+ Créer le compte</button>
      </div>

      <div class="table-wrap">
        <table class="data-table">
          <thead>
            <tr><th>Nom d'utilisateur</th><th>Nom / Fonction</th><th>Rôle</th><th>Statut</th><th>Nouveau Mot de passe (optionnel)</th><th>Action</th></tr>
          </thead>
          <tbody>
            ${uRes.utilisateurs.map((u) => `
              <tr>
                <td><strong><code>${esc(u.identifiant)}</code></strong></td>
                <td><input type="text" class="input" id="unom-${u.id}" value="${esc(u.nom_complet)}" /></td>
                <td>
                  <select class="input" id="urole-${u.id}">
                    <option value="DIRECTEUR" ${u.role === "DIRECTEUR" ? "selected" : ""}>DIRECTEUR</option>
                    <option value="CENSEUR" ${u.role === "CENSEUR" || u.role === "SCOLARITE" ? "selected" : ""}>CENSEUR</option>
                    <option value="INTENDANT" ${u.role === "INTENDANT" ? "selected" : ""}>INTENDANT</option>
                    <option value="PROFESSEUR" ${u.role === "PROFESSEUR" ? "selected" : ""}>PROFESSEUR (Codé)</option>
                  </select>
                </td>
                <td>
                  <label style="display:flex;align-items:center;gap:6px;">
                    <input type="checkbox" id="uact-${u.id}" ${u.actif ? "checked" : ""} />
                    <span>Actif</span>
                  </label>
                </td>
                <td><input type="password" class="input" id="upwd-${u.id}" placeholder="Laisser vide si inchangé" /></td>
                <td><button class="btn btn-sm btn-primary" onclick="saveUserAccount(${u.id})">💾 Enregistrer</button></td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      </div>
    `;
  } else if (tab === "passage") {
    const sim = await api("/api/cloture_annee/simulation");
    const curYr = parseInt(String(p.annee_scolaire || "2026-2027").slice(0, 4), 10) || 2026;
    const nextAnnee = `${curYr + 1}-${curYr + 2}`;

    inner.innerHTML = `
      <div class="rule-banner">
        <strong>Assistant de Passage en Classe Supérieure (Fin d'année scolaire) :</strong>
        Une <strong>sauvegarde intégrale automatique (.db)</strong> de l'année en cours est créée dans <code>data/backups/</code> avant la bascule.
        Règles appliquées : <strong>Moyenne ≥ 10/20</strong> → Admis(e) en classe supérieure (ou Diplômé en Terminale) ·
        <strong>7 ≤ Moyenne &lt; 10</strong> → Redoublant(e) · <strong>Moyenne &lt; 7/20</strong> → Exclusion.
      </div>

      <div style="display:flex;justify-content:space-between;align-items:end;flex-wrap:wrap;gap:12px;margin-bottom:16px;">
        <div class="form-group">
          <label>Nouvelle année scolaire cible</label>
          <input type="text" id="cloture-next-annee" class="input" value="${esc(nextAnnee)}" style="width:180px;" />
        </div>
        <button class="btn btn-emerald" onclick="executerPassageAnnee()">
          🎓 Sauvegarder l'année actuelle & Exécuter le Passage vers ${esc(nextAnnee)}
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
  } else {
    const bRes = await api("/api/backups");
    inner.innerHTML = `
      <div class="grid-2">
        <div>
          <div class="rule-banner">
            <strong>Sécurité des données du CEG de Diabo :</strong> Toutes les données sont enregistrées sur ce PC sans dépendre d'Internet. Téléchargez régulièrement une copie <code>.db</code> sur une clé USB dédiée.
          </div>
          <div class="rule-banner" style="margin-top:8px;">
            <strong>🔌 Copie automatique sur clé USB (v7.7) :</strong> créez une seule fois un dossier nommé <code>BIOLAB_SAUVEGARDES</code> à la racine de la clé USB dédiée. Tant que cette clé est branchée, la sauvegarde quotidienne y est recopiée automatiquement (14 dernières copies conservées). Les autres clés ne sont jamais modifiées.
          </div>
          <div style="display:grid;gap:12px;">
            <button class="btn btn-emerald" onclick="downloadProtectedFile('/api/backup/ceg_diabo.db', 'Sauvegarde_CEG_Diabo.db')">💾 Télécharger la Sauvegarde complète (.db pour Clé USB)</button>
            <button class="btn btn-primary" onclick="createLocalBackupSnapshot()">🛡️ Créer un point de sauvegarde instantané sur le disque local</button>
            <button class="btn btn-outline" onclick="downloadProtectedFile('/api/export/eleves.xlsx', 'Eleves_CEG_Diabo.xlsx')">📤 Exporter tous les élèves et soldes vers Excel (.xlsx)</button>
            <hr style="border:none;border-top:1px solid #e2e8f0;margin:8px 0;" />
            <button class="btn btn-danger-soft" onclick="resetViergeConfirm()">🧹 Vider les données de démonstration (Démarrer l'année réelle)</button>
          </div>
        </div>

        <div>
          <h4 style="color:#1b365d;margin-bottom:10px;">Points de sauvegarde locaux (<code>data/backups/</code>)</h4>
          <div class="table-wrap">
            <table class="data-table">
              <thead><tr><th>Fichier de sauvegarde</th><th>Date</th><th>Taille</th></tr></thead>
              <tbody>
                ${bRes.backups.length ? bRes.backups.map((b) => `
                  <tr>
                    <td><code>${esc(b.filename)}</code></td>
                    <td>${esc(b.modified)}</td>
                    <td>${b.size_kb} Ko</td>
                  </tr>
                `).join("") : `<tr><td colspan="3" style="text-align:center;color:#64748b;padding:16px;">Aucune archive locale créée pour le moment.</td></tr>`}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    `;
  }
}

async function createNewUserAccount() {
  const identifiant = document.getElementById("nu-ident").value.trim();
  const nom_complet = document.getElementById("nu-nom").value.trim();
  const role = document.getElementById("nu-role").value;
  const password = document.getElementById("nu-pwd").value.trim();
  try {
    await api("/api/utilisateurs", { method: "POST", body: { identifiant, nom_complet, role, password } });
    showToast(`Compte ${identifiant} créé avec succès !`);
    renderParametres(document.getElementById("app-view"));
  } catch (err) {
    showToast(err.message, true);
  }
}

async function saveUserAccount(uid) {
  const nom_complet = document.getElementById(`unom-${uid}`).value.trim();
  const role = document.getElementById(`urole-${uid}`).value;
  const actif = document.getElementById(`uact-${uid}`).checked;
  const new_password = document.getElementById(`upwd-${uid}`).value.trim();
  try {
    await api(`/api/utilisateurs/${uid}`, { method: "PUT", body: { nom_complet, role, actif, new_password } });
    showToast("Compte utilisateur mis à jour !");
    renderParametres(document.getElementById("app-view"));
  } catch (err) {
    showToast(err.message, true);
  }
}

async function createLocalBackupSnapshot() {
  const res = await api("/api/backups/creer", { method: "POST", body: {} });
  showToast(`Sauvegarde créée : ${res.filename}`);
  renderParametres(document.getElementById("app-view"));
}

async function executerPassageAnnee() {
  const nouvelle_annee = document.getElementById("cloture-next-annee").value.trim();
  if (!confirm(`Confirmer le passage vers l'année scolaire ${nouvelle_annee} ?\n\nUne sauvegarde complète de l'année actuelle sera automatiquement archivée dans data/backups/ avant l'opération.`)) return;
  const res = await api("/api/cloture_annee/executer", { method: "POST", body: { nouvelle_annee } });
  await bootstrapApp();
  showToast(`Passage vers ${res.nouvelle_annee} effectué (Archive : ${res.archive_creee}) !`);
  navigateTo("dashboard");
}

async function saveParametres() {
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
    },
  });
  await bootstrapApp();
  showToast("Paramètres officiels enregistrés !");
  renderParametres(document.getElementById("app-view"));
}

async function resetViergeConfirm() {
  // v7.7 : saisie du mot EFFACER (vérifié aussi par le serveur) ; en cas d'échec, rien n'est effacé
  const mot = prompt("REMISE À NEUF — opération irréversible.\n\nLes élèves, notes, assiduités et paiements seront effacés (les classes et coefficients sont conservés ; une sauvegarde est créée avant).\n\nPour confirmer, tapez le mot : EFFACER");
  if (mot === null) return;
  if (String(mot).trim().toUpperCase() !== "EFFACER") {
    showToast("Confirmation incorrecte : rien n'a été effacé.", true);
    return;
  }
  try {
    await api("/api/reset_vierge", { method: "POST", body: { confirmation: "EFFACER" } });
  } catch (err) {
    showToast(err.message, true);
    return;
  }
  await bootstrapApp();
  showToast("Base prête pour la saisie réelle du CEG de Diabo.");
  navigateTo("dashboard");
}

// -------------------- MODALES & RECHERCHE GLOBALE --------------------
function closeFormModal() {
  document.getElementById("form-modal").classList.remove("open");
  if (typeof stopQrPairingPolling === "function") stopQrPairingPolling();
}

function closePrintModal() {
  document.getElementById("print-modal").classList.remove("open");
}

function setupGlobalEvents() {
  document.querySelectorAll("#main-nav .nav-item").forEach((li) => {
    li.addEventListener("click", () => navigateTo(li.dataset.page));
  });

  document.getElementById("top-btn-listes")?.addEventListener("click", () => navigateTo("listes"));
  document.getElementById("top-btn-inscription").addEventListener("click", openInscriptionModal);
  document.getElementById("top-btn-encaisser").addEventListener("click", () => {
    STATE.caisseSubtab = "encaissement";
    navigateTo("caisse");
  });

  document.getElementById("sb-annee").addEventListener("change", async (ev) => {
    STATE.parametres.annee_scolaire = ev.target.value;
    if (STATE.user?.role === "DIRECTEUR") {
      await api("/api/parametres", { method: "POST", body: { annee_scolaire: ev.target.value } });
    }
    renderCurrentPage();
  });

  document.getElementById("sb-trimestre").addEventListener("change", async (ev) => {
    STATE.parametres.trimestre_actif = ev.target.value;
    if (STATE.user?.role === "DIRECTEUR") {
      await api("/api/parametres", { method: "POST", body: { trimestre_actif: ev.target.value } });
    }
    renderCurrentPage();
  });

  const gDrop = document.getElementById("global-search-results");
  if (typeof bindNebulaOmniboxSearch === "function") {
    bindNebulaOmniboxSearch();
  }

  document.addEventListener("click", (ev) => {
    if (!ev.target.closest(".global-search-wrap") && gDrop) gDrop.classList.remove("open");
    const drawer = document.getElementById("nebula-notif-drawer");
    if (drawer && drawer.style.display === "flex" && !ev.target.closest("#nebula-notif-drawer") && !ev.target.closest("#top-btn-notifications")) {
      drawer.style.display = "none";
    }
  });

  // Détection automatique d'imprimante dès qu'une fenêtre d'aperçu avant impression s'ouvre
  const pm = document.getElementById("print-modal");
  if (pm && typeof MutationObserver !== "undefined") {
    const obs = new MutationObserver(() => {
      if (pm.classList.contains("open")) {
        applyPrinterDetectionUI(STATE.printersInfo, false);
        if (!STATE.printersInfo.printers || STATE.printersInfo.printers.length === 0) {
          runAutoPrinterDetection(false);
        }
      }
    });
    obs.observe(pm, { attributes: true, attributeFilter: ["class"] });
  }
}

function selectGlobalSearchHit(eleveId, classeId) {
  document.getElementById("global-search-results").classList.remove("open");
  document.getElementById("global-search").value = "";
  STATE.selectedClasseId = classeId;
  if (STATE.user?.role === "INTENDANT") {
    navigateTo("eleves");
  } else {
    previewCertificatScolarite(eleveId);
  }
}

// Démarrage avec animation NEBULA 7.0, détection auto d'imprimantes et routage par profil
async function tryQrPairingFromUrl() {
  const qrToken = new URLSearchParams(window.location.search).get("qr");
  if (!qrToken) return;
  try {
    await api("/api/qr_pairing/valider", { method: "POST", body: { token: qrToken } });
  } catch (err) {
    showToast(err.message || "QR invalide ou expiré. Reconnectez-vous normalement.", true);
  } finally {
    // Le jeton ne doit jamais rester visible dans l'historique du navigateur, qu'il ait réussi ou échoué.
    window.history.replaceState({}, document.title, window.location.pathname);
  }
}

window.addEventListener("DOMContentLoaded", async () => {
  if (typeof initNebulaSurfaceMode === "function") initNebulaSurfaceMode();
  if (typeof initNebulaSidebarState === "function") initNebulaSidebarState();
  setTimeout(dismissSplashNow, 3000);
  await tryQrPairingFromUrl();

  setupGlobalEvents();
  document.getElementById("login-password")?.addEventListener("keydown", (ev) => {
    if (ev.key === "Enter") submitLogin();
  });
  document.getElementById("login-identifiant")?.addEventListener("keydown", (ev) => {
    if (ev.key === "Enter") document.getElementById("login-password")?.focus();
  });
  document.getElementById("prof-code-input")?.addEventListener("keydown", (ev) => {
    if (ev.key === "Enter") submitLogin();
  });
  document.getElementById("prof-nom-input")?.addEventListener("keydown", (ev) => {
    if (ev.key === "Enter") document.getElementById("prof-code-input")?.focus();
  });

  try { localStorage.removeItem("biolab_vision_v5_token"); } catch (_) {} // purge des anciens jetons v7.3

  try {
    await bootstrapApp();
    document.getElementById("login-overlay").classList.remove("open");
    if (STATE.user?.must_change_password && typeof openForcedPasswordChange === "function") {
      openForcedPasswordChange(getLandingPageForRole(STATE.user?.role));
      return;
    }
    runAutoPrinterDetection(false);
    navigateTo(getLandingPageForRole(STATE.user?.role));
  } catch (_) {
    await openLoginScreen();
  }
});
