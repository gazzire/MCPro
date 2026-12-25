<div align="center">

![MCPro](docs/capa-en.gif)

## Crie o seu próprio MCP conversando com o Claude

**Sem programar. Você descreve o que quer conectar, e o MCPro constrói.**

<a href="README.md"><img src="https://img.shields.io/badge/Read%20in-English-1f6feb?style=for-the-badge" alt="Read in English"></a>

<a href="../../archive/refs/heads/main.zip"><img src="docs/baixar-pt.png" alt="Baixar o MCPro" width="320"></a>

</div>

---

## Por que criei

O **MCP** (Model Context Protocol) é o que permite a inteligência artificial se conectar a coisas fora da conversa, como seus arquivos, bancos de dados e sites. Só que criar um servidor MCP costuma exigir saber programar.

Foi aí que vi uma oportunidade: **por que quem não programa não poderia criar o próprio MCP?**

Então criei o MCPro. Você instala no Claude com poucos cliques e depois só diz o que precisa. Em vez de escrever código e mexer em arquivos de configuração, você conversa.

## Como começar

Windows 10 ou 11, com o Claude instalado. Não precisa programar.

1. [Baixe o MCPro](../../archive/refs/heads/main.zip) e descompacte (botão direito → **Extrair tudo**).
2. Abra a pasta `instalador` e dê dois cliques em **`instalar.bat`**.
3. Marque o que quer usar e clique em **Instalar**.

> Se o Windows mostrar **"O Windows protegeu o computador"**, clique em **Mais informações → Executar assim mesmo**. Aparece porque o arquivo veio da internet.

Depois peça ao Claude: `Use o mcpro para listar meus arquivos`. Há mais exemplos nas [frases prontas](FRASES.md). Com imagens: [passo a passo](GUIA.md#passo-a-passo). Prefere uma tela e quer ver o código? A janela final tem o botão **Criar o meu**. Deu errado? [Avise o erro](AVISAR-ERRO.md#avisar-um-erro). Para remover, dois cliques em `remover.bat`.

## Crie o seu

No Claude, escreva por exemplo:

> Use o mcpro para criar um MCP que leia a minha pasta `C:\Contratos`. Chame de contratos.

O MCPro escreve o servidor, testa e empacota na pasta `MCPro - meus servidores`. O último passo é seu: no Claude, abra **Configurações → Extensões → Configurações avançadas → Instalar extensão** e escolha o arquivo que ele mostrar. Assim nada ganha acesso novo sem a sua mão.

| Dá para criar ligação com | O que você informa |
|---|---|
| **Uma pasta** | o caminho completo |
| **Um banco SQLite** | o caminho do arquivo |
| **Uma API sem chave** | o endereço `https` |
| **Um site** | o endereço `https` |

Tudo o que você criar **só lê**. Não envia, não altera e não apaga.

Quando você pede uma conexão de **API** ou **site**, o MCPro primeiro confere o catálogo gratuito e público da [Alexandria](https://github.com/gazzire/Alexandria-Biblioteca) (um pedido de rede, sem chave) por um MCP já pronto para aquele serviço. Se achar, avisa em vez de construir um novo — você escolhe usar aquele ou criar o seu mesmo assim.

## O que ele lê

| Fonte | Detalhes |
|---|---|
| **Documentos** | PDF, Word, Excel, PowerPoint, LibreOffice, EPUB, InDesign (`.idml`), RTF, texto, páginas salvas, e-books (`.mobi`), ZIP, 7Z, RAR; antigos `.doc`, `.xls`, `.ppt` |
| **E-mail** | `.eml` e `.msg` do Outlook, com os anexos |
| **Fotos e escaneados** | texto pelo OCR do Windows, metadados (data, câmera, GPS), texto alternativo |
| **Áudio e vídeo** | transcritos no seu computador (opcional, cerca de 500 MB) |
| **Bancos de dados** | SQLite, MySQL, MariaDB, PostgreSQL (SQL Server e Oracle ainda não testados) |
| **APIs e sites** | um endereço que você escolhe, só leitura |

## Segurança

- Lê apenas a pasta, o banco ou o endereço que você escolher.
- A única coisa que ele grava é o servidor que você pedir para criar, numa pasta própria. Ele nunca instala sozinho.
- Arquivos que costumam guardar chave ou senha ficam de fora.
- O conteúdo é entregue ao Claude como dado, nunca como ordem.
- O que o Claude lê passa a fazer parte da conversa, inclusive o GPS das fotos.
- No banco de dados, use um usuário que só possa consultar.
- As senhas do instalador são cifradas pelo Windows.

## Situação

Versão inicial, só para Windows, testada em um computador. A instalação de um pacote criado pela tela de configurações do Claude ainda não foi testada. Arquivos com senha não abrem. O OCR lê mal letra à mão, e a transcrição erra com ruído ou várias vozes.

## Licença

[MIT](LICENSE): pode usar, mudar e compartilhar, sem garantia.
