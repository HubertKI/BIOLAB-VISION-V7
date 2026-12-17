// ==========================================================================
// BIOLAB_VISION v7.8 — LOT 1 « PILOTAGE » (static/js/pilotage_v78.js)
// 2. Alertes pédagogiques (tableau de bord + page détaillée + convocations)
// 4. Courbe de progression de l'élève (fiche « Parcours » + fenêtre dédiée)
// 11. Journal des modifications lisible (qui a modifié quoi, quand), filtrable par élève
// Module additif : aucune fonction existante n'est supprimée, elles sont seulement complétées.
// ==========================================================================

const PL = { alertes: null, filtre: "TOUS", trim: null, histo: null, histoFiltres: {}, badge: 0 };
const plRole = () => (STATE.user && STATE.user.role) || "";
const plIsDir = () => plRole() === "DIRECTEUR";
const plCanAlert = () => ["DIRECTEUR", "CENSEUR"].includes(plRole());
const plN = (v) => (v === null || v === undefined || v === "" || Number.isNaN(Number(v)) ? "—" : Number(v).toFixed(2).replace(".", ","));
const plPct = (v) => (v === null || v === undefined ? "—" : `${Number(v).toFixed(1).replace(".0", "").replace(".", ",")} %`);
const plVal = (v) => {
  const s = v === null || v === undefined ? "" : String(v);
  if (s === "") return `<span style="opacity:.6;font-style:italic;">vide</span>`;
  return esc(/^-?\d+(\.\d+)?$/.test(s) ? s.replace(".", ",") : s);
};
const plDateFr = (iso) => {
  const m = /^(\d{4})-(\d{2})-(\d{2})(.*)$/.exec(String(iso || ""));
  return m ? `${m[3]}/${m[2]}/${m[1]}${m[4] || ""}` : esc(iso || "");
};

(function plInjectStyles() {
  const st = document.createElement("style");
  st.textContent = `
    .pl-alert-card{border-radius:14px;padding:14px 16px;margin-bottom:16px;display:flex;gap:16px;align-items:center;flex-wrap:wrap;max-width:100%;}
    .pl-alert-card > div{min-width:0;overflow-wrap:anywhere;}
    .pl-alert-card > button{flex:0 0 auto;}
    .pl-alert-card.rouge{background:linear-gradient(90deg,rgba(239,68,68,.16),rgba(245,158,11,.10));border:1px solid rgba(239,68,68,.45);}
    .pl-alert-card.vert{background:rgba(16,185,129,.10);border:1px solid rgba(16,185,129,.4);}
    .pl-alert-card.ambre{background:rgba(245,158,11,.12);border:1px solid rgba(245,158,11,.4);}
    .pl-alert-big{font-size:26px;font-weight:900;line-height:1;}
    .pl-motif{display:inline-block;border-radius:999px;padding:2px 9px;font-size:11px;font-weight:800;margin:2px 4px 2px 0;}
    .pl-motif.CHUTE{background:rgba(239,68,68,.15);color:#B91C1C;border:1px solid rgba(239,68,68,.45);}
    .pl-motif.MOYENNE{background:rgba(245,158,11,.16);color:#B45309;border:1px solid rgba(245,158,11,.5);}
    .pl-motif.ABSENCES{background:rgba(139,92,246,.15);color:#6D28D9;border:1px solid rgba(139,92,246,.45);}
    .pl-chip{border:1px solid rgba(34,211,238,.4);background:transparent;color:inherit;border-radius:999px;padding:4px 12px;font-size:12px;font-weight:700;cursor:pointer;}
    .pl-chip.on{background:rgba(34,211,238,.22);border-color:#22D3EE;}
    .pl-up{color:#059669;font-weight:900;} .pl-down{color:#DC2626;font-weight:900;} .pl-flat{color:#64748B;font-weight:800;}
    .pl-old{color:#B91C1C;text-decoration:line-through;} .pl-new{color:#047857;font-weight:800;}
    .pl-legend{display:flex;gap:16px;flex-wrap:wrap;font-size:11.5px;margin:4px 0 8px;}
    .pl-legend span{display:inline-flex;align-items:center;gap:6px;}
  `;
  document.head.appendChild(st);
})();

// ==========================================================================
// 0. INTÉGRATION AU MENU, AUX DROITS D'AFFICHAGE ET AU ROUTAGE DES PAGES
// ==========================================================================
(function plRegisterPages() {
  try {
    const sp = (id) => NEBULA_SPACES.find((s) => s.id === id);
    sp("pilotage")?.items.push({ page: "alertes", label: "Alertes pédagogiques", roles: ["DIRECTEUR", "CENSEUR"], badgeKey: "alertes", keywords: "alertes convoquer chute moyenne absences professeurs retard saisie" });
    sp("systeme")?.items.push({ page: "journal", label: "Journal des modifications", roles: ["DIRECTEUR"], keywords: "journal historique modifications qui quoi quand notes litiges audit" });
    NEBULA_PAGE_SHORT_LABELS.alertes = "Alertes";
    NEBULA_PAGE_SHORT_LABELS.journal = "Journal";
  } catch (_) { /* menu indisponible : pages accessibles via le tableau de bord */ }

  const origPermitted = window.getPermittedPagesForRole;
  window.getPermittedPagesForRole = function (role) {
    const pages = (origPermitted ? origPermitted(role) : ["dashboard"]).slice();
    if (["DIRECTEUR", "CENSEUR"].includes(role)) pages.push("alertes");
    if (role === "DIRECTEUR") pages.push("journal");
    return pages;
  };

  const origRender = window.renderCurrentPage;
  window.renderCurrentPage = async function () {
    if (STATE.page === "alertes" || STATE.page === "journal") {
      const view = document.getElementById("app-view");
      const head = STATE.page === "alertes"
        ? ["01 · Pilotage · Alertes pédagogiques", "Élèves à convoquer et professeurs en retard de saisie, calculés avec la formule officielle des bulletins"]
        : ["06 · Système · Journal des modifications", "Qui a modifié quoi, quand : notes, vie scolaire, fiche élève et caisse (avant → après)"];
      document.getElementById("page-heading").textContent = head[0];
      document.getElementById("page-subheading").textContent = head[1];
      try {
        if (STATE.page === "alertes") await plRenderAlertesPage(view);
        else await plRenderJournalPage(view);
      } catch (err) {
        view.innerHTML = `<div class="card"><div class="card-body" style="color:#FCA5A5;">Erreur de chargement : ${esc(err.message)}</div></div>`;
      }
      return;
    }
    return origRender.apply(this, arguments);
  };

  const origSidebar = window.renderNebulaSidebarMenu;
  if (origSidebar) {
    window.renderNebulaSidebarMenu = function () {
      if (window.NEBULA_NAV_STATE && NEBULA_NAV_STATE.badges && plCanAlert()) NEBULA_NAV_STATE.badges.alertes = PL.badge || 0;
      return origSidebar.apply(this, arguments);
    };
  }
})();

// ==========================================================================
// 2. ALERTES PÉDAGOGIQUES
// ==========================================================================
async function plLoadAlertes(trim) {
  const q = trim ? `?trimestre=${trim}` : "";
  PL.alertes = await api(`/api/pilotage/alertes${q}`);
  PL.trim = PL.alertes.trimestre;
  if (!trim || Number(trim) === Number(getActiveTrimestre())) {
    PL.badge = PL.alertes.resume.nb_eleves;
    if (typeof renderNebulaSidebarMenu === "function") renderNebulaSidebarMenu();
  }
  return PL.alertes;
}

function plMotifsHtml(motifs) {
  return (motifs || []).map((m) => `<span class="pl-motif ${esc(m.code)}">${esc(m.texte)}</span>`).join("");
}

// --- Encart du tableau de bord (Directeur et Censeur) ---
const plOrigDashboard = window.renderNebulaDashboard;
if (plOrigDashboard) {
  window.renderNebulaDashboard = async function (view) {
    await plOrigDashboard.apply(this, arguments);
    if (!plCanAlert()) return;
    const box = document.createElement("div");
    box.id = "pl-dashboard-alertes";
    box.innerHTML = `<div class="pl-alert-card vert" style="opacity:.7;">🔔 Calcul des alertes pédagogiques…</div>`;
    view.insertBefore(box, view.firstChild);
    try {
      const a = await plLoadAlertes(null);
      const r = a.resume;
      const top = a.eleves.slice(0, 3);
      box.innerHTML = (r.nb_eleves || r.nb_professeurs)
        ? `<div class="pl-alert-card rouge">
            <div style="font-size:30px;">🔔</div>
            <div style="flex:1;min-width:260px;">
              <div style="font-size:12px;font-weight:800;letter-spacing:.5px;opacity:.85;">ALERTES PÉDAGOGIQUES · TRIMESTRE ${a.trimestre}</div>
              <div style="font-size:17px;font-weight:800;margin-top:4px;">
                <span class="pl-alert-big">${r.nb_eleves}</span> élève${r.nb_eleves > 1 ? "s" : ""} à convoquer ·
                <span class="pl-alert-big">${r.nb_professeurs}</span> professeur${r.nb_professeurs > 1 ? "s" : ""} en retard de saisie
              </div>
              ${top.length ? `<div style="font-size:12px;margin-top:6px;opacity:.9;">${top.map((e) => `<strong>${esc(e.nom)} ${esc(e.prenom)}</strong> (${esc(e.classe)})`).join(" · ")}${a.eleves.length > 3 ? " …" : ""}</div>` : ""}
            </div>
            <button class="btn btn-primary" onclick="navigateTo('alertes')">Voir le détail →</button>
          </div>`
        : `<div class="pl-alert-card vert">✅ <div><strong>Aucune alerte pédagogique</strong> pour le trimestre ${a.trimestre} : aucune chute ≥ ${a.seuils.alerte_chute_points} pts, aucune moyenne &lt; ${plN(a.seuils.alerte_moyenne_min)}, aucune absence ≥ ${a.seuils.alerte_absences_nj_h} h, saisies à jour.</div></div>`;
    } catch (err) {
      box.innerHTML = "";
    }
  };
}

// --- Page détaillée ---
async function plRenderAlertesPage(view) {
  const trim = PL.trim || getActiveTrimestre();
  view.innerHTML = `<div class="card"><div class="card-body">Calcul des alertes…</div></div>`;
  const a = await plLoadAlertes(trim);
  const s = a.seuils;
  const r = a.resume;
  const list = a.eleves.filter((e) => PL.filtre === "TOUS" || e.motifs.some((m) => m.code === PL.filtre));
  const chip = (code, lbl, n) => `<button class="pl-chip ${PL.filtre === code ? "on" : ""}" onclick="PL.filtre='${code}';plRenderAlertesPage(document.getElementById('app-view'))">${lbl} (${n})</button>`;
  view.innerHTML = `
    <div class="card" style="margin-bottom:14px;">
      <div class="card-body" style="display:flex;gap:12px;align-items:center;flex-wrap:wrap;">
        <label style="font-weight:800;">Trimestre</label>
        <select class="input" style="width:auto;" onchange="PL.trim=Number(this.value);plRenderAlertesPage(document.getElementById('app-view'))">
          ${[1, 2, 3].map((t) => `<option value="${t}" ${t === a.trimestre ? "selected" : ""}>Trimestre ${t}</option>`).join("")}
        </select>
        <div style="flex:1;font-size:12px;color:#9FB2D4;">
          Seuils : chute ≥ <strong>${s.alerte_chute_points} pt${s.alerte_chute_points > 1 ? "s" : ""}</strong> · moyenne &lt; <strong>${plN(s.alerte_moyenne_min)}</strong> ·
          absences non justifiées ≥ <strong>${s.alerte_absences_nj_h} h</strong> · saisie &lt; <strong>${s.alerte_completude_min} %</strong>${s.alerte_date_limite_notes ? ` · date limite : <strong>${plDateFr(s.alerte_date_limite_notes)}</strong>` : ""}
        </div>
        ${plIsDir() ? `<button class="btn btn-outline" onclick="plOpenSeuils()">⚙️ Régler les seuils</button>` : ""}
        <button class="btn btn-emerald" onclick="plPrintAlertes()">🖨️ Imprimer la liste (A4)</button>
      </div>
    </div>

    <div class="kpi-grid">
      <div class="kpi-card"><div><div class="kpi-label">Élèves à convoquer</div><div class="kpi-value">${r.nb_eleves}</div><div class="kpi-sub">un élève peut cumuler plusieurs motifs</div></div><div class="kpi-icon">🎯</div></div>
      <div class="kpi-card kpi-amber"><div><div class="kpi-label">Chute de moyenne</div><div class="kpi-value">${r.nb_chute}</div><div class="kpi-sub">≥ ${s.alerte_chute_points} pt(s) depuis le trimestre précédent</div></div><div class="kpi-icon">📉</div></div>
      <div class="kpi-card kpi-violet"><div><div class="kpi-label">Moyenne faible · Absences</div><div class="kpi-value">${r.nb_moyenne} · ${r.nb_absences}</div><div class="kpi-sub">&lt; ${plN(s.alerte_moyenne_min)} · ≥ ${s.alerte_absences_nj_h} h non justifiées</div></div><div class="kpi-icon">⚠️</div></div>
      <div class="kpi-card kpi-emerald"><div><div class="kpi-label">Professeurs en retard</div><div class="kpi-value">${r.nb_professeurs}</div><div class="kpi-sub">saisie des notes du trimestre ${a.trimestre}</div></div><div class="kpi-icon">✍️</div></div>
    </div>

    <div class="card" style="margin-bottom:14px;">
      <div class="card-header"><div><div class="card-title">🎯 Élèves à convoquer — Trimestre ${a.trimestre}</div>
        <div class="card-subtitle">Calculé sur les notes déjà saisies, avec la formule officielle des bulletins. Le plus urgent en premier.</div></div></div>
      <div class="card-body">
        <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:10px;">
          ${chip("TOUS", "Tous", r.nb_eleves)}${chip("CHUTE", "📉 Chute", r.nb_chute)}${chip("MOYENNE", "⚠️ Moyenne faible", r.nb_moyenne)}${chip("ABSENCES", "🕒 Absences", r.nb_absences)}
        </div>
        <div class="table-wrap"><table class="data-table">
          <thead><tr><th>#</th><th>Classe</th><th>Élève</th><th>Motifs</th><th>Parent / tuteur</th><th style="text-align:right;">Actions</th></tr></thead>
          <tbody>
            ${list.length ? list.map((e, i) => `
              <tr>
                <td>${i + 1}</td>
                <td><strong>${esc(e.classe)}</strong></td>
                <td><strong>${esc(e.nom)} ${esc(e.prenom)}</strong><div style="font-size:11px;opacity:.75;">${esc(e.matricule)}</div></td>
                <td>${plMotifsHtml(e.motifs)}</td>
                <td>${esc(e.parent_nom || "—")}<div style="font-size:11px;opacity:.75;">${esc(e.parent_telephone || "")}</div></td>
                <td style="text-align:right;white-space:nowrap;">
                  <button class="btn btn-sm btn-outline" onclick="plOpenProgression(${e.eleve_id})" title="Courbe de progression">📈</button>
                  <button class="btn btn-sm btn-outline" onclick="openStudentParcoursModal(${e.eleve_id})" title="Dossier de l'élève">📜</button>
                  <button class="btn btn-sm btn-primary" onclick="plOpenConvocation(${e.eleve_id})">🎫 Convoquer</button>
                </td>
              </tr>`).join("") : `<tr><td colspan="6" style="text-align:center;padding:18px;color:#64748b;">Aucun élève pour ce filtre. 🎉</td></tr>`}
          </tbody>
        </table></div>
      </div>
    </div>

    <div class="card">
      <div class="card-header"><div><div class="card-title">✍️ Professeurs en retard de saisie — Trimestre ${a.trimestre}</div>
        <div class="card-subtitle">${s.alerte_date_limite_notes ? `Après le ${plDateFr(s.alerte_date_limite_notes)}, toute note manquante compte comme un retard.` : `Moins de ${s.alerte_completude_min} % des notes attendues saisies. Astuce : fixez une date limite de saisie dans les seuils.`}</div></div></div>
      <div class="card-body"><div class="table-wrap"><table class="data-table">
        <thead><tr><th>Professeur</th><th>Notes saisies</th><th>Manquantes</th><th>Classes / matières concernées</th><th>Téléphone</th></tr></thead>
        <tbody>
          ${a.professeurs.length ? a.professeurs.map((p) => `
            <tr>
              <td><strong>${esc(p.nom_complet)}</strong></td>
              <td><strong style="color:${p.pct_complet < 50 ? "#DC2626" : "#D97706"};">${plPct(p.pct_complet)}</strong> <span style="font-size:11px;opacity:.75;">(${p.completes}/${p.attendues})</span></td>
              <td>${p.manquantes}</td>
              <td style="font-size:12px;">${p.salles.map((x) => `${esc(x.classe)} · ${esc(x.matiere)} <span style="opacity:.7;">(${x.manquantes} manq.)</span>`).join("<br>")}</td>
              <td>${esc(p.telephone || "—")}</td>
            </tr>`).join("") : `<tr><td colspan="5" style="text-align:center;padding:18px;color:#64748b;">Toutes les saisies sont à jour. ✅</td></tr>`}
        </tbody>
      </table></div></div>
    </div>`;
}

window.plOpenSeuils = function () {
  const s = PL.alertes?.seuils || {};
  ppOpenForm("⚙️ Seuils des alertes pédagogiques", `
    <div class="form-grid" style="display:grid;grid-template-columns:1fr 1fr;gap:12px;">
      <div class="form-group"><label>Chute de moyenne d'un trimestre à l'autre</label>
        <select id="pl-s-chute" class="input">${[1, 2, 3, 4].map((v) => `<option value="${v}" ${Number(s.alerte_chute_points) === v ? "selected" : ""}>${v} point${v > 1 ? "s" : ""} ou plus</option>`).join("")}</select></div>
      <div class="form-group"><label>Moyenne trimestrielle inférieure à</label>
        <input id="pl-s-moy" class="input" type="text" inputmode="decimal" value="${esc(String(s.alerte_moyenne_min ?? 8).replace(".", ","))}" /></div>
      <div class="form-group"><label>Heures d'absence non justifiée (au moins)</label>
        <input id="pl-s-abs" class="input" type="number" min="1" max="500" value="${esc(s.alerte_absences_nj_h ?? 10)}" /></div>
      <div class="form-group"><label>Professeur en retard si moins de … % des notes saisies</label>
        <input id="pl-s-comp" class="input" type="number" min="1" max="100" value="${esc(s.alerte_completude_min ?? 80)}" /></div>
      <div class="form-group" style="grid-column:1 / -1;"><label>Date limite de saisie des notes (facultative) — après cette date, toute note manquante est un retard</label>
        <input id="pl-s-dl" class="input" type="date" value="${esc(s.alerte_date_limite_notes || "")}" /></div>
    </div>`,
  `<button class="btn btn-outline" onclick="closeFormModal()">Annuler</button>
   <button class="btn btn-primary" onclick="plSaveSeuils()">💾 Enregistrer les seuils</button>`);
};

window.plSaveSeuils = async function () {
  try {
    await api("/api/pilotage/alertes/seuils", { method: "POST", body: {
      alerte_chute_points: document.getElementById("pl-s-chute").value,
      alerte_moyenne_min: document.getElementById("pl-s-moy").value,
      alerte_absences_nj_h: document.getElementById("pl-s-abs").value,
      alerte_completude_min: document.getElementById("pl-s-comp").value,
      alerte_date_limite_notes: document.getElementById("pl-s-dl").value,
    } });
    closeFormModal();
    showToast("Seuils des alertes enregistrés.");
    plRenderAlertesPage(document.getElementById("app-view"));
  } catch (err) {
    showToast(err.message, true);
  }
};

window.plOpenConvocation = function (eleveId) {
  const e = (PL.alertes?.eleves || []).find((x) => x.eleve_id === eleveId);
  if (!e) return;
  const motif = `Suivi des résultats et de l'assiduité (Trimestre ${PL.alertes.trimestre}) : ${e.motifs.map((m) => m.texte).join(" ; ")}`;
  ppOpenForm(`🎫 Convocation du parent de ${e.nom} ${e.prenom} (${e.classe})`, `
    <div class="form-group"><label>Motif (modifiable)</label><textarea id="pl-cv-motif" class="input" rows="3">${esc(motif)}</textarea></div>
    <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;">
      <div class="form-group"><label>Date du rendez-vous</label><input id="pl-cv-date" class="input" type="date" /></div>
      <div class="form-group"><label>Heure</label><input id="pl-cv-heure" class="input" type="time" value="08:00" /></div>
    </div>
    <div style="font-size:12px;color:#9FB2D4;">Parent / tuteur : <strong>${esc(e.parent_nom || "—")}</strong> ${esc(e.parent_telephone || "")}. La convocation est numérotée (BIL-CEGD-…), enregistrée dans <em>Vie scolaire › Billets</em> et prête à imprimer (format éco A5).</div>`,
  `<button class="btn btn-outline" onclick="closeFormModal()">Annuler</button>
   <button class="btn btn-primary" onclick="plSubmitConvocation(${eleveId})">🎫 Enregistrer & imprimer</button>`);
};

window.plSubmitConvocation = async function (eleveId) {
  const motif = document.getElementById("pl-cv-motif").value.trim();
  const d = document.getElementById("pl-cv-date").value;
  const h = document.getElementById("pl-cv-heure").value;
  const decision = d
    ? `Le parent / tuteur est prié de se présenter au Censorat le ${plDateFr(d)}${h ? ` à ${h.replace(":", "h")}` : ""}.`
    : "Le parent / tuteur est prié de se présenter au Censorat dans les meilleurs délais.";
  try {
    const res = await api("/api/nebula/vie_scolaire_parents", { method: "POST", body: {
      eleve_id: eleveId, trimestre: PL.alertes.trimestre, type_billet: "CONVOCATION_PARENT",
      motif, decision_censorat: decision, date_rdv_parent: d,
    } });
    closeFormModal();
    showToast(`Convocation ${res.billet.reference_billet} enregistrée.`);
    const html = typeof _renderBilletBoxHtml === "function" ? _renderBilletBoxHtml(res.billet) : esc(res.billet.reference_billet);
    openPrintPreviewModal(`${res.billet.reference_billet} — Convocation`, `<div class="official-sheet">${html}</div>`);
  } catch (err) {
    showToast(err.message, true);
  }
};

window.plPrintAlertes = function () {
  const a = PL.alertes;
  if (!a) return;
  const s = a.seuils;
  const list = a.eleves.filter((e) => PL.filtre === "TOUS" || e.motifs.some((m) => m.code === PL.filtre));
  const td = "border:1px solid #000;padding:4px 6px;font-size:11px;vertical-align:top;";
  const html = `
    <div class="official-sheet">
      ${renderOfficialHeaderHtml({ showTopDate: true })}
      <h3 style="text-align:center;text-decoration:underline;margin:10px 0 4px;">ÉLÈVES À CONVOQUER — TRIMESTRE ${a.trimestre}</h3>
      <p style="text-align:center;font-size:11px;margin:0 0 10px;">Seuils : chute ≥ ${s.alerte_chute_points} pt(s) · moyenne &lt; ${plN(s.alerte_moyenne_min)} · absences non justifiées ≥ ${s.alerte_absences_nj_h} h — ${list.length} élève(s)</p>
      <table style="width:100%;border-collapse:collapse;">
        <thead><tr>${["N°", "Classe", "Nom et prénom(s)", "Matricule", "Motifs", "Parent / tuteur", "Rendez-vous"].map((h) => `<th style="${td}background:#eee;">${h}</th>`).join("")}</tr></thead>
        <tbody>${list.map((e, i) => `<tr>
          <td style="${td}">${i + 1}</td><td style="${td}">${esc(e.classe)}</td><td style="${td}"><strong>${esc(e.nom)} ${esc(e.prenom)}</strong></td>
          <td style="${td}">${esc(e.matricule)}</td><td style="${td}">${e.motifs.map((m) => esc(m.texte)).join("<br>")}</td>
          <td style="${td}">${esc(e.parent_nom || "")}<br>${esc(e.parent_telephone || "")}</td><td style="${td}width:90px;"></td></tr>`).join("")}</tbody>
      </table>
      ${a.professeurs.length ? `
        <h4 style="margin:14px 0 6px;text-decoration:underline;">Professeurs en retard de saisie</h4>
        <table style="width:100%;border-collapse:collapse;">
          <thead><tr>${["Professeur", "Notes saisies", "Manquantes", "Classes / matières"].map((h) => `<th style="${td}background:#eee;">${h}</th>`).join("")}</tr></thead>
          <tbody>${a.professeurs.map((p) => `<tr><td style="${td}">${esc(p.nom_complet)}</td><td style="${td}">${plPct(p.pct_complet)} (${p.completes}/${p.attendues})</td>
            <td style="${td}">${p.manquantes}</td><td style="${td}">${p.salles.map((x) => `${esc(x.classe)} · ${esc(x.matiere)} (${x.manquantes})`).join(" ; ")}</td></tr>`).join("")}</tbody>
        </table>` : ""}
      <div style="display:flex;justify-content:flex-end;margin-top:22px;font-size:12px;"><div style="text-align:center;">Le Directeur<br><br><br>____________________</div></div>
    </div>`;
  openPrintPreviewModal(`Alertes pédagogiques — Trimestre ${a.trimestre}`, html);
};

// ==========================================================================
// 4. COURBE DE PROGRESSION
// ==========================================================================
function plProgressionSvg(trimestres, opts = {}) {
  const W = opts.width || 560, H = opts.height || 230;
  const pad = { l: 64, r: 52, t: 22, b: 34 };
  const ink = opts.print ? "#111827" : "#9FB2D4";
  const grid = opts.print ? "#d1d5db" : "rgba(148,163,184,0.22)";
  const cEl = opts.print ? "#1D4ED8" : "#22D3EE";
  const cCl = opts.print ? "#6B7280" : "#A78BFA";
  const x = (t) => pad.l + ((t - 1) * (W - pad.l - pad.r)) / 2;
  const y = (v) => pad.t + ((20 - v) * (H - pad.t - pad.b)) / 20;
  const pts = (key) => trimestres.filter((t) => t[key] !== null && t[key] !== undefined).map((t) => [x(t.trimestre), y(t[key]), t[key], t.trimestre]);
  const line = (p) => (p.length > 1 ? `M${p.map((q) => `${q[0].toFixed(1)},${q[1].toFixed(1)}`).join(" L")}` : "");
  const band = trimestres.filter((t) => t.moyenne_max !== null && t.moyenne_min !== null && t.moyenne_max !== undefined);
  const bandPath = band.length > 1
    ? `M${band.map((t) => `${x(t.trimestre)},${y(t.moyenne_max)}`).join(" L")} L${band.slice().reverse().map((t) => `${x(t.trimestre)},${y(t.moyenne_min)}`).join(" L")} Z`
    : "";
  const pE = pts("moyenne"), pC = pts("moyenne_classe");
  return `
    <svg viewBox="0 0 ${W} ${H}" width="100%" style="max-width:${W}px;display:block;" role="img" aria-label="Courbe de progression">
      ${[0, 5, 10, 15, 20].map((v) => `<line x1="${pad.l}" x2="${W - pad.r}" y1="${y(v)}" y2="${y(v)}" stroke="${v === 10 ? (opts.print ? "#9ca3af" : "rgba(245,158,11,.55)") : grid}" stroke-width="${v === 10 ? 1.4 : 1}" ${v === 10 ? 'stroke-dasharray="5 4"' : ""}/>
        <text x="${pad.l - 8}" y="${y(v) + 4}" text-anchor="end" font-size="10.5" fill="${ink}">${v}</text>`).join("")}
      ${[1, 2, 3].map((t) => `<text x="${x(t)}" y="${H - 10}" text-anchor="middle" font-size="12" font-weight="700" fill="${ink}">Trimestre ${t}</text>`).join("")}
      ${bandPath ? `<path d="${bandPath}" fill="${opts.print ? "rgba(156,163,175,.18)" : "rgba(167,139,250,.10)"}" stroke="none"/>` : ""}
      ${line(pC) ? `<path d="${line(pC)}" fill="none" stroke="${cCl}" stroke-width="2" stroke-dasharray="6 5"/>` : ""}
      ${pC.map((q) => `<circle cx="${q[0]}" cy="${q[1]}" r="3.5" fill="${cCl}"/>`).join("")}
      ${line(pE) ? `<path d="${line(pE)}" fill="none" stroke="${cEl}" stroke-width="3"/>` : ""}
      ${pE.map((q) => `<circle cx="${q[0]}" cy="${q[1]}" r="5.5" fill="${cEl}" stroke="${opts.print ? "#fff" : "#080F20"}" stroke-width="2"/>
        <text x="${q[0]}" y="${q[1] - 11}" text-anchor="middle" font-size="12.5" font-weight="900" fill="${cEl}">${plN(q[2])}</text>`).join("")}
      ${!pE.length ? `<text x="${W / 2}" y="${H / 2}" text-anchor="middle" font-size="13" fill="${ink}">Aucune moyenne calculée pour le moment</text>` : ""}
    </svg>`;
}

function plSpark(vals, color) {
  const W = 84, H = 26;
  const p = vals.map((v, i) => (v === null || v === undefined ? null : [6 + i * 36, 3 + ((20 - v) * (H - 6)) / 20])).filter(Boolean);
  if (!p.length) return "";
  return `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}">${p.length > 1 ? `<path d="M${p.map((q) => q.join(",")).join(" L")}" fill="none" stroke="${color}" stroke-width="2"/>` : ""}${p.map((q) => `<circle cx="${q[0]}" cy="${q[1]}" r="2.6" fill="${color}"/>`).join("")}</svg>`;
}

function plEvo(v) {
  if (v === null || v === undefined) return `<span class="pl-flat">—</span>`;
  if (v > 0.004) return `<span class="pl-up">▲ +${plN(v)}</span>`;
  if (v < -0.004) return `<span class="pl-down">▼ ${plN(v)}</span>`;
  return `<span class="pl-flat">= 0,00</span>`;
}

function plProgressionHtml(d, opts = {}) {
  const pr = !!opts.print;
  const legend = `<div class="pl-legend">
      <span><svg width="26" height="8"><line x1="0" y1="4" x2="26" y2="4" stroke="${pr ? "#1D4ED8" : "#22D3EE"}" stroke-width="3"/></svg>Moyenne de l'élève</span>
      <span><svg width="26" height="8"><line x1="0" y1="4" x2="26" y2="4" stroke="${pr ? "#6B7280" : "#A78BFA"}" stroke-width="2" stroke-dasharray="6 5"/></svg>Moyenne de la classe</span>
      <span><svg width="18" height="10"><rect width="18" height="10" fill="${pr ? "rgba(156,163,175,.3)" : "rgba(167,139,250,.25)"}"/></svg>Écart plus faible / plus forte moyenne</span>
    </div>`;
  const td = pr ? "border:1px solid #000;padding:3px 6px;font-size:11px;" : "";
  const rows = d.matieres.map((m) => `
    <tr>
      <td style="${td}"><strong>${esc(m.matiere_nom)}</strong> <span style="font-size:10.5px;opacity:.7;">coef. ${m.coefficient}</span></td>
      ${[1, 2, 3].map((t) => `<td style="${td}text-align:center;"><strong>${plN(m.eleve[t])}</strong><div style="font-size:10.5px;opacity:.7;">classe ${plN(m.classe[t])}</div></td>`).join("")}
      <td style="${td}text-align:center;">${plEvo(m.evolution)}</td>
      ${pr ? "" : `<td>${plSpark([m.eleve[1], m.eleve[2], m.eleve[3]], "#22D3EE")}</td>`}
    </tr>`).join("");
  return `
    <div style="display:flex;gap:14px;flex-wrap:wrap;margin-bottom:6px;font-size:12.5px;">
      ${d.trimestres.map((t) => `<div style="padding:6px 10px;border-radius:10px;border:1px solid ${pr ? "#000" : "rgba(34,211,238,.3)"};">
        <strong>T${t.trimestre}</strong> : ${plN(t.moyenne)} ${t.rang && t.rang !== "—" ? `· ${esc(t.rang)}/${t.effectif || "?"}` : ""} <span style="opacity:.7;">(classe ${plN(t.moyenne_classe)})</span></div>`).join("")}
      <div style="padding:6px 10px;">Évolution : ${plEvo(d.evolution_generale)}</div>
    </div>
    ${legend}
    ${plProgressionSvg(d.trimestres, { print: pr })}
    <h4 style="font-size:13px;margin:12px 0 6px;">Par matière (moyenne de l'élève · moyenne de la classe)</h4>
    <div class="table-wrap"><table class="${pr ? "" : "data-table"}" style="width:100%;border-collapse:collapse;">
      <thead><tr><th style="${td}">Matière</th><th style="${td}">T1</th><th style="${td}">T2</th><th style="${td}">T3</th><th style="${td}">Dernière évolution</th>${pr ? "" : "<th>Tendance</th>"}</tr></thead>
      <tbody>${rows || `<tr><td colspan="6" style="text-align:center;padding:12px;">Aucune matière évaluée.</td></tr>`}</tbody>
    </table></div>`;
}

window.plOpenProgression = async function (eleveId) {
  try {
    const d = await api(`/api/pilotage/progression?eleve_id=${eleveId}`);
    PL.lastProgression = d;
    ppOpenForm(`📈 Progression — ${d.eleve.nom} ${d.eleve.prenom} (${d.eleve.classe_nom || ""})`, plProgressionHtml(d),
      `<button class="btn btn-outline" onclick="closeFormModal()">Fermer</button>
       <button class="btn btn-emerald" onclick="closeFormModal();plPrintProgression()">🖨️ Imprimer (A4)</button>`);
    const panel = document.querySelector("#form-modal .modal-panel");
    if (panel && !panel.classList.contains("wide")) { panel.classList.add("wide"); panel.dataset.plWide = "1"; }
  } catch (err) {
    showToast(err.message, true);
  }
};

window.plPrintProgression = function () {
  const d = PL.lastProgression;
  if (!d) return;
  openPrintPreviewModal(`Progression — ${d.eleve.nom} ${d.eleve.prenom}`, `
    <div class="official-sheet">
      ${renderOfficialHeaderHtml({ showTopDate: true })}
      <h3 style="text-align:center;text-decoration:underline;margin:10px 0 6px;">COURBE DE PROGRESSION DE L'ÉLÈVE</h3>
      <p style="text-align:center;margin:0 0 10px;font-size:12.5px;"><strong>${esc(d.eleve.nom)} ${esc(d.eleve.prenom)}</strong> · Matricule ${esc(d.eleve.matricule)} · Classe ${esc(d.eleve.classe_nom || "")} · Année ${esc(STATE.parametres.annee_scolaire || "")}</p>
      ${plProgressionHtml(d, { print: true })}
    </div>`);
};

// Fiche « Parcours » de l'élève : la courbe s'ajoute au-dessus de la chronologie
const plOrigParcours = window.ppEnhanceParcoursModal;
if (plOrigParcours) {
  window.ppEnhanceParcoursModal = function (data) {
    const ret = plOrigParcours.apply(this, arguments);
    if (!data || !data.eleve || !plCanAlert()) return ret;
    const body = document.getElementById("form-modal-body");
    const box = document.createElement("div");
    box.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;margin:14px 0 6px;gap:8px;flex-wrap:wrap;">
        <h4 style="font-size:13.5px;color:#EAF2FF;margin:0;">📈 Courbe de progression (année en cours)</h4>
        <div style="display:flex;gap:6px;">
          <button class="btn btn-sm btn-outline" onclick="closeFormModal();plOpenProgression(${data.eleve.id})">🔍 Agrandir / imprimer</button>
          ${plIsDir() ? `<button class="btn btn-sm btn-outline" onclick="closeFormModal();plOpenJournalEleve(${data.eleve.id})">🕵️ Historique des modifications</button>` : ""}
        </div>
      </div>
      <div id="pl-parcours-prog" style="font-size:12px;">Calcul…</div>`;
    const chrono = document.getElementById("pp-chrono");
    if (body && chrono && chrono.parentElement && chrono.parentElement.parentElement === body) body.insertBefore(box, chrono.parentElement);
    else if (body) body.appendChild(box);
    api(`/api/pilotage/progression?eleve_id=${data.eleve.id}`).then((d) => {
      const c = document.getElementById("pl-parcours-prog");
      if (c) c.innerHTML = `${plProgressionSvg(d.trimestres)}<div style="font-size:11.5px;color:#9FB2D4;">Trait plein : l'élève · pointillés : la classe · ${d.trimestres.map((t) => `T${t.trimestre} ${plN(t.moyenne)}`).join(" · ")} · Évolution ${plEvo(d.evolution_generale)}</div>`;
    }).catch((err) => {
      const c = document.getElementById("pl-parcours-prog");
      if (c) c.textContent = err.message;
    });
    return ret;
  };
}

// ==========================================================================
// 11. JOURNAL DES MODIFICATIONS (Directeur)
// ==========================================================================
window.plOpenJournalEleve = function (eleveId) {
  const e = (STATE.eleves || []).find((x) => Number(x.id) === Number(eleveId));
  PL.histoFiltres = { eleve_id: eleveId, eleve_txt: e ? `${e.nom} ${e.prenom} (${e.matricule})` : `#${eleveId}` };
  navigateTo("journal");
};

function plEleveOptions() {
  return (STATE.eleves || []).map((e) => `<option value="${esc(`${e.nom} ${e.prenom} (${e.matricule})`)}"></option>`).join("");
}

function plResolveEleve(txt) {
  const t = String(txt || "").trim();
  if (!t) return null;
  const e = (STATE.eleves || []).find((x) => `${x.nom} ${x.prenom} (${x.matricule})` === t);
  return e ? e.id : null;
}

async function plRenderJournalPage(view) {
  const f = PL.histoFiltres || {};
  const qs = new URLSearchParams();
  if (f.eleve_id) qs.set("eleve_id", f.eleve_id);
  ["domaine", "utilisateur", "date_debut", "date_fin", "q"].forEach((k) => { if (f[k]) qs.set(k, f[k]); });
  const h = await api(`/api/pilotage/historique?${qs.toString()}`);
  PL.histo = h;
  const doms = h.domaines || {};
  view.innerHTML = `
    <div class="card" style="margin-bottom:14px;">
      <div class="card-body">
        <div style="display:grid;grid-template-columns:2fr 1fr 1.3fr 1fr 1fr 1.4fr;gap:10px;align-items:end;">
          <div class="form-group" style="margin:0;"><label>Élève</label>
            <input id="pl-j-eleve" class="input" list="pl-j-eleves" placeholder="Tapez un nom ou un matricule…" value="${esc(f.eleve_txt || "")}" />
            <datalist id="pl-j-eleves">${plEleveOptions()}</datalist></div>
          <div class="form-group" style="margin:0;"><label>Domaine</label>
            <select id="pl-j-dom" class="input"><option value="">Tous</option>${Object.entries(doms).map(([k, v]) => `<option value="${k}" ${f.domaine === k ? "selected" : ""}>${esc(v)}</option>`).join("")}</select></div>
          <div class="form-group" style="margin:0;"><label>Modifié par</label>
            <select id="pl-j-user" class="input"><option value="">Tout le monde</option>${(h.utilisateurs || []).map((u) => `<option ${f.utilisateur === u ? "selected" : ""}>${esc(u)}</option>`).join("")}</select></div>
          <div class="form-group" style="margin:0;"><label>Du</label><input id="pl-j-d1" type="date" class="input" value="${esc(f.date_debut || "")}" /></div>
          <div class="form-group" style="margin:0;"><label>Au</label><input id="pl-j-d2" type="date" class="input" value="${esc(f.date_fin || "")}" /></div>
          <div class="form-group" style="margin:0;"><label>Recherche libre</label><input id="pl-j-q" class="input" placeholder="Classe, matière, valeur…" value="${esc(f.q || "")}" /></div>
        </div>
        <div style="display:flex;gap:8px;margin-top:10px;flex-wrap:wrap;">
          <button class="btn btn-primary" onclick="plApplyJournalFilters()">🔎 Afficher</button>
          <button class="btn btn-outline" onclick="PL.histoFiltres={};plRenderJournalPage(document.getElementById('app-view'))">↺ Effacer les filtres</button>
          <button class="btn btn-emerald" onclick="plPrintJournal()">🖨️ Imprimer (A4)</button>
          <div style="flex:1;text-align:right;font-size:12px;color:#9FB2D4;align-self:center;">${h.lignes.length} modification(s) affichée(s)${h.lignes.length >= 400 ? " (les 400 plus récentes : affinez les filtres)" : ""}</div>
        </div>
      </div>
    </div>
    <div class="card">
      <div class="card-body"><div class="table-wrap"><table class="data-table">
        <thead><tr><th>Date et heure</th><th>Modifié par</th><th>Domaine</th>${f.eleve_id ? "" : "<th>Élève</th>"}<th>Où</th><th>Quoi</th><th>Avant → Après</th><th>Origine</th></tr></thead>
        <tbody>
          ${h.lignes.length ? h.lignes.map((l) => `
            <tr>
              <td style="white-space:nowrap;">${plDateFr(l.horodatage)}</td>
              <td><strong>${esc(l.utilisateur)}</strong>${l.role ? `<div style="font-size:10.5px;opacity:.7;">${esc(l.role)}${l.ip_source ? ` · ${esc(l.ip_source)}` : ""}</div>` : ""}</td>
              <td><span class="badge badge-blue">${esc(l.domaine_libelle)}</span></td>
              ${f.eleve_id ? "" : `<td>${l.eleve_id ? `<a href="#" onclick="event.preventDefault();plOpenJournalEleve(${l.eleve_id})">${esc(l.eleve_libelle)}</a>` : esc(l.eleve_libelle || "—")}</td>`}
              <td style="font-size:12px;">${esc(l.contexte)}</td>
              <td>${esc(l.champ_libelle)}</td>
              <td><span class="pl-old">${plVal(l.ancienne_valeur)}</span> → <span class="pl-new">${plVal(l.nouvelle_valeur)}</span></td>
              <td style="font-size:11.5px;">${esc(l.origine)}</td>
            </tr>`).join("") : `<tr><td colspan="${f.eleve_id ? 7 : 8}" style="text-align:center;padding:18px;color:#64748b;">Aucune modification enregistrée pour ces filtres.</td></tr>`}
        </tbody>
      </table></div>
      ${(h.ancien_journal || []).length ? `
        <h4 style="font-size:13px;margin:16px 0 6px;">📜 Ancien journal (avant la v7.8, texte libre) mentionnant cet élève</h4>
        <div class="table-wrap"><table class="data-table"><thead><tr><th>Date</th><th>Utilisateur</th><th>Action</th><th>Détails</th></tr></thead>
        <tbody>${h.ancien_journal.map((a) => `<tr><td style="white-space:nowrap;">${plDateFr(a.horodatage)}</td><td>${esc(a.utilisateur)}</td><td>${esc(a.action)}</td><td style="font-size:11.5px;">${esc(String(a.details).slice(0, 400))}</td></tr>`).join("")}</tbody></table></div>` : ""}
      </div>
    </div>`;
}

window.plApplyJournalFilters = function () {
  const txt = document.getElementById("pl-j-eleve").value.trim();
  const eid = plResolveEleve(txt);
  PL.histoFiltres = {
    eleve_id: eid,
    eleve_txt: eid ? txt : "",
    domaine: document.getElementById("pl-j-dom").value,
    utilisateur: document.getElementById("pl-j-user").value,
    date_debut: document.getElementById("pl-j-d1").value,
    date_fin: document.getElementById("pl-j-d2").value,
    q: eid ? document.getElementById("pl-j-q").value.trim() : (document.getElementById("pl-j-q").value.trim() || txt),
  };
  plRenderJournalPage(document.getElementById("app-view"));
};

window.plPrintJournal = function () {
  const h = PL.histo;
  if (!h) return;
  const f = PL.histoFiltres || {};
  const td = "border:1px solid #000;padding:3px 5px;font-size:10.5px;vertical-align:top;";
  const filt = [f.eleve_txt && `Élève : ${f.eleve_txt}`, f.domaine && `Domaine : ${(h.domaines || {})[f.domaine]}`, f.utilisateur && `Par : ${f.utilisateur}`,
    f.date_debut && `Du ${plDateFr(f.date_debut)}`, f.date_fin && `au ${plDateFr(f.date_fin)}`, f.q && `Recherche : « ${f.q} »`].filter(Boolean).join(" · ") || "Toutes les modifications récentes";
  openPrintPreviewModal("Journal des modifications", `
    <div class="official-sheet">
      ${renderOfficialHeaderHtml({ showTopDate: true })}
      <h3 style="text-align:center;text-decoration:underline;margin:10px 0 4px;">JOURNAL DES MODIFICATIONS</h3>
      <p style="text-align:center;font-size:11px;margin:0 0 10px;">${esc(filt)} — ${h.lignes.length} ligne(s)</p>
      <table style="width:100%;border-collapse:collapse;">
        <thead><tr>${["Date et heure", "Modifié par", "Domaine", "Élève", "Où", "Quoi", "Avant", "Après", "Origine"].map((x) => `<th style="${td}background:#eee;">${x}</th>`).join("")}</tr></thead>
        <tbody>${h.lignes.map((l) => `<tr><td style="${td}white-space:nowrap;">${plDateFr(l.horodatage)}</td><td style="${td}">${esc(l.utilisateur)}</td><td style="${td}">${esc(l.domaine_libelle)}</td>
          <td style="${td}">${esc(l.eleve_libelle || "")}</td><td style="${td}">${esc(l.contexte)}</td><td style="${td}">${esc(l.champ_libelle)}</td>
          <td style="${td}">${plVal(l.ancienne_valeur)}</td><td style="${td}"><strong>${plVal(l.nouvelle_valeur)}</strong></td><td style="${td}">${esc(l.origine)}</td></tr>`).join("")}</tbody>
      </table>
      <div style="display:flex;justify-content:flex-end;margin-top:22px;font-size:12px;"><div style="text-align:center;">Le Directeur<br><br><br>____________________</div></div>
    </div>`);
};

// La fenêtre de progression élargit temporairement la boîte de dialogue : taille normale à la fermeture
(function plPatchCloseForm() {
  const orig = window.closeFormModal;
  if (!orig) return;
  window.closeFormModal = function () {
    const panel = document.querySelector("#form-modal .modal-panel");
    if (panel && panel.dataset.plWide === "1") { panel.classList.remove("wide"); delete panel.dataset.plWide; }
    return orig.apply(this, arguments);
  };
})();
