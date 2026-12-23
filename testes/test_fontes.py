"""Recusas das fontes novas (API e banco em servidor), sem precisar de servidor."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "site" / "pacote"))
import peca_api    # noqa: E402
import peca_sql    # noqa: E402


class Recusas(unittest.TestCase):
    def test_api_so_no_endereco_liberado(self):
        for caminho in ("http://outro.test/x", "../fora", "a/%2e%2e/b", "a\\b"):
            with self.assertRaises(ValueError, msg=caminho):
                peca_api.pedir("https://api.test/v1", caminho)

    def test_api_exige_https(self):
        for endereco in ("http://api.test", "ftp://api.test", "https://u:s@api.test", "https://api.test?k=1"):
            with self.assertRaises(ValueError, msg=endereco):
                peca_api.base(endereco)

    def test_banco_so_consulta(self):
        for ordem in ("DELETE FROM t", "SELECT 1; DROP TABLE t", "SELECT load_file('/x')",
                      "SELECT * FROM t INTO OUTFILE '/x'", "SELECT pg_read_file('x')", "SELECT /*! 1 */"):
            with self.assertRaises(ValueError, msg=ordem):
                peca_sql.consultar("mysql://u@localhost/b", ordem)


    def test_sql_server_e_oracle_so_consultam(self):
        for ordem in ("SELECT 1 DROP TABLE t", "SELECT * INTO nova FROM t", "WITH x AS (SELECT 1 a) DELETE FROM t",
                      "SELECT 1 COMMIT", "SELECT 1 EXEC xp_cmdshell 'dir'", "SELECT 1 -- x"):
            with self.assertRaises(ValueError, msg=ordem):
                peca_sql.consultar("sqlserver://u@localhost/b", ordem)
        for ordem in ("WITH FUNCTION f RETURN NUMBER IS BEGIN RETURN 1; END; SELECT f FROM dual",
                      "SELECT utl_http.request('x') FROM dual", "SELECT * FROM t FOR UPDATE"):
            with self.assertRaises(ValueError, msg=ordem):
                peca_sql.consultar("oracle://u@localhost/b", ordem)


if __name__ == "__main__":
    unittest.main()
