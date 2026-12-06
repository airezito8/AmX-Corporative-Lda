"""AmX Corporative Lda — Free Edition.

Entry point sem KeyAuth: login local (amx_free_auth) e abre o painel.
Os dados (users.json, casos.json, etc.) ficam na pasta do executável.
"""
from __future__ import annotations

import Versionv3 as V

V.EDITION = "free"


def main():
    from amx_free_auth import launch_free_auth

    def _entrar_free(display, tok, ref):
        try:
            V.update_user_login(display)
        except Exception:
            pass
        app = V.MainApp(display, jwt_token=tok, refresh_token=ref)
        app.title("AmX Corporative Lda — Free Edition [Free]")
        app.mainloop()

    def _abrir_vip_keyauth():
        V.LoginWindow().mainloop()

    launch_free_auth(_entrar_free, on_vip_login=_abrir_vip_keyauth)


if __name__ == "__main__":
    main()