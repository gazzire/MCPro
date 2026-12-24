"""Ligações já criadas: listar, reabrir, conferir e consertar."""
import json
from pathlib import Path

from . import construtor, desenho, testador


def abrir(raiz: Path, nome) -> dict:
    """Devolve o desenho guardado de uma ligação."""
    pasta = raiz / desenho.validar_nome(nome)
    local = testador.ler_local(pasta)
    try:
        receita = json.loads((pasta / "receita.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        receita = None
    if not local or not receita:
        raise ValueError("Essa ligação está incompleta. Crie de novo.")
    return {"tipo": receita.get("tipo", "pasta"), "nome_servidor": receita["nome_servidor"],
            "funcoes": receita["funcoes"], "caminho": local["caminho"],
            "revisao": local.get("revisao", 0)}


def listar(raiz: Path) -> list[dict]:
    salvas = []
    for pasta in sorted(raiz.glob("*")) if raiz.is_dir() else []:
        try:
            salvas.append(abrir(raiz, pasta.name))
        except (ValueError, KeyError):
            continue
    return salvas


def conferir(raiz: Path, nome) -> dict:
    """Testa de novo. Não muda nada: só diz o que está certo e o que quebrou."""
    guardado = abrir(raiz, nome)
    pasta = raiz / guardado["nome_servidor"]
    try:
        limpo = desenho.validar(guardado)
    except ValueError as erro:
        o_que = {"banco": "O banco de dados", "api": "A API", "site": "O site"}.get(guardado["tipo"], "A pasta")
        return {"certo": False, "precisa_caminho": True,
                "problema": f"{o_que} não está mais em {guardado['caminho']}, ou mudou. {erro}"}

    esperado = construtor.codigo_do_servidor(limpo)
    peca = construtor.PECAS / f"{construtor.ORIGENS[construtor.modulo(limpo)]}.py"
    copia = pasta / f"{construtor.modulo(limpo)}.py"
    try:
        igual = ((pasta / "server.py").read_text(encoding="utf-8") == esperado
                 and copia.read_bytes() == peca.read_bytes())
    except OSError:
        igual = False
    if not igual or not (pasta / f"{limpo['nome_servidor']}.mcpb").is_file():
        return {"certo": False, "precisa_caminho": False,
                "problema": "Arquivos da ligação foram mudados, apagados ou são de uma versão antiga."}
    try:
        testador.provar_instalado(limpo, pasta)
    except Exception as erro:  # qualquer falha é explicada na tela
        return {"certo": False, "precisa_caminho": False, "problema": f"O servidor não respondeu: {erro}"}
    return {"certo": True, "precisa_caminho": False, "problema": ""}


def consertar(raiz: Path, nome, novo_caminho: str = "") -> dict:
    """Refaz a ligação com as mesmas funções. Só troca a antiga se passar nos testes."""
    guardado = abrir(raiz, nome)
    if novo_caminho.strip():
        guardado["caminho"] = novo_caminho
    return testador.criar(desenho.validar(guardado), raiz, guardado["revisao"] + 1)
