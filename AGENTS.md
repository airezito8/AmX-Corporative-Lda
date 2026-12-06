# AGENTS.md — AmX Corporative Lda (Source Edition)

Este diretório é a **edição de código-fonte / desenvolvimento**. As pastas
`AmX Corporative Lda - Cliente` e `AmX Corporative Lda - Free` são distribuições
já compiladas; alterações aqui **não** chegam automaticamente a elas.

## Regras do projeto

- **Windows + Tkinter**, Python 3.11+.
- **Só biblioteca padrão** em runtime. Não adiciones dependências (`requests`,
  `Pillow`, `pandas`, etc.). PyInstaller só é usado para compilar.
- A edição **Free** (`VersionFree.py`) não pode exigir KeyAuth nem licença.
- Não coloques credenciais, tokens, JWT, webhooks ou dados de utilizadores no
  repositório. Os ficheiros de runtime estão no `.gitignore`.
- `Versionv3.py` é um monólito grande (~47 mil linhas). Faz alterações cirúrgicas;
  não reformates o ficheiro inteiro.
- Caminhos Windows: usa raw strings (`r"C:\..."`) para evitar `SyntaxWarning`.
- Mantém a suite de testes a passar. Estado atual: **278 passed**.

## Arranque rápido

```bat
run_free.bat     :: edição Free, sem licença
run_full.bat     :: edição Full (login / KeyAuth)
test.bat         :: pytest
build_all.bat    :: compila os dois executáveis em dist\
```

Ou diretamente:

```bat
python VersionFree.py
python Versionv3.py
python -m pytest -q
python -m PyInstaller --noconfirm AmXCorporativeLda.spec
python -m PyInstaller --noconfirm AmXFree.spec
```

## Mapa do código

| Ficheiro | Função |
| :--- | :--- |
| `Versionv3.py` | Aplicação principal: páginas, login, ferramentas, `EMBEDDED_SCRIPTS` |
| `VersionFree.py` | Entry point da edição Free (sessão local “Free”, sem KeyAuth) |
| `airtheme.py` | Temas `dark`, `darker`, `blue_dark`, `green_dark`, `glass`, `light` |
| `airpdf.py` | Geração de PDF só com stdlib |
| `airplugins.py` | Descoberta/execução de plugins em `plugins/*.py` |
| `airupdate.py` | Manifesto, comparação de versões e download com SHA-256 |
| `airsearch.py` | Ranking de pesquisa, paleta de comandos, favoritos e atalhos |
| `airbackup.py` | Backups ZIP e rotação de cópias automáticas |
| `airgames.py` | Categorias de jogos, fontes/APIs configuráveis, pesquisa e downloads |
| `airemulation.py` | Emuladores PlayStation, ROMs, BIOS e lançamento (secção Emulation) |
| `airsettings.py` | Definições de sistema: Big Picture, integrações, notificações, transferências, servidores e idioma |
| `airservers.py` | Conexões de servidor (Normal/SSH) e shell do terminal (auto/powershell/bash/cmd) |
| `airproviders.py` | Provedores de IA: gateway local OpenAI, custom providers, opencode config e conectados |
| `airlog.py` / `aircache.py` / `airetry.py` | Logging, cache em disco e retry |
| `tools_*.py` | Ferramentas testáveis fora do Tk |
| `generate_embedded.py` | Gera o literal de scripts embutidos a partir de uma pasta |
| `merged_scripts.py` | Artefacto gerado com os scripts; a app usa o literal em `Versionv3.py` |
| `painel_app.py` | Painel auxiliar/legado (não é o entry point atual) |
| `tests/` | Suite pytest offline |
| `plugins/` | Plugins do utilizador; exemplo incluído |
| `ui_config.json` | Configuração local de UI (tema, acento, sidebar) |

## Pontos de configuração

- **Versão da app**: `APP_VERSION` no topo de `Versionv3.py` (atualmente `2.3.8`).
- **Tema predefinido**: `get_default_ui_config()` em `Versionv3.py` e/ou
  `ui_config.json` (este diretório vem com `light`).
- **Cores/acento**: tema em `airtheme.py`; acento e fonte em `ui_config.json`.
- **Sidebar**: `sidebar_order`, `custom_categories`, `favorites` e `recent_pages` em `ui_config.json`.
- **Atalhos**: `shortcuts.command_palette` em `ui_config.json` (por defeito `Ctrl+K`).
- **Backup automático**: `app_config.auto_backup`; cópias em `backups/`, mantém as 10 mais recentes.
- **Emulação**: `emulation.json` guarda emulador, pasta de ROMs e BIOS por sistema (PS1-PS4).
- **VLC**: no exe não há python-vlc; usar sempre `find_vlc_exe()` + `open_in_vlc()`
  (PATH, Program Files, LocalAppData, registo) em vez de `shutil.which("vlc")`.
- **Sistema**: `app_config` em `ui_config.json` guarda `big_picture`, `integrations`,
  `notifications`, `transfer` e `language` (aba SISTEMA em Configurações).
- **APIs de jogos**: `games_sources.json` (`name`, `url` com `{query}`, `category`, `enabled`);
  formato em `games_sources.example.json`. Downloads e biblioteca em `games.json`.
- **Plugins**: cria `plugins/meu_plugin.py` com um dicionário `PLUGIN` e uma
  função `run(ctx)`. A app descobre-os ao abrir **Ferramentas**.
- **Atualizações**: URL do manifesto em **Administração → Aplicação**; formato em
  `update_manifest.example.json`.
- **Dados de runtime**: criados nesta pasta (`users.json`, `api_config.json`,
  `session_jwt.json`, etc.) e ignorados pelo Git.

## Antes de entregar alterações

1. `python -m pytest -q` — tem de continuar em 278 passed.
2. `python -W error::SyntaxWarning -m compileall -q .`
3. Se a alteração for para cliente, recompila **as duas** specs e copia os
   executáveis para as pastas `Cliente` e `Free`.
4. Confirma que a pasta Free continua sem KeyAuth e sem a categoria de teste
   categorias de teste temporárias.

## O que não fazer

- Não apagar `session_jwt.json`/`refresh_tokens.json` de pastas de clientes.
- Não copiar `api_config.json`, `ia_config.json`, `jwt_secret.key` nem
  `license_record.json` para o repositório ou para outra pasta.
- Não alterar o comportamento da edição Free para “reutilizar” o login Full.
- Não reintroduzir categorias ou ferramentas de teste na sidebar.
