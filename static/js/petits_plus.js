// ==========================================================================
// BIOLAB_VISION 7.0 NEBULA — v7.5 « LES PETITS PLUS » (static/js/petits_plus.js)
// 1. Libellés mémorisés (autocomplétion)     5. Créneaux horaires officiels
// 2. Fiche élève : origine + chronologie     6. Suivi des enseignants & Fiche B
// 3. Centre d'édition sécurisée (verrous)    7. Actes administratifs
// 4. Classes attribuées dès l'identification 8. À propos / Concepteur
// ==========================================================================

const PP = { labels: {}, labelsAt: {}, locks: null, suivi: null };
const ppRole = () => (STATE.user && STATE.user.role) || "";
const ppIsDir = () => ppRole() === "DIRECTEUR";
const ppView = () => document.getElementById("app-view");
const ppFmtPct = (v) => (v === null || v === undefined ? "—" : `${Number(v).toFixed(1).replace(".", ",")} %`);
const ppNum = (v) => (v === null || v === undefined || v === "" ? "" : String(v).replace(".", ","));

function ppOpenForm(title, bodyHtml, footerHtml) {
  document.getElementById("form-modal-title").textContent = title;
  document.getElementById("form-modal-body").innerHTML = bodyHtml;
  document.getElementById("form-modal-footer").innerHTML = footerHtml;
  document.getElementById("form-modal").classList.add("open");
}

function ppCard(title, inner, subtitle = "") {
  return `
    <div class="card" style="margin-bottom:14px;">
      <div class="card-header"><div><div class="card-title">${title}</div>${subtitle ? `<div class="card-subtitle">${subtitle}</div>` : ""}</div></div>
      <div class="card-body">${inner}</div>
    </div>`;
}

// ==========================================================================
// 1. LIBELLÉS MÉMORISÉS — autocomplétion de toutes les saisies répétitives
// ==========================================================================
const PP_LABEL_FIELDS = {
  "pay-libelle": "versement",
  "dep-des": "depense",
  "dep-ben": "beneficiaire",
  "arch-motif": "motif_sortie",
  "bil-motif": "motif_billet",
  "cf-obs": "observation_caisse",
  "ins-etab-origine": "etablissement_origine",
  "pp-eleve-origine": "etablissement_origine",
  "edt-salle": "salle",
  "pp-suivi-motif": "motif_absence_prof",
  "pp-suivi-obs": "observation_suivi",
};
// Catégories apprises côté navigateur (les versements/dépenses/motifs sont appris par le serveur)
const PP_CLIENT_LEARN = new Set(["motif_sortie", "motif_billet", "observation_caisse", "salle"]);

async function ppLoadLabels(cat, force = false) {
  const fresh = PP.labelsAt[cat] && Date.now() - PP.labelsAt[cat] < 45000;
  if (!force && fresh) return PP.labels[cat] || [];
  try {
    const r = await api(`/api/libelles?categorie=${encodeURIComponent(cat)}&limit=40`);
    PP.labels[cat] = r.libelles || [];
    PP.labelsAt[cat] = Date.now();
  } catch (_) {
    PP.labels[cat] = PP.labels[cat] || [];
  }
  return PP.labels[cat];
}

function ppFillLabelUi(input, cat) {
  const list = PP.labels[cat] || [];
  let dl = document.getElementById(`pp-dl-${cat}`);
  if (!dl) {
    dl = document.createElement("datalist");
    dl.id = `pp-dl-${cat}`;
    document.body.appendChild(dl);
  }
  dl.innerHTML = list.map((l) => `<option value="${esc(l.libelle)}"></option>`).join("");
  const chips = input.parentElement && input.parentElement.querySelector(`.pp-chips[data-for="${input.id}"]`);
  if (chips) {
    const top = list.slice(0, 6);
    chips.innerHTML = top.length
      ? `<span style="font-size:10.5px;color:#64748b;margin-right:4px;">⭐ Libellés fréquents :</span>` +
        top.map((l, i) => `<button type="button" class="pp-chip" data-i="${i}" title="Utilisé ${l.nb_utilisations} fois">${l.epingle ? "📌 " : ""}${esc(l.libelle)}</button>`).join("")
      : "";
    chips.querySelectorAll(".pp-chip").forEach((b) => {
      b.onclick = () => {
        input.value = top[Number(b.dataset.i)].libelle;
        input.dispatchEvent(new Event("input", { bubbles: true }));
        input.dispatchEvent(new Event("change", { bubbles: true }));
        input.focus();
      };
    });
  }
}

function ppAttachLabels(input) {
  if (!input || input.dataset.ppLabels) return;
  const cat = input.dataset.libelles || PP_LABEL_FIELDS[input.id];
  if (!cat) return;
  input.dataset.ppLabels = "1";
  if (input.tagName === "INPUT") {
    input.setAttribute("list", `pp-dl-${cat}`);
    input.setAttribute("autocomplete", "off");
  }
  const chips = document.createElement("div");
  chips.className = "pp-chips";
  chips.dataset.for = input.id;
  input.insertAdjacentElement("afterend", chips);
  ppLoadLabels(cat).then(() => ppFillLabelUi(input, cat));
  if (PP_CLIENT_LEARN.has(cat)) {
    input.addEventListener("change", () => {
      const v = (input.value || "").trim();
      if (v.length >= 3) api("/api/libelles", { method: "POST", body: { categorie: cat, libelle: v } }).then(() => { PP.labelsAt[cat] = 0; }).catch(() => {});
    });
  }
}

let ppScanScheduled = false;
function ppScanLabelFields() {
  ppScanScheduled = false;
  if (!STATE.user) return;
  Object.keys(PP_LABEL_FIELDS).forEach((id) => {
    const el = document.getElementById(id);
    if (el) ppAttachLabels(el);
  });
  document.querySelectorAll("[data-libelles]").forEach(ppAttachLabels);
}
new MutationObserver(() => {
  if (!ppScanScheduled) {
    ppScanScheduled = true;
    (window.requestAnimationFrame || setTimeout)(ppScanLabelFields);
  }
}).observe(document.documentElement, { childList: true, subtree: true });

(function ppInjectStyles() {
  const st = document.createElement("style");
  st.textContent = `
    .pp-chips{display:flex;flex-wrap:wrap;gap:5px;margin-top:5px;align-items:center;}
    .pp-chip{border:1px solid rgba(34,211,238,.45);background:rgba(34,211,238,.10);color:#0e7490;border-radius:999px;padding:2px 9px;font-size:11px;font-weight:700;cursor:pointer;}
    .pp-chip:hover{background:rgba(34,211,238,.25);}
    .pp-lock{display:inline-flex;align-items:center;gap:6px;border-radius:999px;padding:3px 10px;font-size:11.5px;font-weight:800;}
    .pp-lock.ouvert{background:rgba(16,185,129,.14);color:#047857;border:1px solid rgba(16,185,129,.4);}
    .pp-lock.verrouille{background:rgba(245,158,11,.14);color:#b45309;border:1px solid rgba(245,158,11,.45);}
    .pp-lock.edition{background:rgba(139,92,246,.14);color:#6d28d9;border:1px solid rgba(139,92,246,.45);}
    .pp-edt-grid td,.pp-edt-grid th{text-align:center;vertical-align:middle;}
    .pp-edt-grid .pp-pause td{background:repeating-linear-gradient(45deg,rgba(148,163,184,.10),rgba(148,163,184,.10) 6px,transparent 6px,transparent 12px);font-size:11px;font-weight:800;color:#64748b;letter-spacing:.5px;}
    .pp-timeline{border-left:3px solid #22D3EE;margin-left:8px;padding-left:14px;}
    .pp-tl-item{position:relative;margin-bottom:9px;}
    .pp-tl-item:before{content:"";position:absolute;left:-21px;top:5px;width:11px;height:11px;border-radius:50%;background:#2563EB;border:2px solid #EAF2FF;}
    .pp-apropos-need{border-radius:12px;padding:12px 14px;background:rgba(37,99,235,.08);border:1px solid rgba(37,99,235,.25);}
  `;
  document.head.appendChild(st);
})();

// ==========================================================================
// 2. FICHE ÉLÈVE : établissement d'origine + chronologie complète
// ==========================================================================
async function ppEnhanceParcoursModal(data) {
  const body = document.getElementById("form-modal-body");
  if (!body || !data || !data.eleve) return;
  const e = data.eleve;
  const canEdit = ["DIRECTEUR", "CENSEUR"].includes(ppRole());
  const box = document.createElement("div");
  box.innerHTML = `
    <div style="display:flex;gap:10px;align-items:end;flex-wrap:wrap;margin:-4px 0 14px;padding:10px 12px;border-radius:11px;border:1px dashed rgba(34,211,238,.4);">
      <div class="form-group" style="flex:1;min-width:240px;margin:0;">
        <label>🏫 Établissement d'origine (optionnel)</label>
        <input type="text" id="pp-eleve-origine" class="input" value="${esc(e.etablissement_origine || "")}" ${canEdit ? "" : "disabled"} placeholder="Ex: École primaire de Tibga" />
      </div>
      ${canEdit ? `<button type="button" class="btn btn-sm btn-primary" onclick="ppSaveEleveOrigine(${e.id})">💾 Enregistrer</button>` : ""}
    </div>`;
  const first = body.firstElementChild;
  if (first && first.nextSibling) body.insertBefore(box, first.nextSibling);
  else body.appendChild(box);

  const tl = document.createElement("div");
  tl.innerHTML = `<h4 style="font-size:13.5px;color:#EAF2FF;margin:14px 0 8px;">🕓 Chronologie complète du dossier</h4><div id="pp-chrono">Chargement…</div>`;
  body.appendChild(tl);
  try {
    const r = await api(`/api/eleve_chronologie?eleve_id=${e.id}`);
    const evs = r.evenements || [];
    document.getElementById("pp-chrono").innerHTML = evs.length
      ? `<div class="pp-timeline">${evs.map((ev) => `
          <div class="pp-tl-item">
            <div style="font-size:11px;color:#9FB2D4;">${esc(ev.date || "—")} · <span class="badge badge-blue" style="font-size:10px;">${esc(ev.categorie)}</span></div>
            <div style="font-weight:800;color:#EAF2FF;font-size:12.5px;">${ev.icone || "•"} ${esc(ev.titre)}</div>
            ${ev.detail ? `<div style="font-size:11.5px;color:#9FB2D4;">${esc(ev.detail)}</div>` : ""}
          </div>`).join("")}</div>`
      : `<p style="color:#9FB2D4;font-size:12px;">Aucun événement enregistré.</p>`;
  } catch (err) {
    const c = document.getElementById("pp-chrono");
    if (c) c.textContent = err.message;
  }
}

async function ppSaveEleveOrigine(eleveId) {
  try {
    await api("/api/eleves_complements", { method: "POST", body: { eleve_id: eleveId, etablissement_origine: document.getElementById("pp-eleve-origine").value } });
    PP.labelsAt.etablissement_origine = 0;
    showToast("Établissement d'origine enregistré dans la fiche de l'élève.");
  } catch (err) {
    showToast(err.message, true);
  }
}

// ==========================================================================
// 3. CENTRE D'ÉDITION SÉCURISÉE (verrous des paramètres critiques)
// ==========================================================================
async function ppLoadLocks() {
  const r = await api("/api/verrous");
  PP.locks = r.verrous || [];
  return PP.locks;
}
const ppLockOf = (dom) => (PP.locks || []).find((x) => x.domaine === dom) || { modifiable: true, etat: "OUVERT" };

function ppLockBadge(l) {
  if (l.etat === "VERROUILLE") return `<span class="pp-lock verrouille">🔒 Validé &amp; verrouillé${l.valide_le ? ` le ${esc(l.valide_le.slice(0, 16))}` : ""}${l.valide_par ? ` par ${esc(l.valide_par)}` : ""}</span>`;
  if (l.etat === "EDITION") return `<span class="pp-lock edition">✏️ Édition rouverte jusqu'à ${esc((l.edition_jusqu_a || "").slice(11, 16))}</span>`;
  return `<span class="pp-lock ouvert">🟢 Ouvert (non encore validé)</span>`;
}

async function ppRenderCentreEdition(inner) {
  if (!ppIsDir()) {
    inner.innerHTML = `<div class="rule-banner">Le Centre d'édition sécurisée est réservé au Directeur.</div>`;
    return;
  }
  inner.innerHTML = "Chargement…";
  const [st, cr] = await Promise.all([api("/api/edition_securisee/structure"), api("/api/creneaux_horaires")]);
  PP.locks = st.verrous;
  PP.structure = st;
  PP.creneauxEdit = JSON.parse(JSON.stringify(cr.creneaux || []));
  const p = STATE.parametres || {};
  const L = (d) => ppLockOf(d);
  const dis = (d) => (L(d).modifiable ? "" : "disabled");

  const locksHtml = `
    <div class="rule-banner"><strong>Principe :</strong> le Directeur saisit ou corrige les valeurs critiques, puis clique sur <em>Valider &amp; verrouiller</em>.
      Elles deviennent alors <strong>non modifiables dans les écrans courants</strong> (classes, notes, caisse…). Pour les changer de nouveau :
      <em>Rouvrir l'édition</em> (mot de passe du Directeur exigé, fenêtre de ${20} minutes, motif tracé au journal d'audit).</div>
    <div class="table-wrap"><table class="data-table">
      <thead><tr><th>Paramètre critique</th><th>État</th><th>Action</th></tr></thead>
      <tbody>${PP.locks.map((l) => `
        <tr><td><strong>${esc(l.label)}</strong>${l.motif && l.etat === "EDITION" ? `<div style="font-size:11px;color:#64748b;">Motif : ${esc(l.motif)}</div>` : ""}</td>
            <td>${ppLockBadge(l)}</td>
            <td style="white-space:nowrap;">${l.modifiable
              ? `<button class="btn btn-sm btn-emerald" onclick="ppValidateLock('${l.domaine}')">✅ Valider &amp; verrouiller</button>`
              : `<button class="btn btn-sm btn-outline" onclick="ppReopenLockModal('${l.domaine}')">🔓 Rouvrir l'édition</button>`}</td></tr>`).join("")}
      </tbody></table></div>
    <div style="margin-top:10px;text-align:right;"><button class="btn btn-primary btn-sm" onclick="ppValidateLock('ALL')">🔒 Tout valider &amp; verrouiller</button></div>`;

  const cmByKey = {};
  st.classe_matieres.forEach((cm) => { cmByKey[`${cm.classe_id}_${cm.matiere_id}`] = cm; });
  const usedMat = st.matieres.filter((m) => st.classe_matieres.some((cm) => cm.matiere_id === m.id));
  const structHtml = `
    <div style="margin-bottom:8px;">${ppLockBadge(L("classes_noms"))} ${ppLockBadge(L("frais_scolarite"))} ${ppLockBadge(L("coefficients"))}</div>
    <div class="table-wrap"><table class="data-table">
      <thead><tr><th>Classe (nom affiché partout)</th><th>Niveau</th><th>Frais de scolarité (FCFA)</th><th>Cotisation APE (FCFA)</th></tr></thead>
      <tbody>${st.classes.map((c) => `
        <tr><td><input class="input pp-cls-nom" data-id="${c.id}" data-old="${esc(c.nom)}" value="${esc(c.nom)}" ${dis("classes_noms")} style="max-width:170px;padding:5px 8px;" /></td>
            <td>${esc(c.niveau || "")} <span style="font-size:11px;color:#64748b;">${esc(c.serie || "")}</span></td>
            <td><input type="number" class="input pp-cls-fs" data-id="${c.id}" data-old="${c.frais_scolarite}" value="${c.frais_scolarite}" ${dis("frais_scolarite")} style="max-width:120px;padding:5px 8px;" /></td>
            <td><input type="number" class="input pp-cls-ape" data-id="${c.id}" data-old="${c.frais_ape}" value="${c.frais_ape}" ${dis("frais_scolarite")} style="max-width:120px;padding:5px 8px;" /></td></tr>`).join("")}
      </tbody></table></div>
    <h4 style="margin:14px 0 6px;font-size:13px;">Coefficients des matières par classe</h4>
    <div class="table-wrap"><table class="data-table" style="font-size:12px;">
      <thead><tr><th>Classe</th>${usedMat.map((m) => `<th title="${esc(m.nom)}">${esc(m.code)}</th>`).join("")}</tr></thead>
      <tbody>${st.classes.map((c) => `
        <tr><td><strong>${esc(c.nom)}</strong></td>${usedMat.map((m) => {
          const cm = cmByKey[`${c.id}_${m.id}`];
          return cm ? `<td><input type="number" min="1" max="10" class="input pp-coef" data-cm="${cm.cm_id}" data-old="${cm.coefficient}" value="${cm.coefficient}" ${dis("coefficients")} style="width:54px;padding:3px 5px;text-align:center;" /></td>` : `<td style="color:#cbd5e1;">—</td>`;
        }).join("")}</tr>`).join("")}
      </tbody></table></div>
    <div style="display:flex;justify-content:flex-end;gap:8px;margin-top:10px;">
      <button class="btn btn-primary" onclick="ppSaveStructure()">💾 Enregistrer les modifications</button>
    </div>`;

  const creneauxHtml = `
    <div style="margin-bottom:8px;">${ppLockBadge(L("creneaux_horaires"))}</div>
    <div id="pp-creneaux-editor"></div>`;

  const signKeys = [
    ["chef_etablissement_titre", "Titre du signataire (ex. Le Directeur)"], ["chef_etablissement_nom", "Nom du Directeur (signataire)"],
    ["chef_etablissement_grade", "Grade / emploi sous la signature"], ["chef_etablissement_matricule", "Matricule du Directeur (Fiche B §2)"],
    ["chef_etablissement_emploi", "Emploi du Directeur (Fiche B §2)"], ["chef_etablissement_categorie", "Catégorie (Fiche B §2)"],
    ["chef_etablissement_echelle", "Échelle (Fiche B §2)"], ["chef_etablissement_classe", "Classe (Fiche B §2)"],
    ["chef_etablissement_echelon", "Échelon (Fiche B §2)"], ["intendant_nom", "Nom de l'Intendant (certificat administratif)"],
    ["intendant_titre", "Titre de l'Intendant"], ["nom_etablissement_courant", "Nom courant dans les actes (ex. CEG de Diabo)"],
    ["province", "Province (ex. Gourma)"], ["numero_acte_suffixe", "Suffixe de numérotation des actes"],
    ["ministere_institution_agent", "Ministère/ Institution de l'agent (Fiche B, rubrique 1)"],
  ];
  const signHtml = `
    <div class="form-grid">${signKeys.map(([k, lbl]) => `
      <div class="form-group"><label>${esc(lbl)}</label><input class="input pp-sign" data-k="${k}" value="${esc(p[k] || "")}" /></div>`).join("")}
      <div class="form-group" style="grid-column:1/-1;"><label>En-tête des actes administratifs (un bloc par paragraphe, séparés par une ligne vide — les séparateurs ******** / ………… du modèle sont ajoutés automatiquement)</label>
        <textarea class="input pp-sign" data-k="entete_actes" rows="12" style="font-family:Arial,sans-serif;font-weight:bold;font-size:12px;text-transform:uppercase;">${esc(p.entete_actes || "")}</textarea></div>
    </div>
    <div style="font-size:11.5px;color:#64748b;margin-top:6px;">Les ampliations, la devise (« La Patrie ou la Mort, Nous Vaincrons ») et les formules des certificats sont reprises mot pour mot des modèles. Le titre, le nom du signataire et le suffixe de numérotation font partie de l'<em>en-tête officiel</em> : une fois validé, il faut rouvrir ce domaine pour les modifier.</div>
    <div style="text-align:right;margin-top:8px;"><button class="btn btn-primary" onclick="ppSaveSignataires()">💾 Enregistrer les signataires</button></div>`;

  inner.innerHTML =
    ppCard("🔐 Verrous des paramètres critiques", locksHtml) +
    ppCard("🏫 Structure : noms des classes, frais &amp; coefficients", structHtml, "Ex. renommer « 6e A » en « 6e », ajuster un coefficient, puis valider") +
    ppCard("🕒 Créneaux horaires de l'emploi du temps", creneauxHtml, "Matin 07h00–09h55 · Récréation 09h55–10h10 · Fin de matinée 10h10–12h00 · Après-midi 15h00–18h00") +
    ppCard("✍️ Signataires, numérotation &amp; Fiche B", signHtml) +
    ppCard("🏷️ Libellés mémorisés (saisies répétitives)", `<div id="pp-labels-admin">Chargement…</div>`);
  ppRenderCreneauxEditor();
  ppRenderLabelsAdmin("versement");
}

async function ppValidateLock(dom) {
  const msg = dom === "ALL" ? "Valider et verrouiller TOUS les paramètres critiques ?" : "Valider et verrouiller ce paramètre ? Il ne sera plus modifiable dans les écrans courants.";
  if (!confirm(msg)) return;
  try {
    await api("/api/verrous/valider", { method: "POST", body: { domaine: dom } });
    showToast("🔒 Valeurs validées et verrouillées.");
    renderParametres(ppView());
  } catch (err) { showToast(err.message, true); }
}

function ppReopenLockModal(dom) {
  const l = ppLockOf(dom);
  ppOpenForm(`🔓 Rouvrir l'édition — ${l.label}`, `
    <div class="rule-banner">Opération sensible tracée au journal d'audit. L'édition se referme automatiquement après 20 minutes ou dès que vous revalidez.</div>
    <div class="form-grid">
      <div class="form-group"><label>Mot de passe du Directeur *</label><input type="password" id="pp-reopen-pwd" class="input" autocomplete="current-password" /></div>
      <div class="form-group"><label>Motif de la modification *</label><input type="text" id="pp-reopen-motif" class="input" placeholder="Ex: fusion des classes de 6e, nouvelle note ministérielle…" /></div>
    </div>`, `
    <button class="btn btn-outline" onclick="closeFormModal()">Annuler</button>
    <button class="btn btn-primary" onclick="ppReopenLock('${dom}')">🔓 Rouvrir</button>`);
}

async function ppReopenLock(dom) {
  const motif = document.getElementById("pp-reopen-motif").value.trim();
  if (!motif) return showToast("Indiquez le motif de la modification.", true);
  try {
    await api("/api/verrous/rouvrir", { method: "POST", body: { domaine: dom, mot_de_passe: document.getElementById("pp-reopen-pwd").value, motif } });
    closeFormModal();
    showToast("✏️ Édition rouverte pour 20 minutes. Pensez à revalider.");
    renderParametres(ppView());
  } catch (err) { showToast(err.message, true); }
}

async function ppSaveStructure() {
  const classes = {};
  const put = (id, k, v) => { classes[id] = classes[id] || { id: Number(id) }; classes[id][k] = v; };
  document.querySelectorAll(".pp-cls-nom").forEach((i) => { if (!i.disabled && i.value.trim() !== i.dataset.old) put(i.dataset.id, "nom", i.value.trim()); });
  document.querySelectorAll(".pp-cls-fs").forEach((i) => { if (!i.disabled && i.value !== i.dataset.old) put(i.dataset.id, "frais_scolarite", Number(i.value)); });
  document.querySelectorAll(".pp-cls-ape").forEach((i) => { if (!i.disabled && i.value !== i.dataset.old) put(i.dataset.id, "frais_ape", Number(i.value)); });
  const coefficients = [];
  document.querySelectorAll(".pp-coef").forEach((i) => { if (!i.disabled && i.value !== i.dataset.old) coefficients.push({ cm_id: Number(i.dataset.cm), coefficient: Number(i.value) }); });
  const payload = { classes: Object.values(classes), coefficients };
  if (!payload.classes.length && !coefficients.length) return showToast("Aucune modification à enregistrer.");
  try {
    const r = await api("/api/edition_securisee/structure", { method: "POST", body: payload });
    await bootstrapApp();
    showToast(`${r.nb_modifications} modification(s) enregistrée(s). Validez ensuite pour verrouiller.`);
    renderParametres(ppView());
  } catch (err) { showToast(err.message, true); }
}

async function ppSaveSignataires() {
  const body = {};
  document.querySelectorAll(".pp-sign").forEach((i) => { body[i.dataset.k] = i.value.trim(); });
  try {
    const r = await api("/api/parametres", { method: "POST", body });
    if (r.parametres) STATE.parametres = { ...STATE.parametres, ...r.parametres };
    showToast("Signataires et paramètres des actes enregistrés.");
  } catch (err) { showToast(err.message, true); }
}

function ppRenderCreneauxEditor() {
  const box = document.getElementById("pp-creneaux-editor");
  if (!box) return;
  const editable = ppLockOf("creneaux_horaires").modifiable;
  const dis = editable ? "" : "disabled";
  box.innerHTML = `
    <div class="table-wrap"><table class="data-table">
      <thead><tr><th>Période</th><th>Début</th><th>Fin</th><th>Type</th>${editable ? "<th></th>" : ""}</tr></thead>
      <tbody>${PP.creneauxEdit.map((s, i) => `
        <tr style="${s.type === "pause" ? "background:rgba(148,163,184,.12);" : ""}">
          <td><input class="input" value="${esc(s.periode || "")}" ${dis} onchange="PP.creneauxEdit[${i}].periode=this.value" style="padding:4px 7px;" /></td>
          <td><input class="input" value="${esc(s.debut)}" ${dis} onchange="PP.creneauxEdit[${i}].debut=this.value" style="width:80px;padding:4px 7px;" /></td>
          <td><input class="input" value="${esc(s.fin)}" ${dis} onchange="PP.creneauxEdit[${i}].fin=this.value" style="width:80px;padding:4px 7px;" /></td>
          <td><select class="input" ${dis} onchange="PP.creneauxEdit[${i}].type=this.value" style="padding:4px 7px;">
                <option value="cours" ${s.type !== "pause" ? "selected" : ""}>Cours</option>
                <option value="pause" ${s.type === "pause" ? "selected" : ""}>Pause / Récréation</option></select></td>
          ${editable ? `<td><button class="btn btn-sm btn-danger-soft" onclick="PP.creneauxEdit.splice(${i},1);ppRenderCreneauxEditor()">✕</button></td>` : ""}
        </tr>`).join("")}
      </tbody></table></div>
    ${editable ? `<div style="display:flex;justify-content:space-between;margin-top:8px;">
      <button class="btn btn-sm btn-outline" onclick="ppAddCreneau()">+ Ajouter un créneau (après le dernier)</button>
      <button class="btn btn-primary btn-sm" onclick="ppSaveCreneaux()">💾 Enregistrer les créneaux</button></div>` : ""}`;
}

function ppAddCreneau() {
  const last = PP.creneauxEdit[PP.creneauxEdit.length - 1];
  const m = /(\d{1,2})h(\d{2})/.exec(last ? last.fin : "17h00") || [0, "17", "00"];
  const h = Number(m[1]);
  PP.creneauxEdit.push({ debut: `${String(h).padStart(2, "0")}h${m[2]}`, fin: `${String(h + 1).padStart(2, "0")}h${m[2]}`, type: "cours", periode: "Après-midi" });
  ppRenderCreneauxEditor();
}

async function ppSaveCreneaux() {
  try {
    const r = await api("/api/creneaux_horaires", { method: "POST", body: { creneaux: PP.creneauxEdit } });
    STATE.parametres.creneaux_horaires = JSON.stringify(r.creneaux);
    showToast("Créneaux horaires enregistrés.");
    renderParametres(ppView());
  } catch (err) { showToast(err.message, true); }
}

async function ppRenderLabelsAdmin(cat) {
  const box = document.getElementById("pp-labels-admin");
  if (!box) return;
  const r = await api(`/api/libelles?categorie=${encodeURIComponent(cat)}&limit=200`);
  const cats = r.categories || {};
  box.innerHTML = `
    <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:end;margin-bottom:10px;">
      <div class="form-group" style="min-width:260px;margin:0;"><label>Catégorie</label>
        <select class="input" onchange="ppRenderLabelsAdmin(this.value)">${Object.entries(cats).map(([k, v]) => `<option value="${k}" ${k === cat ? "selected" : ""}>${esc(v)}</option>`).join("")}</select></div>
      <div class="form-group" style="flex:1;min-width:220px;margin:0;"><label>Nouveau libellé</label><input class="input" id="pp-new-label" placeholder="Saisir puis Ajouter" /></div>
      <button class="btn btn-primary btn-sm" onclick="ppAddLabel('${cat}')">+ Ajouter (épinglé)</button>
    </div>
    <div class="table-wrap"><table class="data-table"><thead><tr><th>Libellé</th><th>Utilisations</th><th>Dernier usage</th><th>Actions</th></tr></thead>
      <tbody>${(r.libelles || []).map((l) => `
        <tr><td>${l.epingle ? "📌 " : ""}<strong>${esc(l.libelle)}</strong></td><td>${l.nb_utilisations}</td><td>${esc((l.dernier_usage || "—").slice(0, 16))}</td>
          <td style="white-space:nowrap;"><button class="btn btn-sm btn-outline" onclick="ppPinLabel('${cat}', ${JSON.stringify(l.libelle).replace(/"/g, "&quot;")}, ${l.epingle ? "false" : "true"})">${l.epingle ? "Désépingler" : "📌 Épingler"}</button>
              <button class="btn btn-sm btn-danger-soft" onclick="ppDeleteLabel(${l.id}, '${cat}')">🗑️</button></td></tr>`).join("") || `<tr><td colspan="4">Aucun libellé.</td></tr>`}
      </tbody></table></div>`;
}

async function ppAddLabel(cat) {
  const v = document.getElementById("pp-new-label").value.trim();
  if (!v) return;
  try { await api("/api/libelles", { method: "POST", body: { categorie: cat, libelle: v, epingle: true } }); PP.labelsAt[cat] = 0; ppRenderLabelsAdmin(cat); }
  catch (err) { showToast(err.message, true); }
}
async function ppPinLabel(cat, lb, pin) {
  try { await api("/api/libelles", { method: "POST", body: { categorie: cat, libelle: lb, epingle: pin } }); PP.labelsAt[cat] = 0; ppRenderLabelsAdmin(cat); }
  catch (err) { showToast(err.message, true); }
}
async function ppDeleteLabel(id, cat) {
  try { await api("/api/libelles/supprimer", { method: "POST", body: { id } }); PP.labelsAt[cat] = 0; ppRenderLabelsAdmin(cat); }
  catch (err) { showToast(err.message, true); }
}

// Bandeau « valeurs verrouillées » sur l'écran courant des classes
(function ppWrapRenderClasses() {
  const orig = window.renderClasses;
  if (typeof orig !== "function") return;
  window.renderClasses = async function (view) {
    await orig(view);
    try {
      await ppLoadLocks();
      const locked = ["classes_noms", "coefficients"].map(ppLockOf).filter((l) => !l.modifiable);
      if (locked.length && view) {
        const b = document.createElement("div");
        b.className = "rule-banner";
        b.innerHTML = `🔒 <strong>Valeurs validées par le Directeur :</strong> ${locked.map((l) => esc(l.label)).join(" · ")}. ` +
          `Modification uniquement via <em>Paramètres › Centre d'édition sécurisée</em>. L'affectation des enseignants reste libre.`;
        view.insertBefore(b, view.firstChild);
      }
    } catch (_) {}
  };
})();

// ==========================================================================
// 4 & 5 & 6 & 7. ESPACE ENSEIGNANTS (5 onglets)
// ==========================================================================
function centerActiveTeachersTab() {
  const tabs = document.querySelector(".teachers-tabs");
  const active = tabs?.querySelector(".teachers-tab.active");
  if (!tabs || !active || tabs.scrollWidth <= tabs.clientWidth) return;
  tabs.scrollTo({
    left: Math.max(0, active.offsetLeft - (tabs.clientWidth - active.offsetWidth) / 2),
    behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth",
  });
}

function handleTeachersTabKeydown(ev) {
  const keys = ["ArrowLeft", "ArrowRight", "Home", "End"];
  if (!keys.includes(ev.key)) return;
  const tabs = [...ev.currentTarget.querySelectorAll(".teachers-tab")];
  if (!tabs.length) return;
  const current = Math.max(0, tabs.indexOf(document.activeElement));
  let next = current;
  if (ev.key === "ArrowLeft") next = (current - 1 + tabs.length) % tabs.length;
  if (ev.key === "ArrowRight") next = (current + 1) % tabs.length;
  if (ev.key === "Home") next = 0;
  if (ev.key === "End") next = tabs.length - 1;
  ev.preventDefault();
  window._teachersFocusTabId = tabs[next].id;
  tabs[next].click();
}

function finishTeachersRender() {
  const focusTabId = window._teachersFocusTabId || "";
  window._teachersFocusTabId = "";
  requestAnimationFrame(() => {
    centerActiveTeachersTab();
    if (focusTabId) document.getElementById(focusTabId)?.focus({ preventScroll: true });
  });
}

window.renderEnseignants = async function ppRenderEnseignants(view) {
  await bootstrapApp();
  const profsRes = await api("/api/enseignants");
  STATE.enseignants = profsRes.enseignants || [];
  if (!STATE.selectedProfId && STATE.enseignants.length) STATE.selectedProfId = STATE.enseignants[0].id;
  if (STATE.selectedProfId && !STATE.enseignants.some((p) => p.id === STATE.selectedProfId) && STATE.enseignants.length) STATE.selectedProfId = STATE.enseignants[0].id;
  const tab = STATE.profSubtab || "profs";
  const teacherTabs = [
    ["profs", "👨‍🏫", `Identification (${STATE.enseignants.length})`, "Identification et mots de passe"],
    ["repartition", "🏫", "Répartition", "Répartition et réaffectation des classes"],
    ["edt", "🗓️", "Emplois du temps", "Emplois du temps des enseignants"],
    ["suivi", "📋", "Suivi & Fiche B", "Suivi et notation annuelle"],
    ["actes", "📜", "Actes", "Actes administratifs"],
  ];
  view.innerHTML = `
    <div class="card teachers-workspace">
      <div class="subtabs teachers-tabs" role="tablist" aria-label="Gestion des enseignants" onkeydown="handleTeachersTabKeydown(event)">
        ${teacherTabs.map(([id, icon, label, fullLabel], idx) => `
          <button type="button" class="subtab teachers-tab ${tab === id ? "active" : ""}"
            id="teachers-tab-${id}" data-tab="${id}" role="tab" aria-selected="${tab === id}"
            aria-controls="profs-inner-body" aria-label="${esc(fullLabel)}" tabindex="${tab === id ? "0" : "-1"}"
            onclick="STATE.profSubtab='${id}';navigateTo('enseignants')">
            <span class="teachers-tab-number">${String(idx + 1).padStart(2, "0")}</span>
            <span class="teachers-tab-icon" aria-hidden="true">${icon}</span><span>${esc(label)}</span>
          </button>
        `).join("")}
      </div>
      <div class="card-body" id="profs-inner-body" role="tabpanel" aria-labelledby="teachers-tab-${esc(tab)}">Chargement…</div>
    </div>`;
  const inner = document.getElementById("profs-inner-body");
  if (tab === "profs") renderProfsIdentificationTab(inner);
  else if (tab === "repartition") { renderProfsRepartitionTab(inner); ppAppendAffectHistory(inner); }
  else if (tab === "edt") await renderProfsEdtTab(inner);
  else if (tab === "suivi") await ppRenderSuiviTab(inner);
  else await ppRenderActesTab(inner);
  finishTeachersRender();
};

async function ppAppendAffectHistory(container) {
  const pid = Number(STATE.selectedProfId || 0);
  if (!pid) return;
  const div = document.createElement("div");
  div.style.marginTop = "16px";
  div.innerHTML = `<h4 style="font-size:13px;margin-bottom:6px;">🔁 Historique des affectations / réaffectations (en cours d'année)</h4><div id="pp-aff-hist">Chargement…</div>`;
  container.appendChild(div);
  try {
    const r = await api(`/api/historique_affectations?enseignant_id=${pid}`);
    const h = r.historique || [];
    document.getElementById("pp-aff-hist").innerHTML = h.length
      ? `<div class="table-wrap"><table class="data-table" style="font-size:12px;"><thead><tr><th>Date</th><th>Action</th><th>Classe</th><th>Matière</th><th>Par</th></tr></thead><tbody>
          ${h.map((x) => `<tr><td>${esc(x.horodatage.slice(0, 16))}</td><td><span class="badge ${x.action === "AJOUT" ? "badge-green" : "badge-amber"}">${x.action === "AJOUT" ? "➕ Attribuée" : "➖ Retirée"}</span></td><td>${esc(x.classe_nom || "")}</td><td>${esc(x.matiere_nom || "")}</td><td>${esc(x.auteur)}</td></tr>`).join("")}
        </tbody></table></div>`
      : `<p style="font-size:12px;color:#64748b;">Aucun changement enregistré pour l'instant. Cochez / décochez les classes ci-dessus puis enregistrez : chaque remaniement est tracé ici.</p>`;
  } catch (_) {}
}

// ---------- 4. Nouveau professeur : attribution des classes dès l'identification ----------
const _ppOrigOpenNewProf = window.openNewProfModal;
window.openNewProfModal = function () {
  _ppOrigOpenNewProf();
  const body = document.getElementById("form-modal-body");
  const sec = document.createElement("div");
  sec.innerHTML = `
    <h4 style="margin:16px 0 6px;font-size:13.5px;">🏫 Classes attribuées dès maintenant <span style="font-weight:400;font-size:12px;color:#64748b;">(facultatif — modifiable à tout moment dans « Répartition / Réaffectation »)</span></h4>
    <div id="np-affect-box"></div>`;
  body.appendChild(sec);
  ["np-m1", "np-m2"].forEach((id) => document.getElementById(id)?.addEventListener("change", ppRenderNewProfAffect));
  ppRenderNewProfAffect();
};

function ppRenderNewProfAffect() {
  const box = document.getElementById("np-affect-box");
  if (!box) return;
  const kept = new Set([...box.querySelectorAll(".np-aff:checked")].map((c) => `${c.dataset.cid}_${c.dataset.mid}`));
  const mids = [document.getElementById("np-m1")?.value, document.getElementById("np-m2")?.value].filter(Boolean).map(Number);
  const mats = STATE.matieres.filter((m) => mids.includes(m.id));
  box.innerHTML = mats.map((m) => `
    <div style="margin-bottom:8px;"><div style="font-weight:800;font-size:12.5px;margin-bottom:4px;">📘 ${esc(m.nom)}</div>
      <div style="display:flex;flex-wrap:wrap;gap:8px;">${STATE.classes.map((c) => {
        const k = `${c.id}_${m.id}`;
        return `<label style="display:flex;align-items:center;gap:5px;padding:4px 9px;border:1px solid rgba(148,163,184,.35);border-radius:9px;font-size:12px;cursor:pointer;">
          <input type="checkbox" class="np-aff" data-cid="${c.id}" data-mid="${m.id}" ${kept.has(k) ? "checked" : ""} /> ${esc(c.nom)}
          <input type="number" class="input np-aff-vh" id="np-vh-${k}" value="3" min="1" max="12" title="Heures / semaine" style="width:48px;padding:2px 4px;" />h</label>`;
      }).join("")}</div></div>`).join("") || `<p style="font-size:12px;color:#64748b;">Choisissez d'abord la ou les matières dispensées.</p>`;
}

window.submitNewProf = async function () {
  const nom = document.getElementById("np-nom").value.trim();
  const nom_utilisateur = document.getElementById("np-user").value.trim() || nom;
  const pwd = document.getElementById("np-pwd").value.trim();
  if (!nom) return showToast("Le nom du professeur est obligatoire.", true);
  if (pwd && pwd.length < 8) return showToast("Le mot de passe provisoire doit contenir au moins 8 caractères (ou laissez vide pour en générer un).", true);
  const affectations = [...document.querySelectorAll(".np-aff:checked")].map((c) => ({
    classe_id: Number(c.dataset.cid), matiere_id: Number(c.dataset.mid),
    volume_horaire: Number(document.getElementById(`np-vh-${c.dataset.cid}_${c.dataset.mid}`)?.value || 3),
  }));
  try {
    const res = await api("/api/enseignants", {
      method: "POST",
      body: {
        nom_complet: nom, nom_utilisateur,
        matiere_id_1: Number(document.getElementById("np-m1").value),
        matiere_id_2: document.getElementById("np-m2").value ? Number(document.getElementById("np-m2").value) : null,
        mot_de_passe_prof: pwd, statut: document.getElementById("np-statut").value,
        telephone: document.getElementById("np-tel").value, taux_horaire: Number(document.getElementById("np-taux").value || 0),
        heures_mois: 0, affectations,
      },
    });
    closeFormModal();
    STATE.selectedProfId = res.enseignant_id;
    STATE.profSubtab = "repartition";
    if (res.mot_de_passe_provisoire) {
      alert(`Compte créé pour ${nom}.\n\nIdentifiant : ${res.identifiant}\nMot de passe provisoire : ${res.mot_de_passe_provisoire}\n\nRemettez-le en main propre : le professeur devra le changer à sa première connexion.`);
    }
    showToast(res.nb_affectations ? `Professeur ${nom} identifié avec ${res.nb_affectations} classe(s) attribuée(s).` : `Professeur ${nom} identifié ! Attribuez-lui maintenant ses classes.`);
    renderEnseignants(ppView());
  } catch (err) { showToast(err.message, true); }
};

const _ppOrigOpenEditProf = window.openEditProfModal;
window.openEditProfModal = function (profId) {
  _ppOrigOpenEditProf(profId);
  const f = document.getElementById("form-modal-footer");
  if (f) f.insertAdjacentHTML("afterbegin", `<button class="btn btn-outline" onclick="closeFormModal();STATE.selectedProfId=${profId};STATE.profSubtab='repartition';renderEnseignants(document.getElementById('app-view'))">🏫 Réaffecter ses classes</button>`);
};

// ---------- 5. Créneaux horaires officiels ----------
const PP_DEFAULT_CRENEAUX = [
  { ordre: 1, debut: "07h00", fin: "07h55", type: "cours", periode: "Matin" },
  { ordre: 2, debut: "07h55", fin: "08h55", type: "cours", periode: "Matin" },
  { ordre: 3, debut: "08h55", fin: "09h55", type: "cours", periode: "Matin" },
  { ordre: 0, debut: "09h55", fin: "10h10", type: "pause", periode: "Récréation" },
  { ordre: 4, debut: "10h10", fin: "11h05", type: "cours", periode: "Fin de matinée" },
  { ordre: 5, debut: "11h05", fin: "12h00", type: "cours", periode: "Fin de matinée" },
  { ordre: 0, debut: "12h00", fin: "15h00", type: "pause", periode: "Pause méridienne" },
  { ordre: 6, debut: "15h00", fin: "16h00", type: "cours", periode: "Après-midi" },
  { ordre: 7, debut: "16h00", fin: "17h00", type: "cours", periode: "Après-midi" },
  { ordre: 8, debut: "17h00", fin: "18h00", type: "cours", periode: "Après-midi" },
];
function ppSlots() {
  try {
    const s = JSON.parse(STATE.parametres?.creneaux_horaires || "null");
    if (Array.isArray(s) && s.length) return s;
  } catch (_) {}
  return PP_DEFAULT_CRENEAUX;
}
function ppMin(t) {
  const m = /(\d{1,2})\s*[hH:]\s*(\d{2})?/.exec(String(t || ""));
  return m ? Number(m[1]) * 60 + Number(m[2] || 0) : null;
}
function ppRange(label) {
  const parts = String(label || "").split(/\s*[-–—]\s*/);
  if (parts.length < 2) return null;
  const a = ppMin(parts[0]), b = ppMin(parts[1]);
  return a !== null && b !== null && b > a ? [a, b] : null;
}

window.renderEdtTableHtml = function (creneaux, allowDelete = false) {
  const jours = ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi"];
  if (!creneaux.length) return `<div class="edt-empty-state"><span>🗓️</span><strong>Aucune séance planifiée</strong><p>Utilisez le formulaire ci-dessus pour ajouter le premier créneau de cet enseignant.</p></div>`;
  const slots = ppSlots();
  const courseIdx = slots.map((s, i) => (s.type === "pause" ? -1 : i)).filter((i) => i >= 0);
  const covered = {};
  const placed = new Set();
  const pill = (it) => `
    <div class="edt-slot-pill" style="height:100%;">
      <div style="display:flex;justify-content:space-between;align-items:center;gap:4px;">
        <strong style="color:#1d4ed8;font-size:11px;">🕒 ${esc(it.creneau)}</strong>
        ${allowDelete ? `<button class="btn btn-sm" style="padding:1px 5px;color:#dc2626;background:transparent;" onclick="deleteEdtSlot(${it.id})" title="Supprimer" aria-label="Supprimer la séance ${esc(it.classe_nom)} du ${esc(it.jour)}">✕</button>` : ""}
      </div>
      <div class="edt-slot-class" style="font-weight:800;margin-top:2px;">🏫 ${esc(it.classe_nom)}</div>
      <div style="color:#047857;font-weight:600;">${esc(it.matiere_nom)}</div>
      ${it.salle ? `<div style="font-size:11px;color:#64748b;">📍 ${esc(it.salle)}</div>` : ""}
    </div>`;
  let rows = "";
  slots.forEach((s, i) => {
    if (s.type === "pause") {
      rows += `<tr class="pp-pause"><th style="font-size:11px;">${esc(s.debut)} – ${esc(s.fin)}</th><td colspan="${jours.length}">☕ ${esc((s.periode || "Pause").toUpperCase())}</td></tr>`;
      return;
    }
    const a = ppMin(s.debut), b = ppMin(s.fin);
    rows += `<tr><th style="white-space:nowrap;font-size:11.5px;">${esc(s.debut)} – ${esc(s.fin)}</th>`;
    jours.forEach((j) => {
      if (covered[`${j}_${i}`]) return;
      const items = creneaux.filter((x) => {
        if (x.jour !== j || placed.has(x.id)) return false;
        const r = ppRange(x.creneau);
        return r && r[0] >= a && r[0] < b;
      });
      if (!items.length) { rows += `<td style="color:#cbd5e1;">—</td>`; return; }
      let span = 1;
      items.forEach((it) => {
        placed.add(it.id);
        const r = ppRange(it.creneau);
        let k = courseIdx.indexOf(i), sp = 1;
        while (k + 1 < courseIdx.length && courseIdx[k + 1] === courseIdx[k] + 1 && ppMin(slots[courseIdx[k + 1]].debut) < r[1]) { k++; sp++; }
        span = Math.max(span, sp);
      });
      for (let q = 1; q < span; q++) covered[`${j}_${courseIdx[courseIdx.indexOf(i) + q]}`] = true;
      rows += `<td rowspan="${span}" style="vertical-align:top;min-width:130px;">${items.map(pill).join("")}</td>`;
    });
    rows += "</tr>";
  });
  const others = creneaux.filter((x) => !placed.has(x.id));
  if (others.length) {
    rows += `<tr><th style="font-size:11px;">Autres horaires</th>${jours.map((j) => `<td>${others.filter((x) => x.jour === j).map(pill).join("") || "—"}</td>`).join("")}</tr>`;
  }
  return `<div class="edt-scroll-hint" aria-hidden="true">Faites glisser la grille pour voir tous les jours →</div><div class="table-wrap edt-schedule-wrap"><table class="data-table edt-grid-table pp-edt-grid"><thead><tr><th>Horaire</th>${jours.map((j) => `<th>${j}</th>`).join("")}</tr></thead><tbody>${rows}</tbody></table></div>`;
};

const _ppOrigBuildEdtOfficial = window.buildEmploiDuTempsOfficialHtml;
window.buildEmploiDuTempsOfficialHtml = function (profNom, specialiteTxt, creneaux) {
  const sorted = [...(creneaux || [])].sort((x, y) => ((ppRange(x.creneau) || [9999])[0] - (ppRange(y.creneau) || [9999])[0]));
  const html = _ppOrigBuildEdtOfficial(profNom, specialiteTxt, sorted);
  const pauses = ppSlots().filter((s) => s.type === "pause").map((s) => `${esc(s.periode)} : ${esc(s.debut)} – ${esc(s.fin)}`).join(" · ");
  return html.replace("</table>", `</table><div style="font-size:11px;margin-top:6px;font-style:italic;">${pauses}</div>`);
};

window.renderProfsEdtTab = async function (container) {
  const pid = Number(STATE.selectedProfId || STATE.enseignants[0]?.id);
  const prof = STATE.enseignants.find((x) => x.id === pid);
  if (!prof) { container.innerHTML = `<p>Aucun professeur enregistré.</p>`; return; }
  const edtRes = await api(`/api/emplois_du_temps?enseignant_id=${pid}`);
  const creneaux = edtRes.creneaux || [];
  window._lastAdminEdt = { prof, creneaux };
  const classesTenues = prof.classes_tenues || [];
  const slots = ppSlots();
  container.innerHTML = `
    <div class="edt-header">
      <div class="form-group">
        <label for="edt-prof">Professeur</label>
        <select id="edt-prof" class="input" onchange="STATE.selectedProfId=Number(this.value);renderEnseignants(document.getElementById('app-view'))">
          ${STATE.enseignants.map((p) => `<option value="${p.id}" ${p.id === pid ? "selected" : ""}>${esc(p.nom_complet)} (${p.nb_creneaux_edt || 0} séances)</option>`).join("")}
        </select>
      </div>
      <button type="button" class="btn btn-emerald" onclick="printAdminEdtProf()">🖨️ Imprimer l'emploi du temps</button>
    </div>
    <div class="edt-meta"><span class="badge badge-sky">${creneaux.length} séance(s) planifiée(s)</span><span class="badge badge-slate">${classesTenues.length} affectation(s) disponible(s)</span></div>
    ${classesTenues.length ? `
      <section class="edt-form-panel">
        <div class="edt-form-title"><strong>Ajouter une séance</strong><span>Les chevauchements et les pauses sont contrôlés automatiquement.</span></div>
        <div class="edt-form-grid">
          <div class="form-group"><label for="edt-jour">Jour</label><select id="edt-jour" class="input">${["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi"].map((j) => `<option>${j}</option>`).join("")}</select></div>
          <div class="form-group"><label for="edt-creneau">Créneau de début</label><select id="edt-creneau" class="input">
            ${slots.map((s, i) => (s.type === "pause" ? `<option disabled>— ${esc(s.periode)} ${esc(s.debut)}–${esc(s.fin)} —</option>` : `<option value="${i}">${esc(s.debut)} – ${esc(s.fin)} (${esc(s.periode || "")})</option>`)).join("")}
          </select></div>
          <div class="form-group"><label for="edt-duree">Durée</label><select id="edt-duree" class="input"><option value="1">1 créneau</option><option value="2">2 créneaux consécutifs</option><option value="3">3 créneaux consécutifs</option></select></div>
          <div class="form-group"><label for="edt-cm">Classe &amp; matière</label><select id="edt-cm" class="input">
            ${classesTenues.map((ct) => `<option value="${ct.classe_id}_${ct.matiere_id}" data-salle="${esc(ct.salle || "")}">${esc(ct.classe_nom)} — ${esc(ct.matiere_nom)}</option>`).join("")}
          </select></div>
          <div class="form-group"><label for="edt-salle">Salle</label><input type="text" id="edt-salle" class="input" value="${esc(classesTenues[0]?.salle || "")}" placeholder="Ex: Salle B4" /></div>
          <button type="button" class="btn btn-primary edt-add-btn" onclick="addEdtSlot(${prof.id})">+ Ajouter au planning</button>
        </div>
      </section>` : `<div class="rule-banner">Veuillez d'abord attribuer au moins une classe à <strong>${esc(prof.nom_complet)}</strong> dans l'onglet <em>Répartition</em>.</div>`}
    ${renderEdtTableHtml(creneaux, true)}`;
  const selCm = document.getElementById("edt-cm");
  if (selCm) selCm.addEventListener("change", () => { document.getElementById("edt-salle").value = selCm.selectedOptions[0]?.dataset.salle || ""; });
};

window.addEdtSlot = async function (profId) {
  const slots = ppSlots();
  const i0 = Number(document.getElementById("edt-creneau").value);
  const dur = Number(document.getElementById("edt-duree").value || 1);
  let iEnd = i0;
  for (let k = 1; k < dur; k++) {
    const nx = slots[iEnd + 1];
    if (!nx || nx.type === "pause") return showToast("Un créneau multiple ne peut pas chevaucher une récréation ou une pause.", true);
    iEnd++;
  }
  const creneau = `${slots[i0].debut} - ${slots[iEnd].fin}`;
  const ordre_creneau = Number(slots[i0].ordre || 1);
  const [cid, mid] = document.getElementById("edt-cm").value.split("_").map(Number);
  const salle = document.getElementById("edt-salle").value.trim();
  try {
    await api("/api/emplois_du_temps", { method: "POST", body: { enseignant_id: profId, classe_id: cid, matiere_id: mid, jour: document.getElementById("edt-jour").value, creneau, ordre_creneau, salle } });
    showToast(`Créneau ${creneau} ajouté à l'emploi du temps !`);
    renderEnseignants(ppView());
  } catch (err) { showToast(err.message, true); }
};

// ---------- 6. Suivi des enseignants & Fiche B ----------
async function ppRenderSuiviTab(container) {
  const r = await api("/api/suivi_enseignants");
  PP.suivi = r;
  const p = STATE.parametres || {};
  container.innerHTML = `
    <div class="followup-intro"><strong>Suivi quotidien et Fiche B</strong><span>Absences, retards et cahier de textes alimentent les suggestions de notation annuelle, qui restent modifiables.</span><small>${esc(r.methode)}</small></div>
    <div class="followup-controls">
      <div class="form-group"><label for="pp-rentree">Date de rentrée</label><input type="date" id="pp-rentree" class="input" value="${esc(p.date_rentree || "")}" /></div>
      <div class="form-group"><label for="pp-semaines">Semaines effectives (optionnel)</label><input type="number" id="pp-semaines" class="input" value="${esc(p.semaines_effectives || "")}" placeholder="auto : ${r.semaines_ecoulees}" style="width:150px;" /></div>
      <button type="button" class="btn btn-sm btn-outline" onclick="ppSaveRentree()">💾 Mettre à jour</button>
      <span class="followup-year">Année ${esc(r.annee_scolaire)} · ${r.semaines_ecoulees} semaine(s) écoulée(s)</span>
    </div>
    <div class="followup-mobile-list">
      ${r.enseignants.map((e) => `
        <article class="followup-mobile-card">
          <div class="followup-mobile-top"><code>${esc(e.matricule)}</code><span class="badge badge-slate">${e.volume_hebdo} h / sem.</span></div>
          <div class="followup-mobile-name">${esc(e.nom_complet)}</div>
          <div class="followup-mobile-meta">${esc(e.specialite || "")} · ${ppNum(e.heures_dues)} h dues</div>
          <dl class="followup-mobile-rates">
            <div><dt>Assiduité</dt><dd>${ppFmtPct(e.taux_assiduite)}</dd></div>
            <div><dt>Ponctualité</dt><dd>${ppFmtPct(e.taux_ponctualite)}</dd></div>
            <div><dt>Cahier de textes</dt><dd>${ppFmtPct(e.taux_cahier_textes)}</dd></div>
          </dl>
          <div class="followup-mobile-events">${e.nb_absences} absence(s) · ${e.nb_retards} retard(s) · ${esc((e.derniers_motifs || []).join(" · ") || "Aucun motif récent")}</div>
          <div class="followup-mobile-actions">
            <button type="button" class="btn btn-sm btn-primary" onclick="ppSuiviEventModal(${e.enseignant_id})">➕ Saisir</button>
            <button type="button" class="btn btn-sm btn-outline" onclick="ppSuiviHistory(${e.enseignant_id})">📋 Historique</button>
            <button type="button" class="btn btn-sm btn-emerald" onclick="ppFicheBModal(${e.enseignant_id})">📄 Fiche B</button>
          </div>
        </article>`).join("")}
    </div>
    <div class="table-wrap followup-table-wrap"><table class="data-table" style="font-size:12px;">
      <thead><tr><th>Professeur</th><th>Vol. hebdo</th><th>Heures dues</th><th>Absences</th><th>Retards</th><th>Cahier de textes</th><th>Assiduité</th><th>Ponctualité</th><th>Derniers motifs</th><th>Actions</th></tr></thead>
      <tbody>${r.enseignants.map((e) => `
        <tr>
          <td><strong>${esc(e.nom_complet)}</strong><div style="font-size:10.5px;color:#64748b;">${esc(e.matricule)} · ${esc(e.specialite || "")}</div></td>
          <td>${e.volume_hebdo} h</td><td>${ppNum(e.heures_dues)} h</td>
          <td>${e.nb_absences} (${ppNum(e.heures_absence)} h${e.heures_absence_justifiees ? `, dont ${ppNum(e.heures_absence_justifiees)} h J` : ""})</td>
          <td>${e.nb_retards}${e.minutes_retard ? ` (${e.minutes_retard} min)` : ""}</td>
          <td>${ppFmtPct(e.taux_cahier_textes)}${e.nb_controles_cahier ? `<div style="font-size:10.5px;color:#64748b;">${e.cahier_seances_renseignees}/${e.cahier_seances_prevues} séances</div>` : ""}</td>
          <td><strong>${ppFmtPct(e.taux_assiduite)}</strong></td><td><strong>${ppFmtPct(e.taux_ponctualite)}</strong></td>
          <td style="font-size:11px;max-width:180px;">${esc((e.derniers_motifs || []).join(" · ") || "—")}</td>
          <td style="white-space:nowrap;">
            <button class="btn btn-sm btn-primary" onclick="ppSuiviEventModal(${e.enseignant_id})">➕ Saisir</button>
            <button class="btn btn-sm btn-outline" onclick="ppSuiviHistory(${e.enseignant_id})">📋</button>
            <button class="btn btn-sm btn-emerald" onclick="ppFicheBModal(${e.enseignant_id})">📄 Fiche B</button>
          </td>
        </tr>`).join("") || `<tr><td colspan="10">Aucun enseignant actif.</td></tr>`}
      </tbody></table></div>`;
}

async function ppSaveRentree() {
  try {
    const r = await api("/api/parametres", { method: "POST", body: { date_rentree: document.getElementById("pp-rentree").value, semaines_effectives: document.getElementById("pp-semaines").value } });
    if (r.parametres) STATE.parametres = { ...STATE.parametres, ...r.parametres };
    renderEnseignants(ppView());
  } catch (err) { showToast(err.message, true); }
}

function ppSuiviEventModal(ensId) {
  const e = (PP.suivi?.enseignants || []).find((x) => x.enseignant_id === ensId) || {};
  const today = new Date().toISOString().slice(0, 10);
  ppOpenForm(`➕ Suivi — ${e.nom_complet || ""}`, `
    <div class="form-grid">
      <div class="form-group"><label>Type d'événement</label>
        <select id="pp-suivi-type" class="input" onchange="ppSuiviToggle()">
          <option value="ABSENCE">Absence</option><option value="RETARD">Retard</option>
          <option value="CAHIER_TEXTES">Contrôle du cahier de textes</option><option value="OBSERVATION">Observation / visite de classe</option>
        </select></div>
      <div class="form-group"><label>Date</label><input type="date" id="pp-suivi-date" class="input" value="${today}" /></div>
      <div class="form-group pp-f-ABSENCE"><label>Heures de cours manquées</label><input type="number" step="0.5" min="0" id="pp-suivi-heures" class="input" value="1" /></div>
      <div class="form-group pp-f-ABSENCE"><label style="display:flex;gap:8px;align-items:center;margin-top:18px;"><input type="checkbox" id="pp-suivi-just" /> Absence justifiée</label></div>
      <div class="form-group pp-f-RETARD"><label>Durée du retard (minutes)</label><input type="number" min="0" id="pp-suivi-min" class="input" value="10" /></div>
      <div class="form-group pp-f-CAHIER_TEXTES"><label>Séances prévues à ce jour</label><input type="number" min="0" id="pp-suivi-sp" class="input" /></div>
      <div class="form-group pp-f-CAHIER_TEXTES"><label>Séances renseignées dans le cahier</label><input type="number" min="0" id="pp-suivi-sr" class="input" /></div>
      <div class="form-group pp-f-ABSENCE pp-f-RETARD" style="grid-column:1/-1;"><label>Motif</label><input type="text" id="pp-suivi-motif" class="input" placeholder="Ex: Maladie (certificat médical)" /></div>
      <div class="form-group" style="grid-column:1/-1;"><label>Observation (facultatif)</label><textarea id="pp-suivi-obs" class="input" rows="2"></textarea></div>
    </div>`, `
    <button class="btn btn-outline" onclick="closeFormModal()">Annuler</button>
    <button class="btn btn-primary" onclick="ppSaveSuiviEvent(${ensId})">💾 Enregistrer</button>`);
  ppSuiviToggle();
}

function ppSuiviToggle() {
  const t = document.getElementById("pp-suivi-type").value;
  document.querySelectorAll("[class*='pp-f-']").forEach((el) => { el.style.display = el.classList.contains(`pp-f-${t}`) ? "" : "none"; });
}

async function ppSaveSuiviEvent(ensId) {
  const g = (id) => document.getElementById(id);
  try {
    await api("/api/suivi_enseignants/evenement", {
      method: "POST",
      body: {
        enseignant_id: ensId, type_evenement: g("pp-suivi-type").value, date_jour: g("pp-suivi-date").value,
        heures: Number(g("pp-suivi-heures").value || 0), justifiee: g("pp-suivi-just").checked, minutes_retard: Number(g("pp-suivi-min").value || 0),
        seances_prevues: Number(g("pp-suivi-sp").value || 0), seances_renseignees: Number(g("pp-suivi-sr").value || 0),
        motif: g("pp-suivi-motif").value, observation: g("pp-suivi-obs").value,
      },
    });
    PP.labelsAt.motif_absence_prof = 0;
    closeFormModal();
    showToast("Événement de suivi enregistré.");
    renderEnseignants(ppView());
  } catch (err) { showToast(err.message, true); }
}

async function ppSuiviHistory(ensId) {
  const e = (PP.suivi?.enseignants || []).find((x) => x.enseignant_id === ensId) || {};
  const r = await api(`/api/suivi_enseignants/evenements?enseignant_id=${ensId}`);
  const lbl = { ABSENCE: "Absence", RETARD: "Retard", CAHIER_TEXTES: "Cahier de textes", OBSERVATION: "Observation" };
  ppOpenForm(`📋 Historique de suivi — ${e.nom_complet || ""}`, `
    <div class="table-wrap"><table class="data-table" style="font-size:12px;"><thead><tr><th>Date</th><th>Type</th><th>Détail</th><th>Motif / Observation</th><th>Saisi par</th><th></th></tr></thead><tbody>
      ${(r.evenements || []).map((x) => `<tr><td>${esc(x.date_jour)}</td><td>${lbl[x.type_evenement] || x.type_evenement}</td>
        <td>${x.type_evenement === "ABSENCE" ? `${ppNum(x.heures)} h ${x.justifiee ? "(J)" : "(NJ)"}` : x.type_evenement === "RETARD" ? `${x.minutes_retard} min` : x.type_evenement === "CAHIER_TEXTES" ? `${x.seances_renseignees}/${x.seances_prevues} séances` : "—"}</td>
        <td>${esc([x.motif, x.observation].filter(Boolean).join(" — "))}</td><td>${esc(x.saisi_par)}</td>
        <td><button class="btn btn-sm btn-danger-soft" onclick="ppDeleteSuivi(${x.id}, ${ensId})">🗑️</button></td></tr>`).join("") || `<tr><td colspan="6">Aucun événement.</td></tr>`}
    </tbody></table></div>`, `<button class="btn btn-outline" onclick="closeFormModal()">Fermer</button>`);
}

async function ppDeleteSuivi(id, ensId) {
  if (!confirm("Supprimer cet événement de suivi ?")) return;
  await api("/api/suivi_enseignants/evenement/supprimer", { method: "POST", body: { id } });
  await ppSuiviHistory(ensId);
  if (STATE.profSubtab === "suivi") ppRenderSuiviTab(document.getElementById("profs-inner-body"));
}

const PP_FICHE_B = [
  ["Compétence professionnelle (/12)", [["realisation_attentes", "Réalisation des attentes", 10], ["sens_organisation", "Sens de l'organisation", 1], ["esprit_initiative", "Esprit d'initiative", 1]]],
  ["Conscience professionnelle (/4)", [["ponctualite", "Ponctualité", 1], ["assiduite", "Assiduité", 1], ["ethique", "Ethique professionnelle", 2]]],
  ["Sens du service public (/4)", [["esprit_sacrifice", "Esprit de sacrifice", 1], ["respect_bien_public", "Respect du bien public", 2], ["respect_hierarchie", "Respect de la hiérarchie", 1]]],
];

async function ppFicheBModal(ensId) {
  const info = await api(`/api/enseignants_dossier?enseignant_id=${ensId}`);
  const st = (PP.suivi?.enseignants || []).find((x) => x.enseignant_id === ensId) || { suggestions_fiche_b: {} };
  const saved = info.fiche_b || {};
  const notes = saved.notes || {};
  const fbv = (k, dflt = "") => (saved.champs && k in saved.champs ? saved.champs[k] : dflt);
  const sug = st.suggestions_fiche_b || {};
  const d = info.dossier;
  const missing = ["emploi", "categorie", "echelle", "classe_grade", "echelon"].filter((k) => !d[k]);
  ppOpenForm(`📄 Fiche B de notation — ${info.agent.nom_complet}`, `
    ${missing.length ? `<div class="rule-banner">⚠️ Dossier de l'agent incomplet (${missing.join(", ")}). Complétez-le dans <a href="#" onclick="closeFormModal();STATE.selectedProfId=${ensId};STATE.profSubtab='actes';renderEnseignants(document.getElementById('app-view'));return false;">📜 5. Actes administratifs › Dossier de l'agent</a>, sinon ces cases resteront vierges pour une saisie manuscrite.</div>` : ""}
    <div style="font-size:12px;color:#64748b;margin-bottom:8px;">Les sections 1 et 2 sont pré-remplies (agent / supérieur hiérarchique). Les notes <strong>suggérées</strong> proviennent du suivi objectif (cahier de textes ${ppFmtPct(st.taux_cahier_textes)}, ponctualité ${ppFmtPct(st.taux_ponctualite)}, assiduité ${ppFmtPct(st.taux_assiduite)}).
      <strong>Toute case laissée vide reste vierge sur l'imprimé</strong> pour être complétée à la main.</div>
    ${PP_FICHE_B.map(([crit, subs]) => `
      <h4 style="font-size:13px;margin:10px 0 5px;">${esc(crit)}</h4>
      <div class="form-grid" style="grid-template-columns:repeat(auto-fit,minmax(190px,1fr));">${subs.map(([k, lbl, mx]) => {
        const v = notes[k] !== undefined && notes[k] !== "" ? notes[k] : (sug[k] !== undefined && sug[k] !== null ? sug[k] : "");
        const isSug = (notes[k] === undefined || notes[k] === "") && sug[k] !== undefined && sug[k] !== null;
        return `<div class="form-group"><label>${esc(lbl)} (/${mx}) ${isSug ? `<span class="badge badge-blue" style="font-size:9.5px;">suggestion</span>` : ""}</label>
          <input type="number" class="input pp-fb-note" data-k="${k}" min="0" max="${mx}" step="0.5" value="${v}" placeholder="vide = manuscrit" /></div>`;
      }).join("")}</div>`).join("")}
    <div class="form-grid" style="margin-top:8px;">
      <div class="form-group"><label>Année (en-tête « Année : 2……. »)</label><input class="input pp-fb-txt" data-k="annee" value="${esc(fbv("annee"))}" placeholder="vide = 2……. à compléter" /></div>
      <div class="form-group" style="grid-column:1/-1;"><label>4. 1°) Observations sur le niveau de performance de l’agent</label><textarea class="input pp-fb-txt" data-k="observations" rows="2">${esc(fbv("observations"))}</textarea></div>
      <div class="form-group"><label>2°) Contraintes de réalisation ( éventuellement )</label><textarea class="input pp-fb-txt" data-k="contraintes" rows="2">${esc(fbv("contraintes"))}</textarea></div>
      <div class="form-group"><label>2°) Points de divergence (s’il y a lieu)</label><textarea class="input pp-fb-txt" data-k="divergences" rows="2">${esc(fbv("divergences"))}</textarea></div>
      <div class="form-group"><label>Fait à</label><input class="input pp-fb-txt" data-k="fait_a" value="${esc(fbv("fait_a", STATE.parametres.ville || ""))}" /></div>
      <div class="form-group"><label>le (date de l’entretien)</label><input class="input pp-fb-txt" data-k="fait_le" value="${esc(fbv("fait_le"))}" placeholder="ex. 12 juin 2026 — vide = pointillés" /></div>
      <div class="form-group" style="grid-column:1/-1;"><label>7. Propositions d’amélioration ou de motivation de l’agent</label><textarea class="input pp-fb-txt" data-k="propositions" rows="2">${esc(fbv("propositions"))}</textarea></div>
      <div class="form-group"><label>A (lieu de la notation)</label><input class="input pp-fb-txt" data-k="a_lieu" value="${esc(fbv("a_lieu", STATE.parametres.ville || ""))}" /></div>
      <div class="form-group"><label>le (date de la notation)</label><input class="input pp-fb-txt" data-k="a_le" value="${esc(fbv("a_le"))}" placeholder="vide = pointillés" /></div>
    </div>
    <div style="font-size:11.5px;color:#64748b;margin-top:6px;">Toutes les autres cases de la fiche (identification de l’agent et du supérieur, totaux…) se complètent <strong>directement dans l’aperçu A4</strong>, puis « 💾 Enregistrer les cases complétées ».</div>
    <div id="pp-fb-total" style="font-weight:800;margin-top:6px;"></div>`, `
    <button class="btn btn-outline" onclick="closeFormModal()">Fermer</button>
    <button class="btn btn-primary" onclick="ppFicheBSubmit(${ensId}, false)">💾 Enregistrer</button>
    <button class="btn btn-emerald" onclick="ppFicheBSubmit(${ensId}, true)">🖨️ Aperçu officiel A4 &amp; impression</button>
    ${ppIsDir() ? `<button class="btn btn-outline" onclick="ppFicheBSubmit(${ensId}, true, true)">🗄️ Imprimer &amp; archiver</button>` : ""}`);
  const upd = () => {
    const vals = {};
    document.querySelectorAll(".pp-fb-note").forEach((i) => { vals[i.dataset.k] = i.value === "" ? null : Number(i.value); });
    const all = Object.values(vals).every((v) => v !== null);
    const sum = Object.values(vals).reduce((a, v) => a + (v || 0), 0);
    document.getElementById("pp-fb-total").textContent = all ? `Total : ${sum} / 20 → Note globale : ${(sum / 2).toFixed(2).replace(".", ",")} / 10` : "Note globale : calculée lorsque les 9 sous-critères sont renseignés (sinon à compléter à la main).";
  };
  document.querySelectorAll(".pp-fb-note").forEach((i) => i.addEventListener("input", upd));
  upd();
}

function ppCollectFicheB() {
  const s = { notes: {}, champs: {} };
  document.querySelectorAll(".pp-fb-note").forEach((i) => { s.notes[i.dataset.k] = i.value; });
  document.querySelectorAll(".pp-fb-txt").forEach((i) => { s.champs[i.dataset.k] = i.value; });
  return s;
}

// Lecture des cases complétées directement dans l'aperçu A4 (zones .pp-edit)
function ppCollectPreviewFields() {
  const out = {};
  document.querySelectorAll("#print-modal-body [data-f]").forEach((el) => {
    const raw = typeof el.innerText === "string" && el.innerText !== "" ? el.innerText : el.textContent;
    out[el.dataset.f] = String(raw || "").replace(/\u00a0/g, " ").replace(/\n{3,}/g, "\n\n").trim();
  });
  return out;
}

function ppPreviewToolbar(buttonsHtml, hint) {
  const body = document.getElementById("print-modal-body");
  if (!body) return;
  const bar = document.createElement("div");
  bar.className = "no-print pp-preview-bar";
  bar.style.cssText = "position:sticky;top:0;z-index:5;display:flex;gap:8px;flex-wrap:wrap;align-items:center;justify-content:space-between;padding:8px 10px;margin-bottom:10px;background:#0f172a;color:#e2e8f0;border-radius:10px;font-size:12px;";
  bar.innerHTML = `<span>✏️ ${hint}</span><span style="display:flex;gap:8px;flex-wrap:wrap;">${buttonsHtml}</span>`;
  body.prepend(bar);
}

function ppShowFicheB(ensId, html) {
  openPrintPreviewModal("Fiche d'évaluation et de notation — FICHE B", html);
  ppPreviewToolbar(
    `<button class="btn btn-sm btn-primary" onclick="ppSaveFicheBFromPreview(${ensId}, false)">💾 Enregistrer les cases complétées</button>
     ${ppIsDir() ? `<button class="btn btn-sm btn-emerald" onclick="ppSaveFicheBFromPreview(${ensId}, true)">🗄️ Enregistrer &amp; archiver</button>` : ""}`,
    "Cliquez dans une case (surlignée) pour la compléter. Les cases laissées vides gardent les pointillés du modèle et s’impriment vierges.");
}

async function ppSaveFicheBFromPreview(ensId, archiver) {
  const f = ppCollectPreviewFields();
  const saisie = { notes: {}, champs: {} };
  Object.entries(f).forEach(([k, v]) => {
    if (k.startsWith("note_") && k !== "note_globale") saisie.notes[k.slice(5)] = v;
    else saisie.champs[k] = v;
  });
  try {
    const r = await api("/api/fiche_notation", { method: "POST", body: { enseignant_id: ensId, saisie, enregistrer: true, archiver } });
    ppShowFicheB(ensId, r.html);
    showToast(archiver && r.archive ? `Fiche B enregistrée et archivée : ${r.archive.reference_doc}` : "Cases de la Fiche B enregistrées.");
  } catch (err) { showToast(err.message, true); }
}

async function ppFicheBSubmit(ensId, preview, archiver = false) {
  try {
    const r = await api("/api/fiche_notation", { method: "POST", body: { enseignant_id: ensId, saisie: ppCollectFicheB(), enregistrer: true, archiver } });
    if (preview) {
      closeFormModal();
      ppShowFicheB(ensId, r.html);
    } else showToast("Fiche B enregistrée.");
    if (archiver && r.archive) showToast(`Fiche archivée : ${r.archive.reference_doc}`);
  } catch (err) { showToast(err.message, true); }
}

// ---------- 7. Actes administratifs ----------
const PP_DOSSIER_FIELDS = [
  ["matricule", "Matricule officiel", "text"], ["sexe", "Sexe", "sexe"], ["emploi", "Emploi (ex. Professeur certifié des Lycées et Collèges)", "text"],
  ["option_discipline", "Option / discipline", "text"], ["categorie", "Catégorie", "text"], ["echelle", "Échelle", "text"],
  ["classe_grade", "Classe", "text"], ["echelon", "Échelon", "text"], ["note_service_numero", "N° de la note de service d'affectation", "text"],
  ["note_service_date", "Date de la note de service", "date"], ["date_prise_service", "Date de prise de service", "date"], ["loge", "Logé dans un bâtiment administratif ?", "loge"],
  ["date_cessation", "Date de cessation de service", "date"], ["note_cessation_numero", "N° note de service (nouvelle affectation)", "text"],
  ["note_cessation_date", "Date de cette note", "date"], ["nouvelle_affectation", "Nouvel établissement (facultatif)", "text"],
];

async function ppRenderActesTab(container) {
  const pid = Number(STATE.selectedProfId || STATE.enseignants[0]?.id);
  if (!pid) { container.innerHTML = "<p>Aucun professeur enregistré.</p>"; return; }
  const [info, actes] = await Promise.all([api(`/api/enseignants_dossier?enseignant_id=${pid}`), api("/api/actes_administratifs")]);
  const a = info.agent, d = info.dossier;
  const val = (k) => (k === "matricule" ? a.matricule : k === "sexe" ? a.sexe : k === "option_discipline" ? (d.option_discipline || d.option_discipline_suggeree || "") : d[k] || "");
  const today = new Date().toISOString().slice(0, 10);
  container.innerHTML = `
    <div style="display:flex;gap:12px;align-items:end;flex-wrap:wrap;margin-bottom:12px;">
      <div class="form-group" style="min-width:300px;margin:0;"><label>Agent concerné</label>
        <select class="input" onchange="STATE.selectedProfId=Number(this.value);renderEnseignants(document.getElementById('app-view'))">
          ${STATE.enseignants.map((p) => `<option value="${p.id}" ${p.id === pid ? "selected" : ""}>${esc(p.nom_complet)} — ${esc(p.matricule)}</option>`).join("")}
        </select></div>
      <div style="font-size:11.5px;color:#64748b;max-width:520px;">Les actes suivent les modèles officiels de l'établissement (en-tête ministériel, numérotation <code>N°${new Date().getFullYear()}-001${esc(STATE.parametres.numero_acte_suffixe || "")}</code>). Signataires : <em>Paramètres › Centre d'édition sécurisée</em>.</div>
    </div>
    ${ppCard("🗂️ Dossier administratif de l'agent", `
      <div class="form-grid">${PP_DOSSIER_FIELDS.map(([k, lbl, t]) => `
        <div class="form-group"><label>${esc(lbl)}</label>${
          t === "sexe" ? `<select class="input pp-dos" data-k="sexe"><option value="M" ${val(k) !== "F" ? "selected" : ""}>Masculin</option><option value="F" ${val(k) === "F" ? "selected" : ""}>Féminin</option></select>`
          : t === "loge" ? `<select class="input pp-dos" data-k="loge"><option value="0" ${!Number(d.loge) ? "selected" : ""}>Non logé</option><option value="1" ${Number(d.loge) ? "selected" : ""}>Logé</option></select>`
          : `<input type="${t}" class="input pp-dos" data-k="${k}" value="${esc(val(k))}" />`}</div>`).join("")}
      </div>
      <div style="text-align:right;margin-top:8px;"><button class="btn btn-primary" onclick="ppSaveDossier(${pid})">💾 Enregistrer le dossier</button></div>`)}
    ${ppCard("📜 Générer un acte administratif", `
      <div class="form-grid">
        <div class="form-group"><label>Type d'acte</label><select id="pp-acte-type" class="input" onchange="ppActeToggle()">
          ${Object.entries(info.actes_types).map(([k, v]) => `<option value="${k}">${esc(v.charAt(0) + v.slice(1).toLowerCase())}</option>`).join("")}</select></div>
        <div class="form-group"><label>Date du document</label><input type="date" id="pp-acte-date" class="input" value="${today}" /></div>
        <div class="form-group"><label>Formule d'appel</label><select id="pp-acte-civ" class="input"><option value="">Automatique (Monsieur / Madame)</option><option>Monsieur</option><option>Madame</option><option>Camarade</option></select></div>
        <div class="form-group pp-acte-adm"><label>Date « P/C » des indemnités</label><input type="date" id="pp-acte-pc" class="input" value="${esc(d.date_prise_service || "")}" /></div>
        <div class="form-group pp-acte-adm" style="grid-column:1/-1;"><label>Indemnités</label><div style="display:flex;gap:14px;flex-wrap:wrap;">
          ${info.indemnites_defaut.map((x) => `<label style="display:flex;gap:6px;align-items:center;"><input type="checkbox" class="pp-acte-ind" value="${esc(x)}" checked /> ${esc(x)}</label>`).join("")}</div></div>
        <div class="form-group pp-acte-amp"><label style="display:flex;gap:8px;align-items:center;margin-top:18px;"><input type="checkbox" id="pp-acte-amp" checked /> Afficher les ampliations</label></div>
      </div>
      ${Number(d.loge) ? `<div class="rule-banner">⚠️ Agent déclaré <strong>logé</strong> : les certificats de non-logement et administratif ne devraient pas lui être délivrés.</div>` : ""}
      <div style="display:flex;justify-content:flex-end;gap:8px;margin-top:8px;">
        <button class="btn btn-outline" onclick="ppGenerateActe(${pid}, false)">👁️ Aperçu (sans numéro)</button>
        ${ppIsDir() ? `<button class="btn btn-emerald" onclick="ppGenerateActe(${pid}, true)">✅ Valider, numéroter &amp; archiver</button>` : `<span style="font-size:11.5px;color:#64748b;align-self:center;">Numérotation &amp; archivage : Directeur</span>`}
      </div>`)}
    ${ppCard("🗄️ Derniers actes délivrés", `
      <div class="table-wrap"><table class="data-table" style="font-size:12px;"><thead><tr><th>Référence</th><th>Type</th><th>Titre</th><th>Agent</th><th>Date</th><th></th></tr></thead><tbody>
        ${(actes.actes || []).map((x) => `<tr><td><code>${esc(x.reference_doc)}</code></td><td>${esc(x.type_document)}</td><td>${esc(x.titre)}</td><td>${esc(x.concerne_label)}</td><td>${esc(x.cree_le.slice(0, 16))}</td>
          <td>${typeof reopenArchivedDocument === "function" && ppRole() !== "INTENDANT" ? `<button class="btn btn-sm btn-outline" onclick="reopenArchivedDocument(${x.id})">🖨️ Réimprimer</button>` : ""}</td></tr>`).join("") || `<tr><td colspan="6">Aucun acte délivré pour l'instant.</td></tr>`}
      </tbody></table></div>`)}`;
  ppActeToggle();
}

function ppActeToggle() {
  const t = document.getElementById("pp-acte-type")?.value;
  document.querySelectorAll(".pp-acte-adm").forEach((el) => { el.style.display = t === "ADMINISTRATIF" ? "" : "none"; });
  document.querySelectorAll(".pp-acte-amp").forEach((el) => { el.style.display = t === "NON_LOGEMENT" || t === "CESSATION" ? "" : "none"; });
}

async function ppSaveDossier(pid) {
  const body = { enseignant_id: pid };
  document.querySelectorAll(".pp-dos").forEach((i) => { body[i.dataset.k] = i.value; });
  try {
    await api("/api/enseignants_dossier", { method: "POST", body });
    showToast("Dossier administratif de l'agent enregistré.");
    renderEnseignants(ppView());
  } catch (err) { showToast(err.message, true); }
}

async function ppGenerateActe(pid, valider, champs = null) {
  const type_acte = champs && PP.lastActe ? PP.lastActe.type_acte : document.getElementById("pp-acte-type").value;
  if (valider && !confirm("Valider l'acte ? Un numéro officiel définitif sera attribué et le document archivé.")) return;
  const options = champs && PP.lastActe ? { ...PP.lastActe.options } : {
    date_document: document.getElementById("pp-acte-date").value,
    civilite: document.getElementById("pp-acte-civ").value,
    date_pc: document.getElementById("pp-acte-pc")?.value,
    indemnites: [...document.querySelectorAll(".pp-acte-ind:checked")].map((c) => c.value),
    ampliations: document.getElementById("pp-acte-amp")?.checked,
  };
  if (options.civilite && !(champs && "civ" in champs)) options.champs = { ...(options.champs || {}), civ: options.civilite };
  if (champs) options.champs = { ...(options.champs || {}), ...champs };
  PP.lastActe = { pid, type_acte, options };
  try {
    const r = await api("/api/actes_administratifs", { method: "POST", body: { type_acte, enseignant_id: pid, options, valider } });
    openPrintPreviewModal(r.titre + (r.numero ? ` — ${r.numero}` : " (aperçu)"), r.html);
    if (valider) {
      showToast(`Acte ${r.numero} numéroté et archivé.`);
      if (STATE.profSubtab === "actes") ppRenderActesTab(document.getElementById("profs-inner-body"));
    } else {
      ppPreviewToolbar(
        `<button class="btn btn-sm btn-outline" onclick="ppGenerateActe(${pid}, false, ppCollectPreviewFields())">🔄 Actualiser</button>
         ${ppIsDir() ? `<button class="btn btn-sm btn-emerald" onclick="ppGenerateActe(${pid}, true, ppCollectPreviewFields())">✅ Valider, numéroter &amp; archiver</button>` : ""}`,
        "Complétez les cases surlignées (les pointillés s’impriment tels quels si la case reste vide), puis validez.");
    }
  } catch (err) { showToast(err.message, true); }
}

// ==========================================================================
// 8. À PROPOS / CONCEPTEUR
// ==========================================================================
async function ppRenderAPropos(inner) {
  const r = await api("/api/a_propos");
  const a = r.a_propos;
  inner.innerHTML = `
    <div style="display:flex;gap:18px;align-items:center;flex-wrap:wrap;padding:18px;border-radius:16px;background:linear-gradient(135deg,#080F20,#111B32);border:1px solid rgba(34,211,238,.35);margin-bottom:16px;">
      <div style="width:74px;height:74px;border-radius:18px;background:linear-gradient(135deg,#2563EB,#8B5CF6);display:flex;align-items:center;justify-content:center;font-size:34px;">🧬</div>
      <div>
        <div style="font-size:12px;color:#22D3EE;font-weight:800;letter-spacing:1px;">${esc(a.logiciel)} · ${esc(a.version)}</div>
        <div style="font-size:20px;font-weight:900;color:#EAF2FF;margin-top:2px;">Concepteur : ${esc(a.concepteur)}</div>
        <div style="font-size:13px;color:#9FB2D4;">${esc(a.titre)}</div>
      </div>
    </div>
    ${ppCard("🌱 Genèse du projet", `<p style="font-size:13.5px;line-height:1.65;">${esc(a.genese)}</p>
      <p style="font-size:13px;margin-top:8px;">Il répond à quatre besoins majeurs :</p>
      <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:10px;margin-top:8px;">
        ${a.besoins.map((b, i) => `<div class="pp-apropos-need"><div style="font-weight:900;font-size:13px;">${["⏱️", "🛡️", "📈", "🇧🇫"][i] || "•"} ${esc(b.titre)}</div><div style="font-size:12.5px;margin-top:4px;line-height:1.5;">${esc(b.texte)}</div></div>`).join("")}
      </div>`)}
    ${ppCard("☎️ Contact &amp; assistance", `
      <div style="font-size:13px;margin-bottom:8px;">${esc(a.assistance.objet)} :</div>
      <div style="display:flex;gap:12px;flex-wrap:wrap;">
        <div class="pp-apropos-need"><div style="font-weight:900;">📞 Téléphone / WhatsApp</div><div style="font-size:15px;font-weight:800;margin-top:4px;">${a.assistance.telephones.map(esc).join(" / ")}</div></div>
        <div class="pp-apropos-need"><div style="font-weight:900;">✉️ Email</div><div style="font-size:15px;font-weight:800;margin-top:4px;">${esc(a.assistance.email)}</div></div>
      </div>`)}`;
}
