"""Testes do gerador. Rodar: .venv\\Scripts\\python -m unittest discover testes"""
import json
import sqlite3
import subprocess
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
import zipfile
from contextlib import closing
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

from gerador import desenho, ligacoes, tela, testador
from gerador.pecas import banco, pasta


class Base(unittest.TestCase):
    def setUp(self):
        temporaria = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(temporaria.cleanup)
        self.base = Path(temporaria.name).resolve()
        self.pasta = self.base / "documentos"
        self.pasta.mkdir()

    def pedido(self, **mudancas):
        return {"nome_servidor": "teste", "caminho": str(self.pasta),
                "funcoes": desenho.propor_local("listar, ler e buscar"), **mudancas}


class PecaPasta(Base):
    def test_nao_sai_da_pasta(self):
        (self.base / "fora.txt").write_text("x", encoding="utf-8")
        for caminho in ("../fora.txt", str(self.base / "fora.txt")):
            with self.assertRaises(ValueError):
                pasta.ler(self.pasta, caminho)

    def test_atalho_de_pasta_do_windows_nao_vaza(self):
        outra = self.base / "outra"
        outra.mkdir()
        (outra / "segredo.txt").write_text("x", encoding="utf-8")
        feito = subprocess.run(["cmd", "/c", "mklink", "/J", str(self.pasta / "atalho"), str(outra)],
                               capture_output=True)
        if feito.returncode:
            self.skipTest("não foi possível criar o atalho")
        self.assertEqual(pasta.listar(self.pasta)["arquivos"], [])
        with self.assertRaises(ValueError):
            pasta.ler(self.pasta, "atalho/segredo.txt")

    def test_arquivo_que_nao_e_texto(self):
        (self.pasta / "foto.bin").write_bytes(b"\x00\x01")
        with self.assertRaises(ValueError):
            pasta.ler(self.pasta, "foto.bin")

    def test_texto_antigo_do_windows(self):
        (self.pasta / "velho.txt").write_bytes("ação".encode("cp1252"))
        self.assertEqual(pasta.ler(self.pasta, "velho.txt")["conteudo"], "ação")


class Desenho(Base):
    def test_recusa_disco_inteiro_e_pasta_de_usuario(self):
        for ampla in (self.pasta.anchor, str(Path.home())):
            with self.assertRaises(ValueError):
                desenho.validar(self.pedido(caminho=ampla))

    def test_recusa_nome_que_viraria_codigo(self):
        ruim = [{"peca": "listar", "nome": "a():\n    pass", "descricao": ""}]
        with self.assertRaises(ValueError):
            desenho.validar(self.pedido(funcoes=ruim))

    def test_exige_funcao_aprovada(self):
        with self.assertRaises(ValueError):
            desenho.validar(self.pedido(funcoes=[]))


class GerarETestar(Base):
    def test_do_desenho_ao_servidor_testado(self):
        funcoes = self.pedido()["funcoes"]
        funcoes[0]["descricao"] = 'aspas " e \' e \\ e """ no meio'
        resultado = testador.criar(desenho.validar(self.pedido(funcoes=funcoes)), self.base / "saida")
        self.assertTrue(resultado["aprovado"], resultado["resultados"])
        destino = Path(resultado["destino"])
        self.assertTrue((destino / "server.py").is_file())
        receita = (destino / "receita.json").read_text(encoding="utf-8")
        self.assertNotIn("documentos", receita)   # receita não leva caminho pessoal
        self.assertEqual(len(json.loads(receita)["funcoes"]), 3)
        self.assertEqual(resultado["codigo"], (destino / "server.py").read_text(encoding="utf-8"))
        with zipfile.ZipFile(destino / "teste.mcpb") as pacote:
            self.assertEqual(set(pacote.namelist()), {"manifest.json", "pyproject.toml",
                                                      "src/server.py", "src/peca_pasta.py",
                                                      "src/peca_ocr.py", "src/peca_imagem.py",
                                                      "src/peca_audio.py",
                                                      "src/peca_formatos.py"})


class PecaBanco(Base):
    def setUp(self):
        super().setUp()
        self.banco = self.base / "meu banco.db"
        with closing(sqlite3.connect(self.banco)) as conexao, conexao:
            conexao.execute("CREATE TABLE itens (nome TEXT, foto BLOB)")
            conexao.executemany("INSERT INTO itens VALUES (?, ?)", [("x", b"\x00")] * 150)

    def test_corta_resultado_grande_e_esconde_binario(self):
        dados = banco.consultar(self.banco, "SELECT * FROM itens")
        self.assertEqual(len(dados["linhas"]), 100)
        self.assertTrue(dados["resultado_cortado"])
        self.assertIsInstance(dados["linhas"][0][1], str)

    def test_so_consulta(self):
        antes = self.banco.read_bytes()
        for ordem in ("DELETE FROM itens", "CREATE TABLE t (a)", "PRAGMA user_version = 9",
                      "SELECT 1; DELETE FROM itens", "VACUUM INTO 'copia.db'", "BEGIN", ""):
            with self.assertRaises(ValueError, msg=ordem):
                banco.consultar(self.banco, ordem)
        self.assertEqual(self.banco.read_bytes(), antes)

    def test_do_desenho_ao_servidor_testado(self):
        pedido = desenho.validar(self.pedido(tipo="banco", caminho=str(self.banco),
                                             funcoes=desenho.propor_local("", "banco")))
        resultado = testador.criar(pedido, self.base / "saida")
        self.assertTrue(resultado["aprovado"], resultado["resultados"])
        self.assertTrue(ligacoes.conferir(self.base / "saida", "teste")["certo"])

    def test_recusa_arquivo_que_nao_e_banco(self):
        falso = self.base / "falso.db"
        falso.write_text("oi", encoding="utf-8")
        with self.assertRaises(ValueError):
            desenho.validar(self.pedido(tipo="banco", caminho=str(falso),
                                        funcoes=desenho.propor_local("", "banco")))


class Ligacoes(Base):
    def test_reabre_confere_e_conserta(self):
        saida = self.base / "saida"
        testador.criar(desenho.validar(self.pedido()), saida)
        self.assertEqual([l["nome_servidor"] for l in ligacoes.listar(saida)], ["teste"])
        self.assertTrue(ligacoes.conferir(saida, "teste")["certo"])

        (saida / "teste" / "server.py").write_text("quebrado", encoding="utf-8")
        self.assertFalse(ligacoes.conferir(saida, "teste")["certo"])
        self.assertTrue(ligacoes.consertar(saida, "teste")["aprovado"])
        self.assertTrue(ligacoes.conferir(saida, "teste")["certo"])

        movida = self.base / "documentos novos"
        self.pasta.rename(movida)
        diagnostico = ligacoes.conferir(saida, "teste")
        self.assertTrue(diagnostico["precisa_caminho"])
        with self.assertRaises(ValueError):
            ligacoes.consertar(saida, "teste")
        self.assertTrue(ligacoes.consertar(saida, "teste", str(movida))["aprovado"])
        aberta = ligacoes.abrir(saida, "teste")
        self.assertEqual((aberta["caminho"], aberta["revisao"]), (str(movida), 2))

    def test_nao_sobrescreve_ligacao_de_outro_lugar(self):
        outra = self.base / "outra"
        outra.mkdir()
        with mock.patch.object(tela, "SAIDA", self.base / "saida"):
            tela.gerar(self.pedido())
            with self.assertRaises(ValueError):
                tela.gerar(self.pedido(caminho=str(outra)))


class Tela(unittest.TestCase):
    def test_instalar_so_aceita_pacote_gerado(self):
        with tempfile.TemporaryDirectory() as temporaria, \
                mock.patch.object(tela, "SAIDA", Path(temporaria)), \
                mock.patch.object(tela.subprocess, "Popen") as abrir:
            for nome in ("..", "nao-existe"):
                with self.assertRaises(ValueError):
                    tela.instalar({"nome_servidor": nome})
            (Path(temporaria) / "ok").mkdir()
            (Path(temporaria) / "ok" / "ok.mcpb").write_bytes(b"x")
            tela.instalar({"nome_servidor": "ok"})
            abrir.assert_called_once()

    def test_recusa_pedido_sem_a_chave(self):
        servidor = ThreadingHTTPServer(("127.0.0.1", 0), tela.Atendente)
        threading.Thread(target=servidor.serve_forever, daemon=True).start()
        self.addCleanup(servidor.server_close)
        self.addCleanup(servidor.shutdown)
        endereco = f"http://127.0.0.1:{servidor.server_port}/api/propor"
        with self.assertRaises(urllib.error.HTTPError) as erro:
            urllib.request.urlopen(urllib.request.Request(endereco, data=b"{}"), timeout=10)
        self.assertEqual(erro.exception.code, 403)
        erro.exception.close()


class ConstrutorDeEndereco(Base):
    def criar(self, tipo, peca, nome, endereco):
        pedido = {"tipo": tipo, "nome_servidor": "teste", "caminho": endereco,
                  "funcoes": [{"peca": peca, "nome": nome, "descricao": "Lê."}]}
        resultado = testador.criar(desenho.validar(pedido), self.base / "saida")
        self.assertTrue(resultado["aprovado"], resultado["resultados"])
        self.assertIn(f"ALVO = '{endereco}'", resultado["codigo"])
        return Path(resultado["destino"])

    def test_api(self):
        destino = self.criar("api", "pedir", "consultar_api", "https://example.com/v1")
        with zipfile.ZipFile(destino / "teste.mcpb") as pacote:
            self.assertEqual(set(pacote.namelist()), {"manifest.json", "pyproject.toml",
                                                      "src/server.py", "src/peca_api.py"})

    def test_site(self):
        destino = self.criar("site", "pagina", "ler_pagina", "https://example.com")
        with zipfile.ZipFile(destino / "teste.mcpb") as pacote:
            self.assertIn("lxml", pacote.read("pyproject.toml").decode())

    def test_api_recusa_endereco_inseguro(self):
        for ruim in ("http://example.com", "https://usuario:x@example.com", "file:///c:/x", "example.com"):
            with self.assertRaises(ValueError, msg=ruim):
                desenho.validar_caminho("api", ruim)


if __name__ == "__main__":
    unittest.main()
