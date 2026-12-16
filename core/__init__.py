"""
BIOLAB NEBULA 7.0 — Core Architecture Package (PDF Section 1.2, Pages 2–3)
Modules spécialisés :
- core.database        : Connexions SQLite WAL, lecture seule (?mode=ro) & migrations versionnées réversibles
- core.authentication  : Hachage PBKDF2, sessions 24h, cookies HttpOnly & révocation à distance
- core.permissions     : Matrice RBAC 4 rôles, filtrage IP LAN/127.0.0.1 & périmètre professeur
- core.backup          : Intégrité PRAGMA + SHA-256 + restauration sécurisée + archives lecture seule
- core.audit           : Journal d'audit filtrable & diagnostic technique du système
- core.spaces_services : Parcours scolaire élève, statistiques par matière/classe, clôtures financières & archives documentaires
- core.nebula_engine   : Notifications priorisées, recherche globale, contrôle pédagogique & fusion .biolab 3 étapes
"""
