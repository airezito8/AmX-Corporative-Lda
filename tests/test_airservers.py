import airservers


def test_defaults_and_normalization():
    cfg = airservers.normalize({})
    assert cfg["mode"] == "normal"
    assert cfg["shell"] == "auto"
    assert cfg["servers"] == []
    assert cfg["active"] == 0
    assert set(airservers.SHELLS) == {"auto", "powershell", "bash", "cmd"}
    assert set(airservers.MODES) == {"normal", "ssh"}


def test_invalid_values_are_coerced():
    cfg = airservers.normalize({
        "mode": "ftp",
        "shell": "zsh",
        "active": 9,
        "servers": [
            {"name": "  ", "host": " 10.0.0.5 ", "port": "abc", "shell": "BASH"},
            {"host": ""},
            "lixo",
        ],
    })
    assert cfg["mode"] == "normal"
    assert cfg["shell"] == "auto"
    assert cfg["active"] == 0
    assert cfg["servers"] == [
        {"name": "10.0.0.5", "host": "10.0.0.5", "port": 22, "user": "", "shell": "bash"}
    ]


def test_add_and_remove_server():
    cfg = airservers.add_server({}, "VPS", "192.168.1.10", 2222, "root", "powershell")
    assert cfg["active"] == 0
    assert cfg["servers"][0] == {
        "name": "VPS", "host": "192.168.1.10", "port": 2222, "user": "root", "shell": "powershell",
    }
    cfg = airservers.add_server(cfg, "Local", "127.0.0.1")
    assert len(cfg["servers"]) == 2
    assert cfg["active"] == 1
    assert airservers.active_server(cfg)["name"] == "Local"
    cfg = airservers.remove_server(cfg, 0)
    assert [s["name"] for s in cfg["servers"]] == ["Local"]
    assert cfg["active"] == 0
    assert airservers.remove_server(cfg, 5)["servers"] == cfg["servers"]
    assert airservers.active_server({}) is None


def test_shell_resolution_and_argv():
    assert airservers.resolve_shell("powershell", "posix") == "powershell"
    assert airservers.resolve_shell("cmd", "posix") == "cmd"
    assert airservers.resolve_shell("bash", "nt") == "bash"
    assert airservers.resolve_shell("auto", "nt") == "powershell"
    assert airservers.resolve_shell("auto", "posix") == "bash"
    assert airservers.resolve_shell("desconhecido", "posix") == "bash"
    assert airservers.shell_argv("cmd", "dir", "nt") == ["cmd.exe", "/c", "dir"]
    assert airservers.shell_argv("auto", "ls", "nt")[0] == "powershell.exe"
    assert airservers.shell_argv("bash", "ls", "nt") == ["bash", "-lc", "ls"]
