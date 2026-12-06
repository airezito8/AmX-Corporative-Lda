import pytest

from tools_console_ftp import (
    CONSOLE_PRESETS,
    DEFAULT_PORT,
    check_console_connection,
    download_from_console,
    upload_to_console,
)


def test_console_presets_and_validation():
    assert "PS4 (GoldHEN FTP)" in CONSOLE_PRESETS
    assert "PS5 (FTP Payload)" in CONSOLE_PRESETS
    assert CONSOLE_PRESETS["PS4 (GoldHEN FTP)"]["port"] == 2121
    assert DEFAULT_PORT == 2121

    with pytest.raises(ValueError):
        check_console_connection("")
    with pytest.raises(ValueError):
        check_console_connection("192.168.1.10", port=70000)


def test_transfer_validation_without_network():
    with pytest.raises(ValueError):
        upload_to_console("192.168.1.10", local_path="")
    with pytest.raises(ValueError):
        upload_to_console("192.168.1.10", local_path="/caminho/que/nao/existe.bin")
    with pytest.raises(ValueError):
        download_from_console("192.168.1.10", remote_path="")
