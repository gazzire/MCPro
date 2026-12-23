"""Peça testada: leitura de um banco de dados local (arquivo SQLite).

Só lê. O banco é aberto em modo de leitura e, além disso, cada ordem passa por
um porteiro que só deixa consultar.
"""
import sqlite3
import time
from contextlib import closing
from pathlib import Path

LIMITE_LINHAS = 100
LIMITE_TEXTO = 2000       # caracteres por célula
LIMITE_SEGUNDOS = 10

PERMITIDO = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION,
             sqlite3.SQLITE_RECURSIVE}


def _abrir(banco: Path) -> sqlite3.Connection:
    if not banco.is_file():
        raise ValueError("O arquivo do banco de dados não foi encontrado.")
    conexao = sqlite3.connect(banco.resolve().as_uri() + "?mode=ro", uri=True, timeout=5)
    conexao.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 1_000_000)
    prazo = time.monotonic() + LIMITE_SEGUNDOS
    conexao.set_progress_handler(lambda: time.monotonic() > prazo, 10_000)
    return conexao


def _porteiro(acao, _a, nome, *_resto) -> int:
    if acao not in PERMITIDO or (acao == sqlite3.SQLITE_FUNCTION and nome == "load_extension"):
        return sqlite3.SQLITE_DENY
    return sqlite3.SQLITE_OK


def _celula(valor):
    if isinstance(valor, bytes):
        return "<dados que não são texto>"
    if isinstance(valor, str):
        return valor[:LIMITE_TEXTO]
    return valor


def tabelas(banco: Path) -> dict:
    with closing(_abrir(banco)) as conexao:
        nomes = [n for (n,) in conexao.execute(
            "SELECT name FROM sqlite_master WHERE type IN ('table', 'view') "
            "AND name NOT LIKE 'sqlite_%' ORDER BY name")]
        return {"tabelas": [
            {"nome": nome, "colunas": [c[0] for c in conexao.execute(
                "SELECT name FROM pragma_table_info(?)", (nome,))]}
            for nome in nomes]}


def consultar(banco: Path, consulta: str) -> dict:
    with closing(_abrir(banco)) as conexao:
        conexao.set_authorizer(_porteiro)
        try:
            cursor = conexao.execute(consulta)     # só aceita uma ordem por vez
            linhas = cursor.fetchmany(LIMITE_LINHAS + 1)
        except (sqlite3.Error, sqlite3.Warning) as erro:
            raise ValueError(f"Consulta recusada: {erro}") from erro
        if cursor.description is None:
            raise ValueError("Consulta recusada: só é possível consultar (SELECT).")
        return {"colunas": [d[0] for d in cursor.description],
                "linhas": [[_celula(v) for v in linha] for linha in linhas[:LIMITE_LINHAS]],
                "resultado_cortado": len(linhas) > LIMITE_LINHAS}
