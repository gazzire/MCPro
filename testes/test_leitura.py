"""Leitura de arquivos de verdade (as amostras foram criadas pelo Office e pelo WinRAR)."""
import io
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "instalador" / "origem" / "src"))

import peca_pasta  # noqa: E402

AMOSTRAS = RAIZ / "testes" / "amostras"


class Base(unittest.TestCase):
    def setUp(self):
        temporaria = tempfile.TemporaryDirectory()
        self.addCleanup(temporaria.cleanup)
        self.pasta = Path(temporaria.name)

    def texto(self, nome: str) -> str:
        if (AMOSTRAS / nome).exists():
            shutil.copy(AMOSTRAS / nome, self.pasta / nome)
        return peca_pasta.ler(self.pasta, nome)["conteudo"]


class ExcelAntigo(Base):
    def test_le_planilha_com_acento_numero_e_data(self):
        texto = self.texto("antigo.xls")
        for esperado in ("## Vendas", "MARCAEXCEL ção", "1234,5", "15/03/2026"):
            self.assertIn(esperado, texto)


class WordAntigo(unittest.TestCase):
    def test_tira_codigos_de_campo_e_sinais_do_word(self):
        cru = "Página \x13 PAGE \x141\x15\rCélula\x07Outra\x07\rFim\x0c"
        self.assertEqual(peca_pasta.peca_formatos._limpar_word(cru), "Página 1\nCélula\tOutra\t\nFim")


class PowerPointAntigo(Base):
    def test_le_titulo_topicos_e_caixa_de_texto(self):
        texto = self.texto("antigo.ppt")
        for esperado in ("MARCAPOWER título", "Segunda ação", "CAIXASOLTA"):
            self.assertIn(esperado, texto)


class Compactados(Base):
    def conferir(self, texto):
        for esperado in ("MARCARAR com acentuação", "MARCASUB 42", "MARCACOMPRIMIDO", "notas ação.txt", "## relatório [grande] ação.txt"):
            self.assertIn(esperado, texto)
        self.assertNotIn("SEGREDO-NAO-PODE", texto)
        self.assertNotIn("chave.key", texto)

    def test_rar_feito_pelo_winrar(self):
        self.conferir(self.texto("compactado.rar"))

    def test_7z_sem_gravar_nada_no_disco(self):
        import py7zr

        with py7zr.SevenZipFile(self.pasta / "a.7z", "w") as pacote:
            pacote.writestr("Contrato MARCARAR com acentuação", "notas ação.txt")
            pacote.writestr("valor MARCASUB 42", "sub/dentro.csv")
            pacote.writestr("linha MARCACOMPRIMIDO\\n" * 60, "relatório [grande] ação.txt")
            pacote.writestr("SEGREDO-NAO-PODE", "chave.key")
        antes, aqui = os.listdir(self.pasta), os.getcwd()
        os.chdir(self.pasta)
        try:
            self.conferir(self.texto("a.7z"))
        finally:
            os.chdir(aqui)
        self.assertEqual(os.listdir(self.pasta), antes)


if __name__ == "__main__":
    unittest.main()
