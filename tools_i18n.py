"""tools_i18n.py — Suporte multi-idioma (PT, EN, ES, FR) para a aplicação AmX."""
from __future__ import annotations

SUPPORTED_LANGUAGES: dict[str, str] = {
    "pt": "Português",
    "en": "English",
    "es": "Español",
    "fr": "Français",
}

TRANSLATIONS: dict[str, dict[str, str]] = {
    "pt": {
        "dashboard": "Dashboard",
        "tools": "Ferramentas",
        "settings": "Configurações",
        "updates_title": "UPDATES DO PROGRAMA",
        "online_users": "utilizadores online",
        "online_session": "sessão ativa",
        "activity": "ATIVIDADE RECENTE",
        "features_title": "UPDATES & FEATURES",
        "big_picture": "BIG PICTURE",
        "integrations": "INTEGRAÇÕES",
        "notifications": "NOTIFICAÇÕES",
        "transfers": "FONTES DE TRANSFERÊNCIA",
        "language": "IDIOMA DA APLICAÇÃO",
        "server_title": "SERVIDOR",
        "pairing": "PAIRING",
        "marketplace": "MARKETPLACE",
        "providers": "PROVEDORES",
        "save_settings": "GUARDAR DEFINIÇÕES",
        "games": "Jogos",
        "emulation": "EMULATION",
    },
    "en": {
        "dashboard": "Dashboard",
        "tools": "Tools",
        "settings": "Settings",
        "updates_title": "PROGRAM UPDATES",
        "online_users": "users online",
        "online_session": "active session",
        "activity": "RECENT ACTIVITY",
        "features_title": "UPDATES & FEATURES",
        "big_picture": "BIG PICTURE",
        "integrations": "INTEGRATIONS",
        "notifications": "NOTIFICATIONS",
        "transfers": "TRANSFER SOURCES",
        "language": "APPLICATION LANGUAGE",
        "server_title": "SERVER",
        "pairing": "PAIRING",
        "marketplace": "MARKETPLACE",
        "providers": "PROVIDERS",
        "save_settings": "SAVE SETTINGS",
        "games": "Games",
        "emulation": "EMULATION",
    },
    "es": {
        "dashboard": "Panel",
        "tools": "Herramientas",
        "settings": "Configuración",
        "updates_title": "ACTUALIZACIONES DEL PROGRAMA",
        "online_users": "usuarios en línea",
        "online_session": "sesión activa",
        "activity": "ACTIVIDAD RECIENTE",
        "features_title": "ACTUALIZACIONES Y NOVEDADES",
        "big_picture": "BIG PICTURE",
        "integrations": "INTEGRACIONES",
        "notifications": "NOTIFICACIONES",
        "transfers": "FUENTES DE TRANSFERENCIA",
        "language": "IDIOMA DE LA APLICACIÓN",
        "server_title": "SERVIDOR",
        "pairing": "PAIRING",
        "marketplace": "MARKETPLACE",
        "providers": "PROVEEDORES",
        "save_settings": "GUARDAR AJUSTES",
        "games": "Juegos",
        "emulation": "EMULACIÓN",
    },
    "fr": {
        "dashboard": "Tableau de bord",
        "tools": "Outils",
        "settings": "Paramètres",
        "updates_title": "MISES À JOUR DU PROGRAMME",
        "online_users": "utilisateurs en ligne",
        "online_session": "session active",
        "activity": "ACTIVITÉ RÉCENTE",
        "features_title": "MISES À JOUR ET NOUVEAUTÉS",
        "big_picture": "BIG PICTURE",
        "integrations": "INTÉGRATIONS",
        "notifications": "NOTIFICATIONS",
        "transfers": "SOURCES DE TÉLÉCHARGEMENT",
        "language": "LANGUE DE L'APPLICATION",
        "server_title": "SERVEUR",
        "pairing": "PAIRING",
        "marketplace": "MARKETPLACE",
        "providers": "FOURNISSEURS",
        "save_settings": "ENREGISTRER LES PARAMÈTRES",
        "games": "Jeux",
        "emulation": "ÉMULATION",
    },
}


def get_text(lang: str, key: str) -> str:
    """Devolve o texto traduzido para o idioma indicado (fallback: pt)."""
    code = (lang or "pt").strip().lower()
    table = TRANSLATIONS.get(code, TRANSLATIONS["pt"])
    return table.get(key, TRANSLATIONS["pt"].get(key, key))


def translate(lang: str, key: str, fallback: str = "") -> str:
    """Traduz com fallback explícito (útil para textos montados na UI)."""
    code = (lang or "pt").strip().lower()
    table = TRANSLATIONS.get(code, TRANSLATIONS["pt"])
    if key in table:
        return table[key]
    if key in TRANSLATIONS["pt"]:
        return TRANSLATIONS["pt"][key]
    return fallback or key
