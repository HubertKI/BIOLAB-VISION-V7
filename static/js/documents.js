// ==========================================================================
// BIOLAB NEBULA 7.0 — MODULE DOCUMENTS & ARCHIVES (static/js/documents.js)
// Espace 05 · Documents (PDF p. 10) : Registre chronologique et archivage
// en 1 clic des pièces administratives produites (A4).
// ==========================================================================

async function archiveCurrentPrintDocument() {
  const titleEl = document.getElementById("print-modal-title");
  const bodyEl = document.getElementById("print-modal-body");
  if (!bodyEl || !bodyEl.innerHTML.trim()) {
    return showToast("Aucun document affiché à archiver.", true);
  }
  const titre = (titleEl?.textContent || "Document officiel").trim();
  const clSel = STATE.classes.find((c) => c.id === Number(STATE.selectedClasseId));
  try {
    const res = await api("/api/nebula/documents_archives", {
      method: "POST",
      body: {
        titre,
        classe_nom: clSel ? clSel.nom : "",
        concerne_label: titre,
        contenu_html: bodyEl.innerHTML,
      },
    });
    showToast(`Archivé au registre officiel sous le n° ${res.document.reference_doc} !`);
    if (STATE.page === "documents" && typeof loadArchivesDocumentairesSection === "function") {
      loadArchivesDocumentairesSection();
    }
  } catch (err) {
    showToast(err.message, true);
  }
}

async function loadArchivesDocumentairesSection() {
  const host = document.getElementById("nebula-doc-archives-host");
  if (!host) return;
  const q = document.getElementById("arch-doc-q")?.value || "";
  const tp = document.getElementById("arch-doc-type")?.value || "";
  const res = await api(`/api/nebula/documents_archives?q=${encodeURIComponent(q)}&type=${encodeURIComponent(tp)}`);
  const docs = res.documents || [];
  const types = res.types || [];

  host.innerHTML = `
    <div class="card">
      <div class="card-header">
        <div>
          <div class="card-title">🗄️ Registre &amp; Archives Documentaires Officielles (${docs.length})</div>
          <div class="card-subtitle">Conservez et réimprimez à l'identique les certificats, états DPEPS, fiches et bulletins archivés</div>
        </div>
      </div>
      <div class="card-body" style="padding-bottom:8px;">
        <div class="form-grid">
          <div class="form-group">
            <label>Rechercher une référence, un titre ou un élève</label>
            <input type="text" id="arch-doc-q" class="input" value="${esc(q)}" placeholder="Ex: DOC-CEGD, Certificat, LOMPO..." onkeydown="if(event.key==='Enter')loadArchivesDocumentairesSection()" />
          </div>
          <div class="form-group">
            <label>Type de pièce</label>
            <select id="arch-doc-type" class="input" onchange="loadArchivesDocumentairesSection()">
              <option value="">Tous les types de documents</option>
              ${types.map((t) => `<option value="${esc(t)}" ${t === tp ? "selected" : ""}>${esc(t)}</option>`).join("")}
            </select>
          </div>
          <div style="display:flex;align-items:end;">
            <button class="btn btn-primary" onclick="loadArchivesDocumentairesSection()">🔎 Filtrer le registre</button>
          </div>
        </div>
      </div>
      <div class="table-wrap">
        <table class="data-table">
          <thead>
            <tr><th>N° Référence</th><th>Type</th><th>Intitulé de la pièce</th><th>Année</th><th>Archivé par</th><th>Date</th><th>Action</th></tr>
          </thead>
          <tbody>
            ${docs.length ? docs.map((d) => `
              <tr>
                <td><code>${esc(d.reference_doc)}</code></td>
                <td><span class="badge badge-blue">${esc(d.type_document)}</span></td>
                <td><strong>${esc(d.titre)}</strong></td>
                <td>${esc(d.annee_scolaire)}</td>
                <td>${esc(d.cree_par)}</td>
                <td style="font-size:12px;">${esc(d.cree_le)}</td>
                <td><button class="btn btn-sm btn-emerald" onclick="reopenArchivedDocument(${d.id})">👁️ Ouvrir / Réimprimer</button></td>
              </tr>
            `).join("") : `<tr><td colspan="7" style="text-align:center;padding:20px;">Aucune pièce archivée pour le moment. Dans n'importe quel aperçu avant impression A4, cliquez sur « 🗄️ Archiver au registre » pour conserver une copie officielle numérotée.</td></tr>`}
          </tbody>
        </table>
      </div>
    </div>
  `;
}

async function reopenArchivedDocument(docId) {
  try {
    const res = await api(`/api/nebula/documents_archives?id=${docId}`);
    const d = res.document;
    document.getElementById("print-modal-title").textContent = `[Archive ${d.reference_doc}] ${d.titre}`;
    document.getElementById("print-modal-body").innerHTML = d.contenu_html;
    document.getElementById("print-modal").classList.add("open");
  } catch (err) {
    showToast(err.message, true);
  }
}
