<div align="center">

<img src="amx_logo.png" alt="AmX Corporative Lda" width="420">

# ⚡ AmX Corporative Lda — Source Edition

**Código-fonte completo · Python 3.11+ · stdlib · Tkinter**

</div>

---

## 📖 O que é esta pasta

Esta é a **edição de código-fonte / desenvolvimento** da AmX Corporative Lda.
Contém a aplicação completa, os testes, as specs de compilação e a configuração
necessária para continuar o desenvolvimento.

As pastas **Cliente** e **Free** no Desktop são distribuições já compiladas.
Alterações feitas aqui só aparecem nelas depois de recompilar e copiar os `.exe`.

---

## 🚀 Arranque rápido

Requisitos: **Windows 10/11 x64** e **Python 3.11+** (Tkinter incluído no
instalador oficial do Python). Não é necessário `pip install` para executar.

```bat
run_free.bat     :: abre a edição Free, sem licença
run_full.bat     :: abre a edição Full (login / KeyAuth)
test.bat         :: corre a suite pytest
build_all.bat    :: compila os dois executáveis para dist\
```

Ou pela linha de comandos:

```bat
python VersionFree.py
python Versionv3.py
python -m pytest -q
```

## 🧪 Testes

```bat
python -m pytest -q
```

A suite corre offline e cobre temas, PDF, plugins, atualizações, cache, retry,
logging, JWT, schemas e as ferramentas. Estado atual: **287 passed, 3 skipped**.

Verificação extra de sintaxe:

```bat
python -W error::SyntaxWarning -m compileall -q .
```

## 📦 Compilar

```bat
python -m PyInstaller --noconfirm AmXCorporativeLda.spec
python -m PyInstaller --noconfirm AmXFree.spec
```

Os executáveis ficam em `dist\`:

- `dist\AmXCorporativeLda.exe` — edição Full;
- `dist\AmXFree.exe` — edição Free.

> A consola fica visível de propósito (`console=True`) para facilitar o debug.
> O PyInstaller é a única ferramenta externa necessária e só para compilar.

## 🗂 Estrutura

```text
AmX Corporative Lda - Source/
├── Versionv3.py              # aplicação principal (Full)
├── VersionFree.py            # entry point Free, sem KeyAuth
├── airtheme.py               # temas dark / glass / light (e variantes)
├── airpdf.py                 # relatórios PDF só com stdlib
├── airplugins.py             # API de plugins
├── airupdate.py              # verificador de atualizações + SHA-256
├── airsearch.py              # pesquisa global, paleta Ctrl+K, favoritos e atalhos
├── airbackup.py              # backups ZIP com rotação
├── airgames.py               # categorias de jogos, APIs, pesquisa e downloads
├── airemulation.py           # emuladores PlayStation, ROMs, BIOS
├── airsettings.py            # Big Picture, integrações, notificações, transferências, servidores e idioma
├── airservers.py            # conexões de servidor e shell do terminal
├── airproviders.py          # gateway local OpenAI, custom providers e opencode
├── airlog.py · aircache.py · airetry.py
├── tools_dns_lookup.py · tools_password_strength.py · tools_user_agent.py
├── generate_embedded.py      # gerador de scripts embutidos
├── merged_scripts.py         # artefacto gerado (a app usa o literal em Versionv3.py)
├── painel_app.py             # painel auxiliar/legado
├── amx.ico · amx_logo.png
├── AmXCorporativeLda.spec · AmXFree.spec
├── plugins/                  # plugins do utilizador + exemplo
├── tests/                    # suite pytest offline
├── iptv.json · radio.json    # dados de exemplo
├── *.schema                  # schemas JSON
├── ui_config.json            # configuração local de UI (light)
├── update_manifest.example.json
├── AGENTS.md                 # instruções para agentes / manutenção
└── run_*.bat · build_all.bat · test.bat
```

## ⚙️ Configuração

- **Versão**: `APP_VERSION` em `Versionv3.py`.
- **Tema/acento/sidebar**: `ui_config.json`; a app também permite alterar em
  **Administração → Aparência**.
- **Pesquisa/atalhos**: `Ctrl+K` abre a paleta; favoritos e recentes ficam em `ui_config.json`.
- **Jogos**: categorias na página **Jogos**; as APIs configuram-se em
  `games_sources.json` (formato em `games_sources.example.json`).
- **Plugins**: coloca `plugins/meu_plugin.py` com `PLUGIN` e `run(ctx)`.
- **Atualizações**: configura o URL do manifesto em **Administração → Aplicação**.
  O formato está em `update_manifest.example.json`.

Os ficheiros de runtime (`users.json`, `api_config.json`, `session_jwt.json`,
`refresh_tokens.json`, etc.) são criados nesta pasta e **não** devem ser
versionados. Vê o `.gitignore`.

## 🔐 Segurança

Nunca copies para aqui credenciais, chaves JWT, webhooks ou dados de clientes.
O `jwt_secret.key` é gerado localmente e não deve ser partilhado. Usa a aplicação
apenas em sistemas próprios ou com autorização explícita.

## ⚖️ Licença

Distribuído sob a licença em [`LICENSE`](LICENSE).
