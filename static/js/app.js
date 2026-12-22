// ==========================================================================
// BIOLAB NEBULA 7.0 — REGISTRE MODULAIRE PRINCIPAL (static/js/app.js)
// Conforme à l'architecture cible Section 1.2 (Pages 2–3 du cahier des charges) :
// Coordonne les 9 modules front-end spécialisés autour du noyau applicatif.
// ==========================================================================

window.BIOLAB_NEBULA_ARCHITECTURE = {
  version: "7.0-NEBULA-FINAL",
  designSystem: "BIOLAB NEBULA – Design System 7.0",
  coreBackendModules: [
    "core/database.py",
    "core/authentication.py",
    "core/permissions.py",
    "core/backup.py",
    "core/audit.py",
    "core/spaces_services.py",
    "core/nebula_engine.py",
  ],
  frontendModules: [
    "js/app.js",
    "js/navigation.js",
    "js/dashboard.js",
    "js/dashboard_ui.js",
    "js/students.js",
    "js/students_ui.js",
    "js/classes.js",
    "js/pedagogy.js",
    "js/finance.js",
    "js/finance_ui.js",
    "js/documents.js",
    "js/documents_ui.js",
    "js/synchronization.js",
    "js/sync_ui.js",
    "js/listes_ui.js",
    "js/notifications.js",
    "js/system_admin.js",
    "js/settings_ui.js",
    "js/cahier_textes_ui.js",
    "js/rattrapage_ui.js",
    "js/qr_pairing_ui.js",
    "js/training_mode_ui.js",
  ],
};
