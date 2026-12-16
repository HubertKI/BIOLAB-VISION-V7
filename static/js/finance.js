// ==========================================================================
// BIOLAB NEBULA 7.0 — MODULE FINANCES (static/js/finance.js)
// Espace 04 · Finances (PDF p. 9) : Clôtures financières périodiques,
// arrêtés contradictoires de caisse et Procès-Verbal imprimable A4.
// ==========================================================================

async function renderCloturesFinancieresTab(container) {
  const today = new Date().toISOString().slice(0, 10);
  const startYr = `${today.slice(0, 4)}-01-01`;
  const dDeb = window._clotFinDebut || startYr;
  const dFin = window._clotFinFin || today;

  container.innerHTML = `<div style="padding:18px;color:#9FB2D4;">Calcul de l'arrêté de caisse…</div>`;
  const data = await api(`/api/nebula/clotures_financieres?periode_debut=${encodeURIComponent(dDeb)}&periode_fin=${encodeURIComponent(dFin)}`);
  window._lastCloturesFinData = data;
  const ap = data.apercu_periode;
  const list = data.clotures || [];

  container.innerHTML = `
    <div class="rule-banner">
      <strong>Clôtures Financières &amp; Arrêtés Contradictoires de Caisse (Espace 04 · Finances) :</strong>
      Vérifiez les encaissements et dépenses sur une période donnée, saisissez le solde physiquement compté en caisse et validez un Procès-Verbal horodaté imprimable en A4.
    </div>

    <div class="grid-equal" style="margin-bottom:18px;">
      <div class="card" style="margin-bottom:0;">
        <div class="card-header">
          <div>
            <div class="card-title">🧮 1. Préparer un Arrêté / Clôture de Période</div>
            <div class="card-subtitle">Comparaison Solde Théorique vs Comptage Physique</div>
          </div>
        </div>
        <div class="card-body">
          <div class="form-grid" style="margin-bottom:12px;">
            <div class="form-group">
              <label>Du (Date début)</label>
              <input type="date" id="cf-debut" class="input" value="${esc(ap.periode_debut)}" onchange="refreshCloturePeriodePreview()" />
            </div>
            <div class="form-group">
              <label>Au (Date fin)</label>
              <input type="date" id="cf-fin" class="input" value="${esc(ap.periode_fin)}" onchange="refreshCloturePeriodePreview()" />
            </div>
          </div>

          <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-bottom:12px;padding:10px;border-radius:10px;background:rgba(8,15,32,0.65);border:1px solid rgba(34,211,238,0.25);">
            <div>
              <div style="font-size:11px;color:#9FB2D4;">Recettes période</div>
              <div style="font-weight:900;color:#10B981;">${fmtFCFA(ap.total_recettes)}</div>
            </div>
            <div>
              <div style="font-size:11px;color:#9FB2D4;">Dépenses période</div>
              <div style="font-weight:900;color:#EF4444;">${fmtFCFA(ap.total_depenses)}</div>
            </div>
            <div>
              <div style="font-size:11px;color:#9FB2D4;">Solde théorique</div>
              <div style="font-weight:900;color:#22D3EE;">${fmtFCFA(ap.solde_theorique)}</div>
            </div>
          </div>

          <div class="form-grid" style="margin-bottom:12px;">
            <div class="form-group">
              <label>Montant physique compté en caisse (FCFA) *</label>
              <input type="number" id="cf-physique" class="input" value="${ap.solde_theorique}" />
            </div>
            <div class="form-group">
              <label>Observations / Détail coupures &amp; Mobile Money</label>
              <input type="text" id="cf-obs" class="input" placeholder="Ex: Caisse conforme, vérification mensuelle..." />
            </div>
          </div>

          <button class="btn btn-emerald" onclick="submitCreateFinancialClosure()">
            🔒 Valider &amp; Enregistrer le Procès-Verbal de Clôture
          </button>
        </div>
      </div>

      <div class="card" style="margin-bottom:0;">
        <div class="card-header">
          <div>
            <div class="card-title">📊 Ventilation de la Période Sélectionnée</div>
            <div class="card-subtitle">Du ${esc(ap.periode_debut)} au ${esc(ap.periode_fin)}</div>
          </div>
        </div>
        <div class="card-body" style="font-size:13px;">
          <strong>Modes d'encaissement :</strong>
          <ul style="margin:6px 0 12px 18px;line-height:1.6;">
            ${ap.repartition_recettes.length
              ? ap.repartition_recettes.map((r) => `<li>${esc(r.mode_paiement)} (${r.nb_recus} reçu(s)) : <strong>${fmtFCFA(r.total)}</strong></li>`).join("")
              : `<li>Aucun encaissement sur cette période.</li>`}
          </ul>
          <strong>Catégories de dépenses :</strong>
          <ul style="margin:6px 0 0 18px;line-height:1.6;">
            ${ap.repartition_depenses.length
              ? ap.repartition_depenses.map((d) => `<li>${esc(d.categorie)} (${d.nb_pieces} pièce(s)) : <strong>${fmtFCFA(d.total)}</strong></li>`).join("")
              : `<li>Aucune dépense sur cette période.</li>`}
          </ul>
        </div>
      </div>
    </div>

    <div class="card" style="margin-bottom:0;">
      <div class="card-header">
        <div>
          <div class="card-title">📜 Historique des Clôtures Financières Validées (${list.length})</div>
          <div class="card-subtitle">Procès-verbaux d'arrêtés de caisse conservés et réimprimables</div>
        </div>
      </div>
      <div class="table-wrap">
        <table class="data-table">
          <thead>
            <tr><th>Référence PV</th><th>Période</th><th>Recettes</th><th>Dépenses</th><th>Solde Théorique</th><th>Comptage Physique</th><th>Écart</th><th>Établi par</th><th>Action</th></tr>
          </thead>
          <tbody>
            ${list.length ? list.map((c, idx) => `
              <tr>
                <td><strong>${esc(c.reference)}</strong><div style="font-size:11px;opacity:0.75;">${esc(c.cree_le)}</div></td>
                <td style="font-size:12px;">${esc(c.periode_debut)} → ${esc(c.periode_fin)}</td>
                <td>${fmtFCFA(c.total_recettes)}</td>
                <td>${fmtFCFA(c.total_depenses)}</td>
                <td><strong>${fmtFCFA(c.solde_theorique)}</strong></td>
                <td><strong>${fmtFCFA(c.solde_physique)}</strong></td>
                <td>
                  <span class="badge ${c.ecart === 0 ? 'badge-green' : 'badge-red'}">
                    ${c.ecart === 0 ? "Conforme (0)" : fmtFCFA(c.ecart)}
                  </span>
                </td>
                <td>${esc(c.cree_par)}</td>
                <td><button class="btn btn-sm btn-outline" onclick="previewPvClotureCaisse(${idx})">🖨️ PV A4</button></td>
              </tr>
            `).join("") : `<tr><td colspan="9" style="text-align:center;padding:18px;">Aucun procès-verbal d'arrêté enregistré pour le moment.</td></tr>`}
          </tbody>
        </table>
      </div>
    </div>
  `;
}

function refreshCloturePeriodePreview() {
  window._clotFinDebut = document.getElementById("cf-debut")?.value || "";
  window._clotFinFin = document.getElementById("cf-fin")?.value || "";
  const inner = document.getElementById("caisse-inner");
  if (inner) renderCloturesFinancieresTab(inner);
}

async function submitCreateFinancialClosure() {
  const body = {
    periode_debut: document.getElementById("cf-debut").value,
    periode_fin: document.getElementById("cf-fin").value,
    solde_physique: Number(document.getElementById("cf-physique").value || 0),
    observations: document.getElementById("cf-obs").value,
  };
  try {
    const res = await api("/api/nebula/clotures_financieres", { method: "POST", body });
    showToast(`Procès-verbal ${res.closure.reference} validé et enregistré !`);
    await renderCloturesFinancieresTab(document.getElementById("caisse-inner"));
  } catch (err) {
    showToast(err.message, true);
  }
}

function previewPvClotureCaisse(idx) {
  const list = window._lastCloturesFinData?.clotures || [];
  const c = list[idx];
  if (!c) return;
  const ville = STATE.parametres.ville || "Diabo";
  document.getElementById("print-modal-title").textContent = `Procès-Verbal d'Arrêté de Caisse — ${c.reference}`;
  document.getElementById("print-modal-body").innerHTML = `
    <div class="official-sheet" style="padding:28px;">
      ${renderOfficialHeaderHtml({ showTopDate: false })}
      <div class="official-doc-title" style="margin:20px 0;">
        <h2>PROCÈS-VERBAL D'ARRÊTÉ CONTRADICTOIRE DE CAISSE</h2>
        <div style="font-size:12.5px;margin-top:4px;">Référence : <strong>${esc(c.reference)}</strong> · Période du <strong>${esc(c.periode_debut)}</strong> au <strong>${esc(c.periode_fin)}</strong></div>
      </div>

      <table class="official-table" style="margin:18px 0;">
        <thead>
          <tr><th style="text-align:left;">Rubrique financière</th><th>Montant (FCFA)</th></tr>
        </thead>
        <tbody>
          <tr><td style="text-align:left;">Total des recettes encaissées validées sur la période</td><td><strong>${fmtFCFA(c.total_recettes)}</strong></td></tr>
          <tr><td style="text-align:left;">Total des dépenses engagées sur la période</td><td><strong>${fmtFCFA(c.total_depenses)}</strong></td></tr>
          <tr><td style="text-align:left;"><strong>Solde théorique attendu en caisse</strong></td><td><strong>${fmtFCFA(c.solde_theorique)}</strong></td></tr>
          <tr><td style="text-align:left;"><strong>Encaisse physique constatée (Espèces + Mobile Money)</strong></td><td><strong>${fmtFCFA(c.solde_physique)}</strong></td></tr>
          <tr><td style="text-align:left;">Écart constaté (Physique − Théorique)</td><td><strong>${c.ecart === 0 ? "0 FCFA (Conforme)" : fmtFCFA(c.ecart)}</strong></td></tr>
        </tbody>
      </table>

      <p style="font-size:13px;margin:14px 0;"><strong>Observations :</strong> ${esc(c.observations || "Aucune observation particulière — Caisse arrêtée et vérifiée.")}</p>

      <div style="display:flex;justify-content:space-between;margin-top:38px;font-size:13px;">
        <div style="text-align:center;width:44%;">
          <strong>L'Intendant / Gestionnaire</strong>
          <div style="margin-top:52px;">${esc(c.cree_par)}</div>
        </div>
        <div style="text-align:center;width:44%;">
          <div>Fait à ${esc(ville)}, le ${dateFr(c.cree_le)}</div>
          <strong style="display:block;margin-top:4px;">${esc(STATE.parametres.chef_etablissement_titre || "Le Directeur")}</strong>
          <div style="margin-top:44px;font-weight:bold;">${esc(STATE.parametres.chef_etablissement_nom || "")}</div>
        </div>
      </div>
    </div>
  `;
  document.getElementById("print-modal").classList.add("open");
}
