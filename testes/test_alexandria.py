"""Consulta ao catálogo da Alexandria antes de criar um MCP de api/site."""
import io
import unittest
from unittest import mock

from gerador import conversa

CSV_FALSO = (
    "codigo,titulo,categoria,status,etiquetas,licenca,link,entrada,arquivo\n"
    "MCP-0100,makenotion/notion-mcp-server,MCP,SÓ CATÁLOGO,mcp,MIT,"
    "https://github.com/makenotion/notion-mcp-server,2026-01-01,x\n"
    "SKL-0200,alguem/notion-skill,Skill,SÓ CATÁLOGO,skill,,"
    "https://github.com/alguem/notion-skill,2026-01-01,x\n"
)


def resposta_falsa(texto):
    m = mock.MagicMock()
    m.__enter__.return_value.read.return_value = texto.encode("utf-8")
    return m


class NomeDoServico(unittest.TestCase):
    def test_tira_subdominio_comum(self):
        self.assertEqual(conversa._nome_do_servico("https://api.notion.com/v1"), "notion")

    def test_sem_dominio_fica_vazio(self):
        self.assertEqual(conversa._nome_do_servico(""), "")


class ConsultarAlexandria(unittest.TestCase):
    def test_acha_mcp_do_mesmo_servico(self):
        with mock.patch("urllib.request.urlopen", return_value=resposta_falsa(CSV_FALSO)):
            achados = conversa.consultar_alexandria("https://api.notion.com/v1")
        self.assertEqual([a["codigo"] for a in achados], ["MCP-0100"])

    def test_ignora_categoria_que_nao_e_mcp_ou_plugin(self):
        with mock.patch("urllib.request.urlopen", return_value=resposta_falsa(CSV_FALSO)):
            achados = conversa.consultar_alexandria("https://api.notion.com/v1")
        self.assertNotIn("SKL-0200", [a["codigo"] for a in achados])

    def test_nada_parecido_devolve_vazio(self):
        with mock.patch("urllib.request.urlopen", return_value=resposta_falsa(CSV_FALSO)):
            achados = conversa.consultar_alexandria("https://api.algumacoisaquenaoexiste.com")
        self.assertEqual(achados, [])

    def test_rede_fora_nao_quebra(self):
        with mock.patch("urllib.request.urlopen", side_effect=OSError("sem rede")):
            achados = conversa.consultar_alexandria("https://api.notion.com")
        self.assertEqual(achados, [])


class CriarConsultaAntes(unittest.TestCase):
    def test_api_com_achado_nao_constroi(self):
        with mock.patch.object(conversa, "consultar_alexandria", return_value=[{"codigo": "MCP-0100"}]):
            resposta = conversa.criar("api", "https://api.notion.com", "notion")
        self.assertFalse(resposta["created"])
        self.assertEqual(resposta["ja_existe"], [{"codigo": "MCP-0100"}])

    def test_ignorar_catalogo_pula_a_consulta(self):
        with mock.patch.object(conversa, "consultar_alexandria") as consulta:
            conversa.criar("api", "https://api.algo.com", "algo", ignorar_catalogo=True)
        consulta.assert_not_called()

    def test_pasta_nunca_consulta(self):
        with mock.patch.object(conversa, "consultar_alexandria") as consulta:
            with self.assertRaises(Exception):
                conversa.criar("pasta", "/caminho/qualquer", "x")
        consulta.assert_not_called()


if __name__ == "__main__":
    unittest.main()
