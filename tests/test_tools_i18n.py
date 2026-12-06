from tools_i18n import SUPPORTED_LANGUAGES, get_text


def test_supported_languages_and_translations():
    assert "pt" in SUPPORTED_LANGUAGES
    assert "en" in SUPPORTED_LANGUAGES
    assert "es" in SUPPORTED_LANGUAGES
    assert "fr" in SUPPORTED_LANGUAGES

    assert get_text("en", "settings") == "Settings"
    assert get_text("pt", "settings") == "Configurações"
    assert get_text("es", "tools") == "Herramientas"
    assert get_text("fr", "online_users") == "utilisateurs en ligne"
    assert get_text("xx", "settings") == "Configurações"
