// ==========================================================================
// BIOLAB NEBULA — PARAMÈTRES · COUCHE RESPONSIVE ET ACCESSIBLE
// Le rendu métier existant est conservé ; seuls la présentation et les attributs
// d'accessibilité sont enrichis après son exécution.
// ==========================================================================

const SETTINGS_TAB_IDS = ["timbre", "comptes", "passage", "sauvegarde", "securite", "diagnostic", "mise_en_service", "edition", "apropos"];
const SETTINGS_TAB_LABELS = ["Timbre & logo", "Comptes", "Clôture annuelle", "Sauvegardes", "Sécurité & sessions", "Audit technique", "Mise en service", "Édition sécurisée", "À propos"];
const SETTINGS_TAB_ICONS = ["🏛️", "👥", "🎓", "💾", "🛡️", "🔬", "🚀", "🔐", "ℹ️"];

function centerActiveSettingsTab() {
  const tabs = document.querySelector(".settings-tabs");
  const active = tabs?.querySelector(".settings-tab.active");
  if (!tabs || !active || tabs.scrollWidth <= tabs.clientWidth) return;
  tabs.scrollTo({
    left: Math.max(0, active.offsetLeft - (tabs.clientWidth - active.offsetWidth) / 2),
    behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth",
  });
}

function handleSettingsTabKeydown(ev) {
  const keys = ["ArrowLeft", "ArrowRight", "Home", "End"];
  if (!keys.includes(ev.key)) return;
  const tabs = [...ev.currentTarget.querySelectorAll(".settings-tab")];
  if (!tabs.length) return;
  const current = Math.max(0, tabs.indexOf(document.activeElement));
  let next = current;
  if (ev.key === "ArrowLeft") next = (current - 1 + tabs.length) % tabs.length;
  if (ev.key === "ArrowRight") next = (current + 1) % tabs.length;
  if (ev.key === "Home") next = 0;
  if (ev.key === "End") next = tabs.length - 1;
  ev.preventDefault();
  window._settingsFocusTabId = tabs[next].id;
  tabs[next].click();
}

function finishSettingsRender() {
  const focusTabId = window._settingsFocusTabId || "";
  window._settingsFocusTabId = "";
  requestAnimationFrame(() => {
    centerActiveSettingsTab();
    if (focusTabId) document.getElementById(focusTabId)?.focus({ preventScroll: true });
  });
}

function enhanceSettingsContent(inner, tab) {
  if (!inner) return;
  inner.classList.add("settings-inner");
  inner.dataset.settingsTab = tab;
  inner.classList.remove(...SETTINGS_TAB_IDS.map((id) => `settings-tab-${id}`));
  inner.classList.add(`settings-tab-${tab}`);
  inner.setAttribute("role", "tabpanel");
  inner.setAttribute("aria-labelledby", `settings-tab-${tab}`);

  inner.querySelectorAll(".form-grid").forEach((form) => {
    form.classList.add("settings-form-grid");
    form.querySelectorAll(".form-group").forEach((group) => {
      const label = group.querySelector("label");
      const control = group.querySelector("input[id], select[id], textarea[id]");
      if (label && control && !label.htmlFor) label.htmlFor = control.id;
    });
  });
  inner.querySelectorAll(".rule-banner").forEach((banner) => banner.classList.add("settings-rule-banner"));
  inner.querySelectorAll(".card").forEach((card) => card.classList.add("settings-subcard"));
  inner.querySelectorAll("table.data-table").forEach((table) => {
    table.classList.add("settings-table");
    const wrap = table.closest(".table-wrap");
    wrap?.classList.add("settings-table-wrap");
    if (table.querySelector(".pp-coef")) table.classList.add("settings-coef-matrix");
    const headers = [...table.querySelectorAll("thead th")].map((th) => th.textContent.trim());
    table.querySelectorAll("tbody tr").forEach((row) => {
      [...row.children].forEach((cell, index) => {
        if (!cell.hasAttribute("colspan")) cell.dataset.label = headers[index] || `Champ ${index + 1}`;
      });
    });
  });

  const logo = document.getElementById("prm-logo-preview-box");
  logo?.closest(".form-group")?.classList.add("settings-logo-panel");
  logo?.parentElement?.classList.add("settings-logo-layout");

  if (tab === "timbre") inner.querySelector(".form-grid")?.classList.add("settings-timbre-form");
  if (tab === "comptes") {
    inner.querySelector(".form-grid")?.classList.add("settings-account-create");
    inner.querySelector("table.data-table")?.classList.add("settings-accounts-table");
  }
  if (tab === "passage") {
    inner.querySelectorAll('div[style*="grid-template-columns:repeat(auto-fit"]').forEach((grid) => {
      grid.classList.add("settings-steps-grid");
      [...grid.children].forEach((step) => step.classList.add("settings-step-card"));
    });
  }
  if (tab === "sauvegarde") {
    const actions = [...inner.children].find((el) => el.tagName === "DIV" && el.style.display === "flex");
    actions?.classList.add("settings-backup-actions");
  }
  if (tab === "diagnostic") inner.querySelector(".grid-equal")?.classList.add("settings-diagnostic-grid");
  if (tab === "securite") inner.querySelector(".grid-equal")?.classList.add("settings-security-grid");
}

function enhanceSettingsPage(view) {
  const outer = view.querySelector(":scope > .card");
  const tabs = outer?.querySelector(".subtabs");
  const inner = document.getElementById("param-inner-body");
  if (!outer || !tabs || !inner) return;
  const tab = SETTINGS_TAB_IDS.includes(STATE.paramSubtab) ? STATE.paramSubtab : "timbre";
  const workspace = document.createElement("div");
  workspace.className = "settings-workspace";
  view.insertBefore(workspace, outer);
  workspace.appendChild(outer);
  outer.classList.add("settings-workspace-card");

  const status = document.createElement("div");
  status.className = "settings-status-strip";
  status.innerHTML = `
    <div><span>Profil actif</span><strong>Directeur</strong></div>
    <div><span>Année scolaire</span><strong>${esc(STATE.parametres?.annee_scolaire || "2026-2027")}</strong></div>
    <div><span>Trimestre actif</span><strong>Trimestre ${esc(STATE.parametres?.trimestre_actif || "1")}</strong></div>
    <div><span>Stockage</span><strong>Local · hors ligne</strong></div>`;
  workspace.insertBefore(status, outer);

  tabs.classList.add("settings-tabs");
  tabs.setAttribute("role", "tablist");
  tabs.setAttribute("aria-label", "Administration et paramètres");
  tabs.setAttribute("onkeydown", "handleSettingsTabKeydown(event)");
  [...tabs.children].forEach((oldTab, index) => {
    const id = SETTINGS_TAB_IDS[index];
    if (!id) return;
    const button = document.createElement("button");
    button.type = "button";
    button.className = `subtab settings-tab ${tab === id ? "active" : ""}`;
    button.id = `settings-tab-${id}`;
    button.dataset.tab = id;
    button.setAttribute("role", "tab");
    button.setAttribute("aria-selected", String(tab === id));
    button.setAttribute("aria-controls", "param-inner-body");
    button.setAttribute("aria-label", SETTINGS_TAB_LABELS[index]);
    button.tabIndex = tab === id ? 0 : -1;
    const onclick = oldTab.getAttribute("onclick");
    if (onclick) button.setAttribute("onclick", onclick);
    button.innerHTML = `<span class="settings-tab-number">${String(index + 1).padStart(2, "0")}</span><span class="settings-tab-icon" aria-hidden="true">${SETTINGS_TAB_ICONS[index]}</span><span>${esc(SETTINGS_TAB_LABELS[index])}</span>`;
    oldTab.replaceWith(button);
  });
  enhanceSettingsContent(inner, tab);
  finishSettingsRender();
}

(function wrapExistingSettingsRenderer() {
  const original = window.renderParametres;
  if (typeof original !== "function") return;
  window.renderParametres = async function renderAccessibleNebulaSettings(view) {
    await original(view);
    enhanceSettingsPage(view);
  };

  // Les libellés mémorisés et le bouton de sauvegarde chiffrée sont injectés
  // dynamiquement par les modules historiques : leur contenu reçoit les mêmes styles.
  const view = document.getElementById("app-view");
  if (!view) return;
  let scheduled = false;
  const observer = new MutationObserver(() => {
    if (scheduled) return;
    scheduled = true;
    requestAnimationFrame(() => {
      scheduled = false;
      const inner = document.getElementById("param-inner-body");
      if (inner && STATE.page === "parametres") enhanceSettingsContent(inner, STATE.paramSubtab || "timbre");
    });
  });
  observer.observe(view, { childList: true, subtree: true });
})();
