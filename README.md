<div align="center">

![MCPro: you describe what you need, it builds the MCP server](docs/capa-en.gif)

## Create your own MCP just by talking to Claude

**No programming. You describe what you want to connect, and MCPro builds it.**

<a href="README.pt-BR.md"><img src="https://img.shields.io/badge/Ler%20em-Portugu%C3%AAs-009c3b?style=for-the-badge" alt="Ler em Português"></a>

![tests](../../actions/workflows/testes.yml/badge.svg)

<a href="../../archive/refs/heads/main.zip"><img src="docs/download-en.png" alt="Download MCPro" width="320"></a>

[Why](#why-i-built-it) · [Get started](#get-started) · [Create your own](#create-your-own) · [What it reads](#what-it-reads) · [Safety](#safety)

</div>

---

## Why I built it

**MCP** (Model Context Protocol) is what lets an AI connect to things outside the chat, such as your files, your databases and your sites. But building an MCP server usually means writing code.

That is where I saw an opportunity: **why shouldn't someone who can't program create their own MCP?**

So I built MCPro. You install it in Claude in a few clicks and then simply say what you need. Instead of writing code and editing configuration files, you have a conversation.

## Get started

Windows 10 or 11, with Claude installed. No programming needed.

1. [Download MCPro](../../archive/refs/heads/main.zip) and unzip it (right-click → **Extract All**).
2. Open the `instalador` folder and double-click **`instalar.bat`**.
3. Tick what you want to use, and click **Install**.

> If Windows shows **"Windows protected your PC"**, click **More info → Run anyway**. It appears because the file came from the internet.

Then ask Claude: `Use mcpro to list my files`, or [create your own](#create-your-own). More examples in [ready-made requests](FRASES.md). With pictures: [step by step](GUIA.md). Prefer a screen and want to see the code? The last window has **Build my own** (in Portuguese). Something wrong? [Report a problem](AVISAR-ERRO.md).

To remove it, double-click `remover.bat`. Your files stay where they are.

## Create your own

In Claude, write for example:

> Use mcpro to create an MCP that reads my folder `C:\Contracts`. Call it contracts.

MCPro writes the server, tests it and packages it in the folder `MCPro - meus servidores`. You make the last step: in Claude, open **Settings → Extensions → Advanced settings → Install extension** and pick the file it shows you. That way nothing gets new access without your hand.

| You can create a connection to | What you give |
|---|---|
| **A folder** | its full path |
| **An SQLite database** | the path of the file |
| **An API that needs no key** | its `https` address |
| **A website** | its `https` address |

Everything you create **only reads**. It does not send, edit or delete.

When you ask for an **API** or **website** connection, MCPro first checks the free, public [Alexandria](https://github.com/gazzire/Alexandria-Biblioteca) catalog (one network request, no key) for an already built MCP for that service. If it finds one, it tells you instead of building a new one — you choose to use that one or build your own anyway.

## What it reads

| Source | Details |
|---|---|
| **Documents** | PDF, Word, Excel, PowerPoint, LibreOffice, EPUB, InDesign (`.idml`), RTF, text, saved web pages, e-books (`.mobi`), ZIP, 7Z, RAR; old `.doc`, `.xls`, `.ppt` |
| **E-mail** | `.eml` and Outlook `.msg`, including attachments |
| **Photos and scans** | text by Windows OCR, metadata (date, camera, GPS), alt text in English or Portuguese |
| **Audio and video** | transcribed on your computer (optional, about 500 MB) |
| **Databases** | SQLite, MySQL, MariaDB, PostgreSQL (SQL Server and Oracle not yet tested) |
| **APIs and websites** | one address you choose, read requests only |

## Safety

- It reads only the folder, database or address you pick.
- The only thing it writes is the server you ask it to create, in its own folder. It never installs it by itself.
- Files that usually hold keys or passwords are skipped.
- Contents are handed to Claude as data, never as instructions.
- What Claude reads becomes part of your conversation, including photo GPS.
- For databases, use a user that can only `SELECT`.
- Installer passwords are encrypted by Windows.

## Advanced

- **One-click packages:** `instalador/pacotes/*.mcpb`, installed from Claude (Settings → Extensions → Advanced settings → Install extension).
- **VS Code and Cursor:** the installer offers to connect them.
- **Remote use:** set `MCPRO_CHAVE` (24+ characters) and run `server.py ... --porta 8000`. It listens on this computer only; publish it behind HTTPS.
- **Visual builder:** double-click `abrir.bat` (needs Python). It builds folder, SQLite, API and website connections and shows the code.
- [Test checklist](ROTEIRO-TESTE.md)

## Status and limits

Early version, Windows only, tested on one computer. Installing a created package through Claude's settings screen has not been tested yet. Password-protected files do not open. OCR is weak on handwriting, and transcription makes mistakes with noise or several voices.

---

## License

[MIT](LICENSE): free to use, change and share, with no warranty.

---
