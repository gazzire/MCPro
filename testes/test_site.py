"""Testa TODAS as combinações que o site sabe montar, com o mesmo código do navegador."""
import asyncio
import itertools
import json
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
import zipfile
from contextlib import closing
from pathlib import Path

from fastmcp import Client
from fastmcp.client.transports import StdioTransport

RAIZ = Path(__file__).resolve().parent.parent
SITE = RAIZ / "site"
FERRAMENTAS = {"listar": "list_files", "ler": "read_file", "buscar": "search_files",
               "tabelas": "list_tables", "consultar": "query_database"}
PEDIDOS = {"listar": {}, "ler": {"arquivo": "a.txt"}, "buscar": {"assunto": "aluguel"},
           "tabelas": {}, "consultar": {"consulta": "SELECT * FROM t"}}
MONTAR = """
const fs = require('fs'), path = require('path');
const [site, out, kind, allowed] = process.argv.slice(1);
const {buildPackage} = require(path.join(site, 'build.js'));
const read = f => fs.readFileSync(path.join(site, 'pacote', f), 'utf8');
const piece = kind === 'base' ? 'peca_banco.py' : 'peca_pasta.py';
const {EXTRAS} = require(path.join(site, 'build.js'));
const extras = Object.fromEntries(EXTRAS.map(e => [e, read(e + '.py')]));
fs.writeFileSync(out, buildPackage(kind, allowed.split(','), 'en', {server: read('server.py'), piece: read(piece), extras}).bytes);
"""


def combinacoes():
    for tipo, pecas in (("folder", ["listar", "ler", "buscar"]), ("base", ["tabelas", "consultar"])):
        for tamanho in range(1, len(pecas) + 1):
            for escolha in itertools.combinations(pecas, tamanho):
                yield tipo, list(escolha)


@unittest.skipUnless(shutil.which("node"), "precisa do Node")
class Site(unittest.TestCase):
    def setUp(self):
        temporaria = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(temporaria.cleanup)
        self.base = Path(temporaria.name).resolve()
        self.pasta = self.base / "minha pasta"
        self.pasta.mkdir()
        (self.pasta / "a.txt").write_text("contrato de aluguel", encoding="utf-8")
        self.banco = self.base / "meu banco.db"
        with closing(sqlite3.connect(self.banco)) as conexao, conexao:
            conexao.execute("CREATE TABLE t (x)")

    def montar(self, tipo, escolha):
        pacote = self.base / f"{tipo}-{'-'.join(escolha)}.mcpb"
        subprocess.run(["node", "-e", MONTAR, str(SITE), str(pacote), tipo, ",".join(escolha)],
                       check=True, capture_output=True)
        aberto = pacote.with_suffix("")
        with zipfile.ZipFile(pacote) as arquivo:
            self.assertIsNone(arquivo.testzip())
            arquivo.extractall(aberto)
        return aberto

    async def usar(self, aberto, alvo, chamadas):
        manifesto = json.loads((aberto / "manifest.json").read_text(encoding="utf-8"))
        args = manifesto["server"]["mcp_config"]["args"]
        args = [a.replace("${user_config.alvo}", str(alvo)) for a in args[args.index("src/server.py") + 1:]]
        transporte = StdioTransport(command=sys.executable, args=[str(aberto / "src" / "server.py"), *args],
                                    keep_alive=False, log_file=self.base / "registro.log")
        async with Client(transporte, timeout=60) as cliente:
            nomes = {f.name for f in await cliente.list_tools()}
            self.assertEqual(nomes, {f["name"] for f in manifesto["tools"]})
            return nomes, [await cliente.call_tool(n, a, raise_on_error=False) for n, a in chamadas]

    def test_as_pecas_do_site_sao_as_testadas(self):
        for origem, copia in (("pasta.py", "peca_pasta.py"), ("banco.py", "peca_banco.py"),
                              ("peca_ocr.py", "peca_ocr.py"), ("imagem.py", "peca_imagem.py"),
                              ("peca_audio.py", "peca_audio.py"),
                              ("peca_formatos.py", "peca_formatos.py")):
            self.assertEqual((RAIZ / "gerador" / "pecas" / origem).read_text(encoding="utf-8"),
                             (SITE / "pacote" / copia).read_text(encoding="utf-8"))

    def test_todas_as_combinacoes(self):
        todas = list(combinacoes())
        self.assertEqual(len(todas), 10)
        for tipo, escolha in todas:
            with self.subTest(tipo=tipo, escolha=escolha):
                alvo = self.banco if tipo == "base" else self.pasta
                chamadas = [(FERRAMENTAS[p], PEDIDOS[p]) for p in escolha] + [("check_connection", {})]
                nomes, respostas = asyncio.run(self.usar(self.montar(tipo, escolha), alvo, chamadas))
                extra = {"view_file"} if "ler" in escolha else set()
                self.assertEqual(nomes, {FERRAMENTAS[p] for p in escolha} | {"check_connection"} | extra)
                self.assertFalse(any(r.is_error for r in respostas), respostas)
                self.assertTrue(respostas[-1].data["working"])

    def test_recusa_pasta_ampla_ou_nao_escolhida(self):
        aberto = self.montar("folder", ["listar"])
        for ruim in (Path.home(), self.pasta.anchor, "${user_config.alvo}", self.base / "nao-existe"):
            _, (lista, conferir) = asyncio.run(
                self.usar(aberto, ruim, [("list_files", {}), ("check_connection", {})]))
            self.assertTrue(lista.is_error, ruim)
            self.assertFalse(conferir.data["working"], ruim)


if __name__ == "__main__":
    unittest.main()
