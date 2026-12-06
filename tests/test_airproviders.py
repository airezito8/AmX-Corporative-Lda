import airproviders


def test_defaults_and_normalization():
    cfg = airproviders.normalize({})
    assert cfg["gateway"] == airproviders.DEFAULT_GATEWAY
    assert cfg["custom"] == []
    assert cfg["api_key"] == ""
    assert cfg["opencode_config"] == ""
    assert airproviders.is_configured({}) is True


def test_invalid_values_are_coerced():
    cfg = airproviders.normalize({
        "gateway": "   ",
        "custom": [
            {"name": "  ", "base_url": " https://api.exemplo/v1 ", "model": " gpt ", "api_key": 7},
            {"base_url": ""},
            "lixo",
        ],
    })
    assert cfg["gateway"] == airproviders.DEFAULT_GATEWAY
    assert cfg["custom"] == [
        {"name": "https://api.exemplo/v1", "base_url": "https://api.exemplo/v1", "model": "gpt", "api_key": "7"}
    ]


def test_add_remove_and_connected():
    cfg = airproviders.add_provider({}, "Groq", "https://api.groq.com/openai/v1", "llama")
    assert airproviders.providers(cfg)[0]["name"] == "Groq"
    cfg = airproviders.add_provider(cfg, "Local", "http://localhost:8080/v1")
    names = [p["name"] for p in airproviders.connected(cfg)]
    assert names == ["Gateway local", "Groq", "Local"]
    assert airproviders.connected(cfg)[0]["base_url"] == airproviders.DEFAULT_GATEWAY
    cfg = airproviders.remove_provider(cfg, 0)
    assert [p["name"] for p in airproviders.providers(cfg)] == ["Local"]
    assert airproviders.remove_provider(cfg, 9)["custom"] == cfg["custom"]


def test_opencode_config_paths():
    path = airproviders.default_opencode_config()
    assert path.endswith("opencode.json")
    assert "opencode" in path
