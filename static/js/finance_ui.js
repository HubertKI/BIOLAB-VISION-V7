// ==========================================================================
// BIOLAB NEBULA — CAISSE · IMAGE DE REÇU PARTAGEABLE (WHATSAPP, SMS)
// Génération 100 % locale (Canvas), sans bibliothèque externe ni réseau.
// Le document imprimé A4 (renderRecuPrint) reste la pièce officielle ;
// cette image est une notification informative pour les familles.
// ==========================================================================

// Reprend exactement la logique de dessin de renderQrSvg (motif déterministe,
// pas un vrai lecteur QR) pour garder le même repère visuel sur l'image.
function drawPseudoQrOnCanvas(ctx, codeText, x, y, size) {
  let hash = 2166136261;
  const str = String(codeText || "CEG-DIABO");
  for (let i = 0; i < str.length; i++) {
    hash ^= str.charCodeAt(i);
    hash = Math.imul(hash, 16777619);
  }
  const n = 13;
  const cell = size / n;
  const isFinder = (r, c) => (r < 4 && c < 4) || (r < 4 && c >= n - 4) || (r >= n - 4 && c < 4);

  ctx.fillStyle = "#ffffff";
  ctx.fillRect(x - 3, y - 3, size + 6, size + 6);
  ctx.strokeStyle = "#cbd5e1";
  ctx.strokeRect(x - 3, y - 3, size + 6, size + 6);

  const drawFinder = (r0, c0) => {
    ctx.fillStyle = "#000000";
    ctx.fillRect(x + c0 * cell, y + r0 * cell, 3 * cell, 3 * cell);
    ctx.fillStyle = "#ffffff";
    ctx.fillRect(x + (c0 + 0.5) * cell, y + (r0 + 0.5) * cell, 2 * cell, 2 * cell);
    ctx.fillStyle = "#000000";
    ctx.fillRect(x + (c0 + 1) * cell, y + (r0 + 1) * cell, 1 * cell, 1 * cell);
  };
  drawFinder(0, 0);
  drawFinder(0, n - 3);
  drawFinder(n - 3, 0);

  let seed = Math.abs(hash) || 1234567;
  ctx.fillStyle = "#000000";
  for (let r = 0; r < n; r++) {
    for (let c = 0; c < n; c++) {
      if (isFinder(r, c)) continue;
      seed = (seed * 1103515245 + 12345) & 0x7fffffff;
      if ((seed >> 10) % 2 === 0) {
        ctx.fillRect(x + c * cell, y + r * cell, cell + 0.4, cell + 0.4);
      }
    }
  }
}

function wrapCanvasText(ctx, text, maxWidth) {
  const words = String(text || "").split(/\s+/).filter(Boolean);
  const lines = [];
  let current = "";
  words.forEach((word) => {
    const trial = current ? `${current} ${word}` : word;
    if (ctx.measureText(trial).width > maxWidth && current) {
      lines.push(current);
      current = word;
    } else {
      current = trial;
    }
  });
  if (current) lines.push(current);
  return lines;
}

function buildReceiptShareCanvas(rec) {
  const W = 720;
  const PAD = 40;
  const p = STATE.parametres || {};
  const ville = p.ville || "Diabo";
  const canvas = document.createElement("canvas");
  const ctx = canvas.getContext("2d");
  ctx.font = "700 20px 'Segoe UI', Arial, sans-serif";
  const schoolLines = wrapCanvasText(ctx, (p.nom_etablissement || "CEG DE DIABO").toUpperCase(), W - PAD * 2);
  const H = 560 + schoolLines.length * 26;
  canvas.width = W;
  canvas.height = H;

  // Fond et cadre
  ctx.fillStyle = "#ffffff";
  ctx.fillRect(0, 0, W, H);
  ctx.fillStyle = "#0F2342";
  ctx.fillRect(0, 0, W, 10);
  ctx.strokeStyle = "#CBD5E1";
  ctx.lineWidth = 1.5;
  ctx.strokeRect(0.75, 0.75, W - 1.5, H - 1.5);

  let y = 48;
  ctx.textAlign = "center";
  ctx.fillStyle = "#0F2342";
  ctx.font = "700 20px 'Segoe UI', Arial, sans-serif";
  schoolLines.forEach((line) => {
    ctx.fillText(line, W / 2, y);
    y += 26;
  });
  ctx.font = "600 13px 'Segoe UI', Arial, sans-serif";
  ctx.fillStyle = "#0E7490";
  ctx.fillText("REÇU DE PAIEMENT — DOCUMENT INFORMATIF", W / 2, y + 14);
  y += 34;

  ctx.strokeStyle = "#E2E8F0";
  ctx.beginPath();
  ctx.moveTo(PAD, y);
  ctx.lineTo(W - PAD, y);
  ctx.stroke();
  y += 34;

  const field = (label, value, valueColor) => {
    ctx.textAlign = "left";
    ctx.font = "700 10.5px 'Segoe UI', Arial, sans-serif";
    ctx.fillStyle = "#64748B";
    ctx.fillText(label.toUpperCase(), PAD, y);
    y += 20;
    ctx.font = "600 17px 'Segoe UI', Arial, sans-serif";
    ctx.fillStyle = valueColor || "#0F172A";
    ctx.fillText(value, PAD, y);
    y += 30;
  };

  field("N° de reçu", rec.numero_recu, "#0E7490");
  field("Élève", `${rec.nom} ${rec.prenom} — ${rec.matricule}`);
  field("Classe", rec.classe_nom || "—");

  // Montant en évidence
  ctx.fillStyle = "#ECFDF5";
  ctx.fillRect(PAD, y - 4, W - PAD * 2, 70);
  ctx.textAlign = "left";
  ctx.font = "700 11px 'Segoe UI', Arial, sans-serif";
  ctx.fillStyle = "#047857";
  ctx.fillText("MONTANT VERSÉ", PAD + 18, y + 20);
  ctx.font = "800 30px 'Segoe UI', Arial, sans-serif";
  ctx.fillStyle = "#047857";
  ctx.fillText(fmtFCFA(rec.montant), PAD + 18, y + 52);
  y += 90;

  field("Mode de règlement", `${rec.mode_paiement}${rec.reference ? ` (${rec.reference})` : ""}`);
  const reste = Number(rec.reste_actuel ?? 0);
  field("Reste à payer après ce versement", fmtFCFA(reste), reste > 0 ? "#B45309" : "#047857");
  field("Date & lieu", `${ville}, le ${rec.date_paiement}`);

  // Repère visuel (pas un code QR lisible par un lecteur)
  const qrSize = 92;
  drawPseudoQrOnCanvas(ctx, `${rec.numero_recu}|${rec.matricule}|${rec.montant}`, W - PAD - qrSize, y - 92, qrSize);
  ctx.textAlign = "right";
  ctx.font = "italic 9.5px 'Segoe UI', Arial, sans-serif";
  ctx.fillStyle = "#94A3B8";
  ctx.fillText("Repère visuel", W - PAD, y + 4);

  ctx.strokeStyle = "#E2E8F0";
  ctx.beginPath();
  ctx.moveTo(PAD, y + 22);
  ctx.lineTo(W - PAD, y + 22);
  ctx.stroke();

  ctx.textAlign = "center";
  ctx.font = "italic 11px 'Segoe UI', Arial, sans-serif";
  ctx.fillStyle = "#64748B";
  ctx.fillText("Image informative envoyée pour information à la famille.", W / 2, y + 48);
  ctx.fillText("Le reçu imprimé et signé au bureau de l'Intendance fait seul foi.", W / 2, y + 66);

  return canvas;
}

window.shareReceiptImage = function shareReceiptImage() {
  const rec = window._lastRecuData;
  if (!rec) {
    showToast("Aucun reçu ouvert pour le moment.", true);
    return;
  }
  const canvas = buildReceiptShareCanvas(rec);
  canvas.toBlob((blob) => {
    if (!blob) {
      showToast("Impossible de générer l'image du reçu.", true);
      return;
    }
    const filename = `Recu_${rec.numero_recu}.png`;
    const file = (typeof File !== "undefined") ? new File([blob], filename, { type: "image/png" }) : null;
    if (file && navigator.canShare && navigator.canShare({ files: [file] })) {
      navigator.share({
        files: [file],
        title: `Reçu ${rec.numero_recu}`,
        text: `Reçu de paiement ${fmtFCFA(rec.montant)} — ${rec.nom} ${rec.prenom} (${rec.matricule})`,
      }).catch(() => {});
      return;
    }
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    setTimeout(() => {
      URL.revokeObjectURL(url);
      a.remove();
    }, 1500);
    showToast("Image du reçu téléchargée : vous pouvez la partager sur WhatsApp depuis vos fichiers.");
  }, "image/png", 0.95);
};

// Surcharge non destructive : ajoute un bandeau de partage juste avant le
// corps imprimable, sans toucher au contenu officiel ni aux deux souches.
(function wrapReceiptPrintForSharing() {
  const original = window.renderRecuPrint;
  if (typeof original !== "function") return;
  window.renderRecuPrint = function renderRecuPrintWithShareBar(rec) {
    original(rec);
    window._lastRecuData = rec;
    const body = document.getElementById("print-modal-body");
    const sheet = body?.querySelector(".official-sheet");
    if (!body || !sheet || body.querySelector(".recu-share-bar")) return;
    const bar = document.createElement("div");
    bar.className = "no-print recu-share-bar";
    bar.innerHTML = `
      <button type="button" class="btn btn-sm btn-emerald" onclick="shareReceiptImage()">📲 Partager l'image (WhatsApp)</button>
      <span class="recu-share-hint">Image informative pour la famille — le document imprimé ci-dessous reste la pièce officielle.</span>
    `;
    body.insertBefore(bar, sheet);
  };
})();
