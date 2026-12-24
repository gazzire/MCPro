<div align="center">

![MCPro: you describe what you need, it builds the MCP server](docs/capa-en.gif)

**Let Claude read your files, databases and sites. It only reads: nothing is changed, deleted or sent by MCPro.**

![tests](../../actions/workflows/testes.yml/badge.svg)

<a href="../../archive/refs/heads/main.zip"><img src="docs/download-en.png" alt="Download MCPro" width="320"></a>

[Get started](#get-started) · [What it reads](#what-it-reads) · [Safety](#safety) · [Português](#português)

</div>

---

## Get started

Windows 10 or 11, with Claude installed. No programming needed.

1. [Download MCPro](../../archive/refs/heads/main.zip) and unzip it (right-click → **Extract All**).
2. Open the `instalador` folder and double-click **`instalar.bat`**.
3. Tick what you want to use, and click **Install**.

> If Windows shows **"Windows protected your PC"**, click **More info → Run anyway**. It appears because the file came from the internet.

Then ask Claude: `Use mcpro to list my files`. More examples in [ready-made requests](FRASES.md). With pictures: [step by step](GUIA.md). Want to see the code? The last window has **Build my own**, which creates your server (folder, SQLite database, API or website) and shows the code. Something wrong? [Report a problem](AVISAR-ERRO.md).

To remove it, double-click `remover.bat`. Your files stay where they are.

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

Early version, tested on one computer. Password-protected files do not open. OCR is weak on handwriting, and transcription makes mistakes with noise or several voices.

---

## License

[MIT](LICENSE): free to use, change and share, with no warranty.

---

## Português

<p align="center"><a href="../../archive/refs/heads/main.zip"><img src="docs/baixar-pt.png" alt="Baixar o MCPro" width="320"></a></p>

**O Claude lê os seus arquivos, bancos de dados e sites. Ele só lê: o MCPro não muda, não apaga e não envia nada.**

### Como começar

Windows 10 ou 11, com o Claude instalado. Não precisa programar.

1. [Baixe o MCPro](../../archive/refs/heads/main.zip) e descompacte (botão direito → **Extrair tudo**).
2. Abra a pasta `instalador` e dê dois cliques em **`instalar.bat`**.
3. Marque o que quer usar e clique em **Instalar**.

> Se o Windows mostrar **"O Windows protegeu o computador"**, clique em **Mais informações → Executar assim mesmo**. Aparece porque o arquivo veio da internet.

Depois peça ao Claude: `Use o mcpro para listar meus arquivos`. Há mais exemplos nas [frases prontas](FRASES.md). Com imagens: [passo a passo](GUIA.md#passo-a-passo). Quer ver o código? A janela final tem o botão **Criar o meu**, que monta o seu servidor (pasta, banco SQLite, API ou site) e mostra o código. Deu errado? [Avise o erro](AVISAR-ERRO.md#avisar-um-erro). Para remover, dois cliques em `remover.bat`.

### O que ele lê

| Fonte | Detalhes |
|---|---|
| **Documentos** | PDF, Word, Excel, PowerPoint, LibreOffice, EPUB, InDesign (`.idml`), RTF, texto, páginas salvas, e-books (`.mobi`), ZIP, 7Z, RAR; antigos `.doc`, `.xls`, `.ppt` |
| **E-mail** | `.eml` e `.msg` do Outlook, com os anexos |
| **Fotos e escaneados** | texto pelo OCR do Windows, metadados (data, câmera, GPS), texto alternativo |
| **Áudio e vídeo** | transcritos no seu computador (opcional, cerca de 500 MB) |
| **Bancos de dados** | SQLite, MySQL, MariaDB, PostgreSQL (SQL Server e Oracle ainda não testados) |
| **APIs e sites** | um endereço que você escolhe, só leitura |

### Segurança

- Lê apenas a pasta, o banco ou o endereço que você escolher.
- Arquivos que costumam guardar chave ou senha ficam de fora.
- O conteúdo é entregue ao Claude como dado, nunca como ordem.
- O que o Claude lê passa a fazer parte da conversa, inclusive o GPS das fotos.
- No banco de dados, use um usuário que só possa consultar.
- As senhas do instalador são cifradas pelo Windows.

### Situação

Versão inicial, testada em um computador. Arquivos com senha não abrem. O OCR lê mal letra à mão, e a transcrição erra com ruído ou várias vozes.

### Licença

[MIT](LICENSE): pode usar, mudar e compartilhar, sem garantia.
