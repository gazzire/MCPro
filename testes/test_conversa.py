"""Criação por conversa: gera o pacote numa pasta própria e recusa lugares amplos demais."""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from gerador import conversa


class Conversa(unittest.TestCase):
    def test_cria_o_pacote_sem_instalar(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporaria:
            base = Path(temporaria)
            (base / "docs").mkdir()
            with mock.patch.object(conversa, "SAIDA", base / "criados"), \
                    mock.patch.dict("os.environ", {"MCPRO_SEM_JANELA": "1"}):
                resposta = conversa.criar("pasta", str(base / "docs"), "contratos")
            self.assertTrue(resposta["created"])
            self.assertTrue(Path(resposta["package"]).is_file())
            self.assertIn("Not installed yet", resposta["next_step"])

    def test_recusa_a_pasta_de_usuario_inteira(self):
        with self.assertRaises(ValueError):
            conversa.criar("pasta", str(Path.home()), "tudo")


if __name__ == "__main__":
    unittest.main()
