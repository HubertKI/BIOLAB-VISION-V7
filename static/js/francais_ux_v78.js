// ==========================================================================
// BIOLAB_VISION v7.8 — Confort de saisie & messages 100 % en français
// 1. Bouton 👁 « Afficher / Masquer le mot de passe » sur TOUS les champs mot de passe
//    (connexion, code professeur, premier lancement, changement de mot de passe, comptes, clé USB…)
// 2. Messages d'erreur toujours en français : erreurs réseau du navigateur (« Failed to fetch »…),
//    réponses illisibles, erreurs techniques JavaScript.
// Module additif chargé en dernier : il complète fetch, Response.json et showToast sans les remplacer.
// ==========================================================================
(function () {
  "use strict";

  // ------------------------------------------------------------------
  // 2. TRADUCTION DES MESSAGES D'ERREUR
  // ------------------------------------------------------------------
  const MSG_RESEAU = "Connexion au logiciel impossible : le serveur BIOLAB_VISION ne répond pas. "
    + "Vérifiez que le logiciel est bien lancé sur ce PC (ou sur le poste central), puis réessayez. "
    + "Si le problème continue, fermez et relancez BIOLAB_VISION.";
  const MSG_ILLISIBLE = "Réponse illisible du serveur. Rechargez la page (touche F5) puis réessayez.";
  const MSG_TECHNIQUE = "Une erreur inattendue s'est produite dans l'affichage. Rechargez la page (touche F5) ; "
    + "vos données enregistrées ne sont pas perdues.";

  const REGLES = [
    [/failed to fetch|networkerror when attempting to fetch|load failed|network ?error|err_connection_refused|err_internet_disconnected|net::err|the network connection was lost|fetch failed/i, MSG_RESEAU],
    [/the (user|operation) (aborted|was aborted)|signal is aborted|aborterror/i, "Opération interrompue avant la fin. Réessayez."],
    [/timed? ?out|timeout/i, "Délai d'attente dépassé : le serveur met trop de temps à répondre. Réessayez."],
    [/unexpected token|unexpected end of (json|input)|is not valid json|json\.parse|json parse error|syntaxerror/i, MSG_ILLISIBLE],
    [/quota ?exceeded|exceeded the quota/i, "Mémoire du navigateur pleine : videz les brouillons anciens puis réessayez."],
    [/internal server error/i, "Erreur interne du serveur : l'opération n'a pas été enregistrée. Réessayez."],
    [/^not found$|^http 404/i, "Élément ou page introuvable."],
    [/^forbidden$|^http 403/i, "Accès refusé pour votre profil."],
    [/^unauthorized$|^http 401/i, "Veuillez vous connecter."],
    [/cannot read propert|cannot set propert|undefined is not|null is not|is not a function|is not defined|is not iterable|is not an object|maximum call stack|cannot access .* before initialization|assignment to constant|invalid array length/i, MSG_TECHNIQUE],
    [/permission denied|notallowederror/i, "Autorisation refusée par Windows ou par le navigateur."],
    [/notreadableerror|could not start video source/i, "La caméra est déjà utilisée par un autre programme."],
    [/notfounderror|requested device not found/i, "Aucune caméra détectée sur ce PC."],
    [/^erreur serveur$/i, "Le serveur a refusé l'opération. Réessayez."],
  ];
  const MOTS_ANGLAIS = /\b(the|failed|error|cannot|invalid|unexpected|undefined|null|function|request|response|server|network|denied|not found|unknown)\b/i;
  const MOTS_FRANCAIS = /[éèêàùçôîÉÈÀ]|\b(le|la|les|de|du|des|une|est|pas|erreur|veuillez|impossible|introuvable|refus|chargement)\b/i;

  function frMessage(msg) {
    const s = String(msg == null ? "" : (msg && msg.message) || msg).trim();
    if (!s) return "Une erreur s'est produite.";
    for (const [rx, fr] of REGLES) if (rx.test(s)) return fr;
    if (MOTS_ANGLAIS.test(s) && !MOTS_FRANCAIS.test(s)) return "Une erreur s'est produite : l'opération n'a pas abouti. Réessayez.";
    return s;
  }
  window.frMessage = frMessage;

  // fetch : une coupure réseau devient un message français (api(), connexion, téléchargements…)
  const prevFetch = window.fetch.bind(window);
  window.fetch = async function (input, init) {
    try {
      return await prevFetch(input, init);
    } catch (err) {
      if (err && err.name === "AbortError") throw err;
      const e = new Error(MSG_RESEAU);
      e.name = "ErreurReseau";
      e.cause = err;
      throw e;
    }
  };

  // Response.json : une réponse non JSON (page d'erreur, coupure) devient un message français
  const prevJson = Response.prototype.json;
  Response.prototype.json = async function () {
    try {
      return await prevJson.call(this);
    } catch (err) {
      if (err && err.name === "ErreurReseau") throw err;
      const e = new Error(this.ok ? MSG_ILLISIBLE : `Le serveur a répondu par une erreur (code ${this.status}). Réessayez ; si le problème continue, relancez le logiciel.`);
      e.cause = err;
      throw e;
    }
  };

  // showToast : dernier filet de sécurité pour toutes les notifications
  const prevToast = window.showToast;
  if (typeof prevToast === "function") {
    window.showToast = function (msg, isError = false) {
      return prevToast.call(this, isError ? frMessage(msg) : msg, isError);
    };
  }

  // Zones de message d'erreur affichées dans la page (connexion, chargement d'écran, formulaires)
  const ERR_RX = /failed to fetch|networkerror|load failed|unexpected token|is not valid json|cannot read propert|cannot set propert|is not a function|is not defined|is not iterable|internal server error|signal is aborted|the user aborted/i;
  function fixTextNode(node) {
    const t = node.nodeValue;
    if (!t || t.length > 600 || !ERR_RX.test(t)) return;
    // On garde un éventuel préfixe français (« Erreur de chargement : … »)
    const m = /^(.*?:\s*)(.+)$/s.exec(t);
    if (m && MOTS_FRANCAIS.test(m[1]) && ERR_RX.test(m[2])) node.nodeValue = m[1] + frMessage(m[2]);
    else node.nodeValue = frMessage(t);
  }
  function scanErrors(root) {
    if (!root) return;
    if (root.nodeType === 3) { fixTextNode(root); return; }
    if (root.nodeType !== 1 || /^(SCRIPT|STYLE|TEXTAREA|INPUT)$/.test(root.tagName)) return;
    const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    let n;
    while ((n = w.nextNode())) fixTextNode(n);
  }

  // ------------------------------------------------------------------
  // 1. BOUTON « AFFICHER / MASQUER LE MOT DE PASSE »
  // ------------------------------------------------------------------
  const st = document.createElement("style");
  st.textContent = `
    .pw-wrap{position:relative;display:block;}
    .pw-wrap > input{padding-right:44px !important;width:100%;box-sizing:border-box;}
    .pw-toggle{position:absolute;top:50%;right:6px;transform:translateY(-50%);width:34px;height:30px;display:inline-flex;
      align-items:center;justify-content:center;border:0;border-radius:8px;background:transparent;color:#9FB2D4;cursor:pointer;padding:0;z-index:2;}
    .pw-toggle:hover{background:rgba(34,211,238,0.14);color:#22D3EE;}
    .pw-toggle:focus-visible{outline:2px solid #22D3EE;outline-offset:1px;}
    .pw-toggle.on{color:#22D3EE;}
    .pw-toggle svg{width:20px;height:20px;pointer-events:none;}
    body.light-tables .pw-toggle, .modal-panel.light .pw-toggle{color:#475569;}
    input::-ms-reveal, input::-ms-clear{display:none;}  /* œil natif d'Edge / WebView2 : remplacé par le nôtre */
  `;
  document.head.appendChild(st);

  const EYE = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/></svg>';
  const EYE_OFF = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M17.9 17.9A10.4 10.4 0 0 1 12 19c-6.4 0-10-7-10-7a18.5 18.5 0 0 1 5.1-5.9M9.9 5.2A9.6 9.6 0 0 1 12 5c6.4 0 10 7 10 7a18.6 18.6 0 0 1-2.2 3.2"/><path d="M14.1 14.1a3 3 0 1 1-4.2-4.2"/><line x1="2" y1="2" x2="22" y2="22"/></svg>';
  const AUTO_MASQUE_MS = 30000; // sécurité : le mot de passe se remasque seul au bout de 30 s

  function setVisible(inp, btn, visible) {
    inp.type = visible ? "text" : "password";
    btn.innerHTML = visible ? EYE_OFF : EYE;
    btn.classList.toggle("on", visible);
    const lbl = visible ? "Masquer le mot de passe" : "Afficher le mot de passe";
    btn.title = lbl;
    btn.setAttribute("aria-label", lbl);
    btn.setAttribute("aria-pressed", visible ? "true" : "false");
    clearTimeout(inp._pwTimer);
    if (visible) inp._pwTimer = setTimeout(() => setVisible(inp, btn, false), AUTO_MASQUE_MS);
  }

  function enhancePassword(inp) {
    if (!(inp instanceof HTMLInputElement) || inp.dataset.pwToggle === "1" || inp.type !== "password") return;
    if (!inp.parentNode) return;
    inp.dataset.pwToggle = "1";
    const wrap = document.createElement("span");
    wrap.className = "pw-wrap";
    // Conserver la largeur ou la marge définies directement sur le champ
    if (inp.style.width && inp.style.width !== "100%") { wrap.style.width = inp.style.width; inp.style.width = "100%"; }
    if (inp.style.marginTop) { wrap.style.marginTop = inp.style.marginTop; inp.style.marginTop = "0"; }
    if (inp.style.marginBottom) { wrap.style.marginBottom = inp.style.marginBottom; inp.style.marginBottom = "0"; }
    inp.parentNode.insertBefore(wrap, inp);
    wrap.appendChild(inp);
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "pw-toggle no-print";
    btn.tabIndex = 0;
    wrap.appendChild(btn);
    setVisible(inp, btn, false);
    // mousedown : garder le curseur dans le champ pendant le clic
    btn.addEventListener("mousedown", (ev) => ev.preventDefault());
    btn.addEventListener("click", (ev) => {
      ev.preventDefault();
      ev.stopPropagation();
      const pos = inp.selectionStart;
      setVisible(inp, btn, inp.type === "password");
      inp.focus();
      try { if (pos != null) inp.setSelectionRange(pos, pos); } catch (_) {}
    });
    // Le champ est vidé (déconnexion, nouveau formulaire) : on remasque
    inp.addEventListener("input", () => { if (!inp.value && inp.type === "text") setVisible(inp, btn, false); });
    inp._pwHide = () => setVisible(inp, btn, false);
  }

  function scanPasswords(root) {
    if (!root || root.nodeType !== 1) return;
    if (root.matches && root.matches('input[type="password"]')) enhancePassword(root);
    root.querySelectorAll && root.querySelectorAll('input[type="password"]').forEach(enhancePassword);
  }

  // Remasquer tout quand on quitte la fenêtre ou qu'on se connecte
  function hideAll() {
    document.querySelectorAll('input[data-pw-toggle="1"]').forEach((i) => i._pwHide && i._pwHide());
  }
  window.addEventListener("blur", hideAll);
  document.addEventListener("visibilitychange", () => { if (document.hidden) hideAll(); });
  if (typeof window.submitLogin === "function") {
    const prevLogin = window.submitLogin;
    window.submitLogin = async function () {
      try { return await prevLogin.apply(this, arguments); } finally { hideAll(); }
    };
  }

  // ------------------------------------------------------------------
  // Surveillance de la page (formulaires et fenêtres créés à la volée)
  // ------------------------------------------------------------------
  function start() {
    scanPasswords(document.body);
    scanErrors(document.body);
    new MutationObserver((muts) => {
      for (const m of muts) {
        if (m.type === "characterData") { fixTextNode(m.target); continue; }
        m.addedNodes.forEach((n) => { scanPasswords(n); scanErrors(n); });
        if (m.type === "childList" && m.target && m.target.nodeType === 1 && m.addedNodes.length && m.target.childNodes.length < 4) scanErrors(m.target);
      }
    }).observe(document.body, { childList: true, subtree: true, characterData: true });
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
  else start();
})();
