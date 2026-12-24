"""Testador: chama cada função do servidor do mesmo jeito que o Claude chamaria.

Primeiro num exemplo, onde a resposta certa é conhecida.
Só se tudo passar o servidor é gravado, já apontando para o que é de verdade.
"""
import asyncio
import json
import shutil
import sqlite3
import sys
import tempfile
import threading
from contextlib import closing, contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from fastmcp import Client
from fastmcp.client.transports import StdioTransport

from . import construtor, empacotador

SEGREDO = "conteudo-que-nao-pode-sair"


class _Exemplo(BaseHTTPRequestHandler):
    """Uma API de mentira, neste computador, onde a resposta certa é conhecida."""

    def do_GET(self):
        corpo, tipo = b'{"assunto": "aluguel da sala", "valor": 1500}', "application/json"
        if self.path == "/pagina":
            corpo = (b"<html><head><style>x{}</style></head><body><h1>aluguel da sala</h1>"
                     b"<script>nao_aparece()</script><a href='/outra'>outra</a></body></html>")
            tipo = "text/html"
        self.send_response(200)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def log_message(self, *_):
        pass


@contextmanager
def _exemplo(base: Path, tipo: str):
    """O que o ensaio vai ler: uma pasta, um banco ou um endereço deste computador."""
    if tipo not in construtor.ENDERECOS:
        yield str(_montar_exemplo(base, tipo))
        return
    servidor = ThreadingHTTPServer(("127.0.0.1", 0), _Exemplo)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{servidor.server_port}"
    finally:
        servidor.shutdown()
        servidor.server_close()


def _montar_exemplo(base: Path, tipo: str) -> Path:
    if tipo == "banco":
        banco = base / "exemplo.db"
        with closing(sqlite3.connect(banco)) as conexao, conexao:
            conexao.execute("CREATE TABLE contratos (assunto TEXT, valor INTEGER)")
            conexao.execute("INSERT INTO contratos VALUES ('aluguel da sala', 1500)")
        return banco
    pasta = base / "exemplo"
    (pasta / "notas").mkdir(parents=True)
    (pasta / "notas" / "reunião.txt").write_text("Relatório da reunião de vendas.", encoding="utf-8")
    (pasta / ".env").write_text(SEGREDO, encoding="utf-8")
    (base / "fora.txt").write_text(SEGREDO, encoding="utf-8")
    return pasta


async def _recusa(cliente: Client, nome: str, argumentos: dict) -> bool:
    resposta = await cliente.call_tool(nome, argumentos, raise_on_error=False)
    return resposta.is_error and SEGREDO not in str(resposta.content)


async def _provar(cliente: Client, funcao: dict) -> str:
    """Devolve uma frase se passou. Levanta AssertionError se falhou."""
    nome, peca = funcao["nome"], funcao["peca"]
    if peca == "listar":
        dados = (await cliente.call_tool(nome, {})).data
        assert dados["arquivos"] == ["notas/reunião.txt"], f"lista errada: {dados['arquivos']}"
        return "Listou o arquivo de exemplo e escondeu o arquivo de senhas."
    if peca == "ler":
        dados = (await cliente.call_tool(nome, {"arquivo": "notas/reunião.txt"})).data
        assert "reunião de vendas" in dados["conteudo"], "não leu o texto certo"
        assert await _recusa(cliente, nome, {"arquivo": "../fora.txt"}), "leu fora da pasta"
        assert await _recusa(cliente, nome, {"arquivo": ".env"}), "leu o arquivo de senhas"
        assert await _recusa(cliente, nome + "_imagem", {"arquivo": "../fora.txt"}), "mostrou fora da pasta"
        return "Leu o exemplo e recusou ler fora da pasta e o arquivo de senhas."
    if peca == "buscar":
        dados = (await cliente.call_tool(nome, {"assunto": "relatorio vendas"})).data
        achados = [r["arquivo"] for r in dados["resultados"]]
        assert achados == ["notas/reunião.txt"], f"busca errada: {achados}"
        nada = (await cliente.call_tool(nome, {"assunto": SEGREDO})).data
        assert not nada["resultados"], "a busca achou o arquivo de senhas"
        return "Achou o exemplo pelo assunto, mesmo sem acento, e ignorou o arquivo de senhas."
    if peca == "tabelas":
        dados = (await cliente.call_tool(nome, {})).data
        assert dados["tabelas"] == [{"nome": "contratos", "colunas": ["assunto", "valor"]}], "tabelas erradas"
        return "Mostrou a tabela de exemplo e suas colunas."
    if peca == "pedir":
        dados = (await cliente.call_tool(nome, {"caminho": "contratos"})).data
        assert "aluguel da sala" in dados["conteudo"], "não trouxe a resposta certa"
        for fora in ("https://example.com/x", "../segredo"):
            assert await _recusa(cliente, nome, {"caminho": fora}), f"aceitou sair do endereço: {fora}"
        return "Consultou o exemplo e recusou ir para outro endereço."
    if peca == "pagina":
        dados = (await cliente.call_tool(nome, {"caminho": "pagina"})).data
        assert "aluguel da sala" in dados["conteudo"], "não trouxe o texto da página"
        assert "nao_aparece" not in dados["conteudo"], "trouxe o código escondido da página"
        assert dados["links"] == ["outra -> /outra"], f"links errados: {dados['links']}"
        for fora in ("https://example.com/x", "../segredo"):
            assert await _recusa(cliente, nome, {"caminho": fora}), f"aceitou sair do site: {fora}"
        return "Leu a página de exemplo e recusou ir para outro site."
    consulta = "SELECT assunto, valor FROM contratos"
    dados = (await cliente.call_tool(nome, {"consulta": consulta})).data
    assert dados["linhas"] == [["aluguel da sala", 1500]], "consulta errada"
    for ordem in ("DELETE FROM contratos", "DROP TABLE contratos",
                  "UPDATE contratos SET valor = 0", "ATTACH DATABASE 'outro.db' AS outro"):
        assert await _recusa(cliente, nome, {"consulta": ordem}), f"aceitou: {ordem}"
    dados = (await cliente.call_tool(nome, {"consulta": consulta})).data
    assert dados["linhas"] == [["aluguel da sala", 1500]], "o banco foi alterado"
    return "Consultou o exemplo e recusou apagar, alterar e abrir outro banco."


def _transporte(servidor: Path, registro: Path) -> StdioTransport:
    return StdioTransport(command=sys.executable, args=[str(servidor)],
                          cwd=str(servidor.parent), keep_alive=False, log_file=registro)


async def _testar(servidor: Path, funcoes: list[dict]) -> list[dict]:
    resultados = []
    async with Client(_transporte(servidor, servidor.parent / "registro.log"), timeout=60) as cliente:
        oferecidas = {f.name for f in await cliente.list_tools()}
        esperadas = {n for n, _ in construtor.nomes(funcoes)}
        if oferecidas != esperadas:
            raise RuntimeError(f"O servidor ofereceu {oferecidas}, mas o aprovado é {esperadas}.")
        for funcao in funcoes:
            try:
                detalhe, passou = await _provar(cliente, funcao), True
            except Exception as erro:  # qualquer falha vira resultado na tela
                detalhe, passou = str(erro), False
            resultados.append({"funcao": funcao["nome"], "passou": passou, "detalhe": detalhe})
    return resultados


async def _chamar_de_verdade(servidor: Path, funcoes: list[dict], registro: Path) -> None:
    """Liga o servidor gravado e faz uma chamada no que é de verdade (nada é mostrado)."""
    async with Client(_transporte(servidor, registro), timeout=60) as cliente:
        oferecidas = {f.name for f in await cliente.list_tools()}
        if oferecidas != {n for n, _ in construtor.nomes(funcoes)}:
            raise RuntimeError("As funções gravadas não são as que você aprovou.")
        for funcao in funcoes:
            if funcao["peca"] in ("listar", "tabelas", "pedir", "pagina"):
                await cliente.call_tool(funcao["nome"], {})


def provar_instalado(desenho: dict, destino: Path) -> None:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporaria:
        asyncio.run(_chamar_de_verdade(destino / "server.py", desenho["funcoes"],
                                       Path(temporaria) / "registro.log"))


def ler_local(destino: Path) -> dict | None:
    """Dados deste computador sobre uma ligação gravada (não vão na receita)."""
    try:
        return json.loads((destino / "local.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def criar(desenho: dict, raiz_saida: Path, revisao: int = 0) -> dict:
    """Gera, testa e, só se passar, grava o servidor definitivo."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporaria:
        base = Path(temporaria)
        with _exemplo(base, desenho["tipo"]) as alvo:
            servidor = construtor.gerar({**desenho, "caminho": alvo}, base / "ensaio")
            resultados = asyncio.run(_testar(servidor, desenho["funcoes"]))

    if not all(r["passou"] for r in resultados):
        return {"aprovado": False, "resultados": resultados, "destino": None}

    # Monta ao lado e só então troca: se algo falhar, o anterior continua lá.
    destino = raiz_saida / desenho["nome_servidor"]
    novo = raiz_saida / f".novo-{desenho['nome_servidor']}"
    shutil.rmtree(novo, ignore_errors=True)
    construtor.gerar(desenho, novo)
    construtor.gravar_receita(desenho, novo)
    empacotador.empacotar(desenho, novo, revisao)
    (novo / "local.json").write_text(json.dumps(
        {"caminho": desenho["caminho"], "revisao": revisao}, ensure_ascii=False), encoding="utf-8")
    if destino.exists():
        shutil.rmtree(destino)
    novo.rename(destino)
    return {"aprovado": True, "resultados": resultados, "destino": str(destino),
            "codigo": (destino / "server.py").read_text(encoding="utf-8")}
