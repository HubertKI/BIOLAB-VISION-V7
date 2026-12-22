// ==========================================================================
// BIOLAB NEBULA 7.12 — APPAIRAGE SÉCURISÉ PAR QR CODE (CONNEXION RAPIDE TÉLÉPHONE)
// Le QR encode l'adresse réseau du poste central + un jeton à usage unique.
// Le téléphone le scanne avec son appareil photo natif (aucune caméra intégrée
// au site : nécessite HTTPS, indisponible de façon fiable en 100% hors ligne).
// ==========================================================================

function renderRealQrSvg(text, moduleScale = 5) {
  if (typeof window.qrcode !== "function") {
    return `<div style="padding:16px;color:#b91c1c;font-size:12.5px;">Bibliothèque QR indisponible.</div>`;
  }
  const qr = window.qrcode(0, "M");
  qr.addData(text);
  qr.make();
  const count = qr.getModuleCount();
  const quiet = 4;
  const size = (count + quiet * 2) * moduleScale;
  let rects = "";
  for (let r = 0; r < count; r++) {
    for (let c = 0; c < count; c++) {
      if (qr.isDark(r, c)) {
        const x = (c + quiet) * moduleScale;
        const y = (r + quiet) * moduleScale;
        rects += `<rect x="${x}" y="${y}" width="${moduleScale}" height="${moduleScale}" fill="#000"/>`;
      }
    }
  }
  return `<svg width="${size}" height="${size}" viewBox="0 0 ${size} ${size}" xmlns="http://www.w3.org/2000/svg" style="background:#fff;border-radius:8px;">
    <rect width="${size}" height="${size}" fill="#fff"/>${rects}
  </svg>`;
}

window._qrPairingPollTimer = null;
window._qrPairingToken = null;

function stopQrPairingPolling() {
  if (window._qrPairingPollTimer) {
    clearInterval(window._qrPairingPollTimer);
    window._qrPairingPollTimer = null;
  }
}

async function startQrPairingPolling(token, validiteSecondes) {
  stopQrPairingPolling();
  let remaining = validiteSecondes;
  window._qrPairingPollTimer = setInterval(async () => {
    remaining -= 3;
    const countEl = document.getElementById("qr-pairing-countdown");
    if (countEl) countEl.textContent = remaining > 0 ? `Valable encore ${remaining} s` : "QR expiré";
    if (remaining <= 0) {
      stopQrPairingPolling();
      return;
    }
    try {
      const etat = await api(`/api/qr_pairing/etat?token=${encodeURIComponent(token)}`);
      if (etat.utilise) {
        stopQrPairingPolling();
        const zone = document.getElementById("qr-pairing-zone");
        if (zone) {
          zone.innerHTML = `
            <div style="text-align:center;padding:24px 12px;">
              <div style="font-size:38px;">✅</div>
              <div style="font-weight:800;color:#047857;margin-top:8px;">Téléphone connecté avec succès !</div>
              <div style="font-size:12.5px;color:#64748b;margin-top:4px;">La session est indépendante : vous pouvez la révoquer depuis Paramètres › Sécurité (liste des sessions actives).</div>
            </div>
          `;
        }
      }
    } catch (_) {
      // on continue de sonder silencieusement
    }
  }, 3000);
}

window.openQrPairingModal = async function openQrPairingModal() {
  document.getElementById("form-modal-title").textContent = "Connecter mon téléphone (QR)";
  document.getElementById("form-modal-body").innerHTML = `
    <div id="qr-pairing-zone" style="text-align:center;padding:10px;">
      <div style="color:#64748b;font-size:13px;">Génération du QR…</div>
    </div>
  `;
  document.getElementById("form-modal-footer").innerHTML = `
    <button class="btn btn-outline" onclick="closeFormModal()">Fermer</button>
    <button class="btn btn-primary" onclick="openQrPairingModal()">🔄 Régénérer le QR</button>
  `;
  document.getElementById("form-modal").classList.add("open");

  try {
    const [pairRes, syncRes] = await Promise.all([
      api("/api/qr_pairing/generer", { method: "POST" }),
      api("/api/sync/infos"),
    ]);
    const lanIps = syncRes.lan_ips || [];
    const zone = document.getElementById("qr-pairing-zone");
    if (!lanIps.length) {
      zone.innerHTML = `
        <div class="vs-empty-state">
          <span>📶</span>
          <strong>Réseau local non activé</strong>
          <p>Activez le réseau local dans <em>Paramètres › Sécurité</em> et assurez-vous que votre téléphone est connecté au même Wi-Fi que ce poste, puis réessayez.</p>
        </div>
      `;
      return;
    }
    const url = `http://${lanIps[0]}:${syncRes.port}/?qr=${encodeURIComponent(pairRes.token)}`;
    zone.innerHTML = `
      <div style="display:flex;justify-content:center;margin-bottom:10px;">${renderRealQrSvg(url)}</div>
      <div style="font-weight:700;color:#0f2342;font-size:13px;">Scannez ce QR avec l'appareil photo de votre téléphone</div>
      <div style="font-size:11.5px;color:#64748b;margin-top:4px;">Votre téléphone doit être connecté au même réseau Wi-Fi que ce poste.</div>
      <div id="qr-pairing-countdown" style="font-size:11.5px;color:#b45309;font-weight:700;margin-top:8px;">Valable encore ${pairRes.validite_secondes} s</div>
    `;
    window._qrPairingToken = pairRes.token;
    startQrPairingPolling(pairRes.token, pairRes.validite_secondes);
  } catch (err) {
    const zone = document.getElementById("qr-pairing-zone");
    if (zone) zone.innerHTML = `<div style="color:#b91c1c;padding:16px;">${esc(err.message)}</div>`;
  }
};
