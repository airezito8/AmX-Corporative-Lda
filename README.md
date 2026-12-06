<div align="center">

# ⚡ OSINIT // AIRES

**Suite modular de OSINT, investigação e ferramentas — 100% Python · stdlib · interface Tkinter dark/cyan**

[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Tkinter](https://img.shields.io/badge/GUI-Tkinter-00E5FF?style=for-the-badge)](https://docs.python.org/3/library/tkinter.html)
[![Zero Deps](https://img.shields.io/badge/dependencies-stdlib%20only-00FF88?style=for-the-badge)](#-requisitos)
[![Platform](https://img.shields.io/badge/platform-Windows%20x64-0078D6?style=for-the-badge&logo=windows&logoColor=white)](#-instalação)
[![Build](https://img.shields.io/badge/build-PyInstaller-FFB700?style=for-the-badge)](https://pyinstaller.org/)

</div>

---

## 📖 Sobre

**OSINIT // AIRES** é uma aplicação desktop modular para investigação OSINT, gestão de casos e um conjunto alargado de utilitários técnicos — tudo dentro de uma única app, sem dependências externas além da biblioteca padrão do Python.

Interface em **Tkinter** com tema *dark cyan*, login local com JWT, notificações por webhook, e um sistema de ferramentas extensível.

> ⚠️ **Uso responsável:** todo o software é fornecido para fins **educacionais, de pesquisa e ambientes controlados / servidores próprios**. Não utilizes em sistemas ou servidores de terceiros sem autorização.

---

## ✨ Módulos

| Módulo | O que faz |
| :--- | :--- |
| 👤 **Usuário** | Perfil, credenciais, sessão e definições da conta |
| ✦ **Rede Aires** | Feed social interno — posts, mensagens, follows, voz |
| 🔎 **Investigação** | Dashboard, buscas, casos, clientes, OSINT, veículos, câmaras, aviões, barcos e drones |
| 🤖 **IA** | Chat multi-provider com histórico de threads e contexto |
| 📺 **IPTV** | Lista de canais e player (schema em `iptv.json`) |
| 📻 **Radio** | Estações configuráveis (`radio.json`) |
| 🎵 **Music** | Biblioteca e reprodução local |
| 🎮 **Cheats** | Jogos, Lua Executor, Debug Local, Injector Lab e **Dumper** |
| 🖼️ **Imagens** | Processamento, metadados e utilitários de imagem |
| 🎭 **Sp00fer** | HWID / MAC / serial / SMBIOS (ambiente controlado) |
| 🌐 **Navegadores** | Browser interno com suporte a proxy/Tor |
| 🧰 **Ferramentas** | 38+ ferramentas (OSINT, forense, rede, utilitários) + **282 scripts embutidos** |
| 🛡 **Administração** | Gestão de utilizadores, UI config, webhooks e logs |
| 💀 **Hacker** | Payloads, recon e utilitários ofensivos (laboratório) |

---

## 🛠 Ferramentas em destaque

<table>
<tr><td width="50%" valign="top">

**🔍 OSINT & Recon**
- WHOIS / headers analyzer
- Subdomain finder · port scanner
- Network scanner · threat intel
- Sherlock · Maigret · theHarvester
- Holehe · HIBP · SpiderFoot · Recon-ng

</td><td width="50%" valign="top">

**🧪 Forense & Dados**
- File carver · timeline builder
- EXIF / metadata · steganography
- Log analyzer · registry viewer
- Hash & encoding · QR codes
- Report generator · SQL console

</td></tr>
<tr><td valign="top">

**🐍 282 scripts embutidos**
Todos os scripts ficam compilados no dicionário `EMBEDDED_SCRIPTS` — disponíveis na app mesmo sem a pasta de origem. Executam num processo separado com consola própria.

</td><td valign="top">

**🎨 Interface**
- Tema dark/cyan, acento configurável
- Sidebar personalizável e categorias próprias
- Hotkeys, sliders e componentes custom
- Notificações Discord via webhook

</td></tr>
</table>

---

## 🚀 Instalação

### Requisitos

- **Python 3.11+** (testado em 3.15)
- **Windows 10/11 x64**
- Sem `pip install` — apenas biblioteca padrão (`tkinter`, `urllib`, `ssl`, `sqlite3`, …)

### Executar a partir do código

```bash
git clone https://github.com/airezito8/OsinitAires.git
cd OsinitAires
python Versionv3.py
```

### Compilar executável (opcional)

```bash
pip install pyinstaller
pyinstaller --noconfirm --onefile --name OsinitAires Versionv3.py
```

O binário final fica em `dist/OsinitAires.exe`.

> 🔧 Compila **sem** `--windowed` para manter a consola visível — útil para debug.

---

## 🗂 Estrutura

```
Aires/
├── Versionv3.py           # aplicação principal (páginas, tools, EMBEDDED_SCRIPTS)
├── VersionPyhonv1.py      # versão anterior
├── VersionPhthonv2.py     # versão anterior
├── testingversions.py     # snapshot de desenvolvimento
├── painel_app.py          # painel auxiliar
├── generate_embedded.py   # gera EMBEDDED_SCRIPTS a partir de uma pasta de scripts
├── merged_scripts.py      # dicionário com os 282 scripts
├── iptv.json / radio.json # dados de canais e estações
└── *.schema               # schemas JSON de validação
```

### Dados locais (não versionados)

`api_config.json` · `ia_config.json` · `license_record.json` · `session_jwt.json` · `refresh_tokens.json` · `jwt_secret.key` · `rede_aires_*.json`

Estes ficheiros são criados em runtime e estão no `.gitignore` — **nunca os publiques**.

---

## 🔐 Segurança

- Credenciais e tokens **não** são versionados.
- O `jwt_secret.key` é gerado localmente; não o partilhes.
- Webhooks do Discord são configurados pela UI (Administração) e guardados só no `api_config.json` local.
- Se expuseres um webhook ou token por engano, **revoga-o imediatamente** no respetivo serviço.

---

## 🧭 Roadmap

- [ ] Temas adicionais (light / glass)
- [ ] Exportação de relatórios em PDF
- [ ] Plugin API para ferramentas externas
- [ ] Auto-update do executável

---

## ⚖️ Licença & Disclaimer

Distribuído sob a licença incluída em [`LICENSE`](LICENSE).

Este projeto é disponibilizado **“as is”**, sem garantias. O autor não se responsabiliza por uso indevido, danos ou violação de termos de serviço de terceiros. **Usa apenas em sistemas que te pertencem ou para os quais tens autorização explícita.**

<div align="center">

**OSINIT // AIRES** — *built for research, not for trouble.*

</div>

---

## AmX Corporative Lda (App)

**Versão atual:** 2.3.16  
**Repositório:** https://github.com/airezito8/AmX-Corporative-Lda

### Downloads
- Free: https://github.com/airezito8/AmX-Corporative-Lda/releases/download/v2.3.16/AmXFree.exe
- Corporate: https://github.com/airezito8/AmX-Corporative-Lda/releases/download/v2.3.16/AmXCorporativeLda.exe

### Manifestos (auto-update)
- Free: https://raw.githubusercontent.com/airezito8/AmX-Corporative-Lda/main/manifest-free.json
- Corporate: https://raw.githubusercontent.com/airezito8/AmX-Corporative-Lda/main/manifest-corporate.json
- Status (bloqueio): https://raw.githubusercontent.com/airezito8/AmX-Corporative-Lda/main/status.json
