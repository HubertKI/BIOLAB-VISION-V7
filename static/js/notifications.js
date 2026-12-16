// ==========================================================================
// BIOLAB NEBULA 7.0 — NOTIFICATIONS CENTRALISÉES, RECHERCHE GLOBALE & COMPTEURS
// Sections 5.1 (Centre de notifications) & 5.2 (Recherche globale par droits)
// ==========================================================================

window.NEBULA_NOTIFS_CACHE = [];

function initNebulaSurfaceMode() {
  const saved = localStorage.getItem("nebula_surface_mode") || "hybrid";
  document.body.setAttribute("data-surface", saved === "dark" ? "dark" : "hybrid");
  updateSurfaceToggleBtn();
}

function toggleNebulaSurfaceMode() {
  const cur = document.body.getAttribute("data-surface") || "hybrid";
  const next = cur === "hybrid" ? "dark" : "hybrid";
  document.body.setAttribute("data-surface", next);
  localStorage.setItem("nebula_surface_mode", next);
  updateSurfaceToggleBtn();
  showToast(
    next === "hybrid"
      ? "Mode Hybride activé : Cockpit sombre NEBULA + Grands tableaux clairs ultra-lisibles."
      : "Mode 100 % Sombre NEBULA activé sur tous les écrans."
  );
}

function updateSurfaceToggleBtn() {
  const btn = document.getElementById("nebula-surface-btn");
  if (!btn) return;
  const cur = document.body.getAttribute("data-surface") || "hybrid";
  if (cur === "hybrid") {
    btn.innerHTML = "☀️ Tableaux Clairs";
    btn.title = "Basculer vers l'affichage 100 % Sombre NEBULA";
  } else {
    btn.innerHTML = "🌙 100 % Sombre";
    btn.title = "Basculer vers les grands tableaux clairs haute lisibilité";
  }
}

function animateNebulaNumbers(root = document) {
  const prefersReduced = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const els = root.querySelectorAll(".nebula-counter[data-target]");
  els.forEach((el) => {
    const rawTarget = Number(el.getAttribute("data-target") || 0);
    const suffix = el.getAttribute("data-suffix") || "";
    const isFcfa = el.getAttribute("data-fcfa") === "1";
    const fmtVal = (v) => (isFcfa ? `${Math.round(v).toLocaleString("fr-FR")} FCFA` : `${Math.round(v).toLocaleString("fr-FR")}${suffix}`);

    if (prefersReduced || !Number.isFinite(rawTarget) || rawTarget === 0) {
      el.textContent = fmtVal(rawTarget);
      return;
    }

    const duration = 520;
    const startTs = performance.now();
    function tick(now) {
      const p = Math.min(1, (now - startTs) / duration);
      const eased = 1 - Math.pow(1 - p, 3);
      el.textContent = fmtVal(rawTarget * eased);
      if (p < 1) requestAnimationFrame(tick);
      else el.textContent = fmtVal(rawTarget);
    }
    requestAnimationFrame(tick);
  });
}

// Notification Slide + Success Burst
window.showToast = function showNebulaToast(msg, isError = false) {
  const box = document.getElementById("toast");
  if (!box) return;
  box.style.borderLeftColor = isError ? "#EF4444" : "#10B981";
  box.style.borderColor = isError ? "rgba(239, 68, 68, 0.55)" : "rgba(34, 211, 238, 0.45)";
  box.innerHTML = `<span>${isError ? "⚠️" : "✨"}</span><span>${esc(msg)}</span>`;
  box.classList.remove("visible");
  void box.offsetWidth;
  box.classList.add("visible");
  clearTimeout(box._timer);
  box._timer = setTimeout(() => {
    box.classList.remove("visible");
    box.style.display = "none";
  }, 3400);
};

function toggleLoginDemoHint() {
  const box = document.getElementById("login-demo-hint-box");
  if (!box) return;
  box.style.display = box.style.display === "none" ? "block" : "none";
}

// ==========================================================================
// 5.1 CENTRE DE NOTIFICATIONS INTELLIGENT (PRIORISÉ & CLIQUABLE)
// ==========================================================================
async function refreshNebulaNotificationCenter() {
  if (!STATE.user) return;
  try {
    const res = await api("/api/nebula/notifications");
    const items = res.notifications || [];
    window.NEBULA_NOTIFS_CACHE = items;

    const badge = document.getElementById("top-notif-badge");
    if (badge) {
      if (items.length > 0) {
        badge.textContent = String(items.length);
        badge.style.display = "inline-flex";
        const hasCrit = items.some((n) => n.priorite === "critique");
        badge.style.background = hasCrit ? "#EF4444" : "#F59E0B";
        badge.style.color = hasCrit ? "#FFFFFF" : "#080F20";
      } else {
        badge.style.display = "none";
      }
    }

    const body = document.getElementById("nebula-notif-list");
    if (body) renderNebulaNotifItems(body, items);
  } catch (_) {}
}

function toggleNotificationCenter() {
  const drawer = document.getElementById("nebula-notif-drawer");
  if (!drawer) return;
  const willOpen = drawer.style.display !== "flex";
  drawer.style.display = willOpen ? "flex" : "none";
  if (willOpen) {
    refreshNebulaNotificationCenter();
  }
}

function renderNebulaNotifItems(container, items) {
  if (!items.length) {
    container.innerHTML = `
      <div style="text-align:center;padding:34px 16px;color:#9FB2D4;">
        <div style="font-size:28px;margin-bottom:8px;">✅</div>
        <strong style="color:#EAF2FF;">Aucune alerte en attente</strong>
        <div style="font-size:12px;margin-top:4px;">Toutes les vérifications de votre espace sont à jour.</div>
      </div>
    `;
    return;
  }

  const prioStyle = {
    critique: { border: "#EF4444", bg: "rgba(239,68,68,0.14)", label: "CRITIQUE", badgeCls: "badge-red" },
    attention: { border: "#F59E0B", bg: "rgba(245,158,11,0.12)", label: "ATTENTION", badgeCls: "badge-amber" },
    info: { border: "#22D3EE", bg: "rgba(34,211,238,0.10)", label: "INFORMATION", badgeCls: "badge-sky" },
  };

  container.innerHTML = items.map((it, idx) => {
    const st = prioStyle[it.priorite] || prioStyle.info;
    return `
      <div style="background:${st.bg};border:1px solid rgba(148,163,184,0.18);border-left:4px solid ${st.border};border-radius:11px;padding:11px 13px;margin-bottom:9px;">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;margin-bottom:5px;">
          <span class="badge ${st.badgeCls}" style="font-size:10px;">${st.label} · ${esc(it.categorie)}</span>
        </div>
        <div style="font-weight:800;font-size:13px;color:#EAF2FF;">${esc(it.titre)}</div>
        <div style="font-size:12px;color:#9FB2D4;margin-top:3px;line-height:1.45;">${esc(it.message)}</div>
        <div style="margin-top:8px;">
          <button type="button" class="btn btn-sm btn-primary" onclick="openNotificationTarget(${idx})">
            → ${esc(it.action_label || "Ouvrir la rubrique")}
          </button>
        </div>
      </div>
    `;
  }).join("");
}

function openNotificationTarget(idx) {
  const it = window.NEBULA_NOTIFS_CACHE[idx];
  const drawer = document.getElementById("nebula-notif-drawer");
  if (drawer) drawer.style.display = "none";
  if (!it) return;

  if (it.classe_id) STATE.selectedClasseId = Number(it.classe_id);
  if (it.matiere_id) STATE.selectedMatiereId = Number(it.matiere_id);

  if (it.target_page === "notes" && it.target_subtab) STATE.notesSubtab = it.target_subtab;
  if (it.target_page === "caisse" && it.target_subtab) STATE.caisseSubtab = it.target_subtab;
  if (it.target_page === "parametres" && it.target_subtab) STATE.paramSubtab = it.target_subtab;
  if (it.target_page === "espace_prof" && it.target_subtab) STATE.espaceProfSubtab = it.target_subtab;

  navigateTo(it.target_page);
}

// ==========================================================================
// 5.2 RECHERCHE GLOBALE MULTI-ENTITÉS (ÉLÈVE, PROF, CLASSE, MATIÈRE, REÇU, DOC)
// ==========================================================================
let _nebulaSearchTimer = null;

function bindNebulaOmniboxSearch() {
  const gSearch = document.getElementById("global-search");
  const gDrop = document.getElementById("global-search-results");
  if (!gSearch || !gDrop) return;

  gSearch.placeholder = "Recherche globale (élève, matricule, classe, matière, reçu…)";
  gSearch.addEventListener("input", () => {
    const q = gSearch.value.trim();
    clearTimeout(_nebulaSearchTimer);
    if (!q) {
      gDrop.classList.remove("open");
      return;
    }
    _nebulaSearchTimer = setTimeout(async () => {
      try {
        const res = await api(`/api/nebula/search?q=${encodeURIComponent(q)}`);
        const hits = res.results || [];
        window._lastOmniboxHits = hits;
        if (!hits.length) {
          gDrop.innerHTML = `<div style="padding:12px;color:#9FB2D4;font-size:12.5px;">Aucun résultat dans vos rubriques autorisées.</div>`;
        } else {
          gDrop.innerHTML = hits.map((h, i) => `
            <div class="search-hit" style="display:flex;justify-content:space-between;align-items:center;gap:10px;" onclick="executeOmniboxHit(${i})">
              <div style="min-width:0;">
                <div style="font-weight:800;color:#EAF2FF;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">
                  ${h.icon} ${esc(h.title)}
                </div>
                <div style="font-size:11px;color:#9FB2D4;">${esc(h.type)} · ${esc(h.subtitle)}</div>
              </div>
              <span class="badge badge-sky" style="font-size:10.5px;">${esc(h.badge || h.type)}</span>
            </div>
          `).join("");
        }
        gDrop.classList.add("open");
      } catch (_) {}
    }, 150);
  });
}

function executeOmniboxHit(idx) {
  const h = (window._lastOmniboxHits || [])[idx];
  const gDrop = document.getElementById("global-search-results");
  const gSearch = document.getElementById("global-search");
  if (gDrop) gDrop.classList.remove("open");
  if (gSearch) gSearch.value = "";
  if (!h) return;

  const role = STATE.user?.role || "DIRECTEUR";
  if (h.action === "eleve") {
    STATE.selectedClasseId = h.classe_id;
    if (role === "PROFESSEUR") {
      STATE.espaceProfSubtab = "saisie";
      navigateTo("espace_prof");
    } else if (role === "INTENDANT") {
      navigateTo("eleves");
    } else {
      previewCertificatScolarite(h.eleve_id);
    }
  } else if (h.action === "recu") {
    previewRecuById(h.recu_id);
  } else if (h.action === "classe") {
    STATE.selectedClasseId = h.classe_id;
    if (role === "PROFESSEUR") {
      STATE.espaceProfSubtab = "saisie";
      navigateTo("espace_prof");
    } else {
      navigateTo("listes");
    }
  } else if (h.action === "matiere") {
    STATE.selectedMatiereId = h.matiere_id;
    if (role === "PROFESSEUR") {
      STATE.espaceProfSubtab = "saisie";
      navigateTo("espace_prof");
    } else {
      STATE.notesSubtab = "saisie";
      navigateTo("notes");
    }
  } else if (h.action === "archive_doc" && typeof reopenArchivedDocument === "function") {
    reopenArchivedDocument(h.doc_id);
  } else if (h.action === "page") {
    navigateTo(h.page);
  }
}
