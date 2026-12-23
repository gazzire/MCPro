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


if __name__ == "__main__":
    unittest.main()
