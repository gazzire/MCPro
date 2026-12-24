"""Gerador: escreve o servidor MCP a partir de um desenho já aprovado."""
import json
import shutil
from pathlib import Path

VERSAO = "0.1.0"
PECAS = Path(__file__).parent / "pecas"

# Uma função de servidor para cada peça. Os textos do usuário entram com repr(),
# que os transforma em texto puro: nunca viram código.
MODELOS = {
    "listar": '''
@servidor.tool(description={descricao})
def {nome}() -> dict:
    return peca_pasta.listar(ALVO)
''',
    "ler": '''
@servidor.tool(description={descricao})
def {nome}(arquivo: str, parte: int = 1) -> dict:
    """arquivo: caminho dentro da pasta liberada. Textos longos vêm em partes: 1, 2, 3..."""
    return peca_pasta.ler(ALVO, arquivo, parte)


@servidor.tool(description="Mostra uma foto, uma página de PDF ou uma imagem de dentro de um documento (serve para escrever o texto alternativo).")
def {nome}_imagem(arquivo: str, pagina: int = 1):
    """pagina: número da página ou da imagem."""
    dados, total = peca_imagem.ver(ALVO, arquivo, pagina)
    return [f"{{arquivo}}: {{pagina}} de {{total}}", Image(data=dados, format="jpeg")]
''',
    "buscar": '''
@servidor.tool(description={descricao})
def {nome}(assunto: str) -> dict:
    """assunto: uma ou mais palavras a procurar."""
    return peca_pasta.buscar(ALVO, assunto)
''',
    "tabelas": '''
@servidor.tool(description={descricao})
def {nome}() -> dict:
    return peca_banco.tabelas(ALVO)
''',
    "consultar": '''
@servidor.tool(description={descricao})
def {nome}(consulta: str) -> dict:
    """consulta: um comando SELECT, no formato do SQLite."""
    return peca_banco.consultar(ALVO, consulta)
''',
    "pedir": '''
@servidor.tool(description={descricao})
def {nome}(caminho: str = "", parametros: dict | None = None) -> dict:
    """caminho: o que vem depois do endereço liberado. parametros: o que vai depois do '?'."""
    return peca_api.pedir(ALVO, caminho, parametros)
''',
    "pagina": '''
@servidor.tool(description={descricao})
def {nome}(caminho: str = "") -> dict:
    """caminho: o que vem depois do endereço liberado. Outros sites são recusados."""
    return peca_api.pagina(ALVO, caminho)
''',
}

# De qual arquivo de pecas/ sai cada módulo do servidor
ORIGENS = {"peca_pasta": "pasta", "peca_banco": "banco", "peca_ocr": "peca_ocr", "peca_imagem": "imagem",
           "peca_audio": "peca_audio", "peca_formatos": "peca_formatos", "peca_api": "api"}
ENDERECOS = ("api", "site")      # tipos que falam com um endereço, não com o computador


def modulo(desenho: dict) -> str:
    return "peca_api" if desenho["tipo"] == "site" else "peca_" + desenho["tipo"]


def codigo_do_servidor(desenho: dict) -> str:
    codigo = [
        "# Servidor MCP criado pelo MCPro. Só LÊ o que está em ALVO.",
        "# Não grava, não apaga e não envia nada.",
        *([] if desenho["tipo"] in ENDERECOS else ["from pathlib import Path", ""]),
        "from fastmcp import FastMCP",
        *(["from fastmcp.utilities.types import Image"] if desenho["tipo"] == "pasta" else []),
        "",
        *[f"import {peca}" for peca in modulos(desenho) if peca not in ("peca_ocr", "peca_audio", "peca_formatos")],
        "",
        (f"ALVO = {desenho['caminho']!r}" if desenho["tipo"] in ENDERECOS
         else f"ALVO = Path({desenho['caminho']!r})"),
        f"servidor = FastMCP({desenho['nome_servidor']!r})",
        "",
    ]
    for funcao in desenho["funcoes"]:
        codigo.append(MODELOS[funcao["peca"]].format(
            nome=funcao["nome"], descricao=repr(funcao["descricao"])))
    codigo += ["", 'if __name__ == "__main__":', "    servidor.run()", ""]
    return "\n".join(codigo)


def modulos(desenho: dict) -> list[str]:
    """Os arquivos de peça que o servidor precisa."""
    return [modulo(desenho)] + (["peca_ocr", "peca_imagem", "peca_audio", "peca_formatos"] if desenho["tipo"] == "pasta" else [])


def nomes(funcoes: list[dict]) -> list[tuple[str, str]]:
    """Nome e explicação de cada ferramenta que o servidor vai oferecer."""
    todas = []
    for funcao in funcoes:
        todas.append((funcao["nome"], funcao["descricao"]))
        if funcao["peca"] == "ler":
            todas.append((funcao["nome"] + "_imagem", "Mostra uma foto, página ou imagem."))
    return todas


def gerar(desenho: dict, destino: Path) -> Path:
    """Escreve os arquivos em destino e devolve o caminho do servidor."""
    destino.mkdir(parents=True, exist_ok=True)
    servidor = destino / "server.py"
    servidor.write_text(codigo_do_servidor(desenho), encoding="utf-8")
    for peca in modulos(desenho):
        shutil.copyfile(PECAS / f"{ORIGENS[peca]}.py", destino / f"{peca}.py")
    return servidor


def gravar_receita(desenho: dict, destino: Path) -> None:
    """Receita compartilhável: não leva caminho do computador nem a descrição livre."""
    receita = {"versao_gerador": VERSAO, "tipo": desenho["tipo"],
               "nome_servidor": desenho["nome_servidor"], "funcoes": desenho["funcoes"]}
    (destino / "receita.json").write_text(
        json.dumps(receita, ensure_ascii=False, indent=2), encoding="utf-8")
