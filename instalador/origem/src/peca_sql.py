"""Leitura de um banco MySQL, MariaDB, PostgreSQL, SQL Server ou Oracle. Só consulta.

A garantia de verdade é entrar no banco com um usuário que só tenha permissão
de SELECT. Além disso, aqui a conversa é aberta em modo de leitura, aceita uma
ordem por vez e só ordens que começam por SELECT ou WITH.
"""
import datetime
import decimal
import os
import re
import ssl
from contextlib import contextmanager
from urllib.parse import unquote, urlsplit

LIMITE_LINHAS = 100
LIMITE_TEXTO = 2000
LIMITE_SEGUNDOS = 10
TIPOS = {"mysql": "mysql", "mariadb": "mysql", "postgresql": "postgres", "postgres": "postgres",
         "sqlserver": "mssql", "mssql": "mssql", "oracle": "oracle"}

# Funções que leem arquivos do servidor, mexem em outras conexões ou saem do banco.
PROIBIDO = re.compile(
    r"\b(into\s+(out|dump)file|load_file|sleep|benchmark|get_lock|release_lock|set_config|"
    r"pg_sleep\w*|pg_read\w*|pg_ls\w*|pg_stat_file|pg_terminate_backend|pg_cancel_backend|"
    r"pg_reload_conf|pg_rotate_logfile|pg_advisory\w*|lo_import|lo_export|dblink\w*|nextval|setval)\b",
    re.IGNORECASE)

# SQL Server aceita várias ordens sem ';' e não tem conversa só de leitura;
# o Oracle tem pacotes que saem do banco. Nestes dois o filtro é mais duro.
DURO = {
    "mssql": re.compile(
        r"\b(insert|update|delete|merge|drop|alter|create|truncate|exec|execute|grant|revoke|deny|into|backup|"
        r"restore|shutdown|use|set|declare|begin|commit|rollback|save|kill|dbcc|waitfor|openrowset|reconfigure|"
        r"opendatasource|openquery|bulk|enable|disable|xp_\w+|sp_\w+|next\s+value)\b", re.IGNORECASE),
    "oracle": re.compile(r"\b(function|procedure|utl_\w+|dbms_\w+|httpuritype|nextval|for\s+update)\b", re.IGNORECASE),
}


def _partes(endereco: str) -> dict:
    url = urlsplit(endereco)
    if url.scheme not in TIPOS or not url.hostname or not url.path.strip("/") or not url.username:
        raise ValueError("Use o formato tipo://usuario@servidor/banco (mysql, postgresql, sqlserver ou oracle).")
    senha = os.environ.get("MCPRO_SENHA", "")
    if senha.startswith("${"):      # campo de senha deixado em branco
        senha = ""
    return {"tipo": TIPOS[url.scheme],
            "user": unquote(url.username), "password": senha or unquote(url.password or ""),
            "host": url.hostname, "port": url.port, "database": unquote(url.path.strip("/"))}


@contextmanager
def _abrir(endereco: str):
    dados = _partes(endereco)
    tipo = dados.pop("tipo")
    local = dados["host"] in ("localhost", "127.0.0.1", "::1")
    seguro = None if local else ssl.create_default_context()    # fora do computador, só cifrado
    if tipo == "mysql":
        import pymysql

        conexao = pymysql.connect(**{**dados, "port": dados["port"] or 3306}, ssl=seguro,
                                  charset="utf8mb4", connect_timeout=10, read_timeout=LIMITE_SEGUNDOS + 5,
                                  local_infile=False)
        preparo = ["SET SESSION TRANSACTION READ ONLY", "START TRANSACTION READ ONLY"]
    elif tipo == "mssql":
        import pymssql

        conexao = pymssql.connect(server=dados["host"], port=str(dados["port"] or 1433), user=dados["user"],
                                  password=dados["password"], database=dados["database"], login_timeout=10,
                                  timeout=LIMITE_SEGUNDOS, autocommit=False,
                                  **({} if local else {"encryption": "require"}))
        preparo = ["SET TRANSACTION ISOLATION LEVEL READ COMMITTED"]
    elif tipo == "oracle":
        import oracledb

        protocolo = "tcp" if local else "tcps"
        conexao = oracledb.connect(user=dados["user"], password=dados["password"],
                                   dsn=f"{protocolo}://{dados['host']}:{dados['port'] or (1521 if local else 2484)}/{dados['database']}")
        conexao.call_timeout = LIMITE_SEGUNDOS * 1000
        preparo = ["SET TRANSACTION READ ONLY"]
    else:
        import pg8000.dbapi

        conexao = pg8000.dbapi.connect(**{**dados, "port": dados["port"] or 5432}, ssl_context=seguro,
                                       timeout=LIMITE_SEGUNDOS + 5)
        conexao.autocommit = True
        preparo = [f"SET statement_timeout = {LIMITE_SEGUNDOS * 1000}", "BEGIN READ ONLY"]
    try:
        cursor = conexao.cursor()
        if tipo == "mysql":
            for limite in (f"SET SESSION max_statement_time = {LIMITE_SEGUNDOS}",        # MariaDB
                           f"SET SESSION max_execution_time = {LIMITE_SEGUNDOS * 1000}"):  # MySQL
                try:
                    cursor.execute(limite)
                except Exception:
                    pass
        for ordem in preparo:
            cursor.execute(ordem)
        yield tipo, cursor
    finally:
        try:
            if tipo in ("mssql", "oracle"):
                conexao.rollback()
        finally:
            conexao.close()     # nada é confirmado


def _celula(valor):
    if isinstance(valor, (bytes, bytearray)):
        return "<dados que não são texto>"
    if isinstance(valor, str):
        return valor[:LIMITE_TEXTO]
    if isinstance(valor, (datetime.date, datetime.time, datetime.timedelta, decimal.Decimal)):
        return str(valor)
    return valor if valor is None or isinstance(valor, (int, float, bool)) else str(valor)[:LIMITE_TEXTO]


def tabelas(endereco: str) -> dict:
    with _abrir(endereco) as (tipo, cursor):
        if tipo == "oracle":
            cursor.execute("SELECT USER, table_name, column_name FROM user_tab_columns ORDER BY table_name, column_id")
        filtro = ("table_schema = DATABASE()" if tipo == "mysql"
                  else "table_schema NOT IN ('pg_catalog', 'information_schema')")
        if tipo != "oracle":
            cursor.execute("SELECT table_schema, table_name, column_name FROM information_schema.columns "
                           f"WHERE {filtro} ORDER BY table_schema, table_name, ordinal_position")
        achadas = {}
        for esquema, tabela, coluna in cursor.fetchall():
            nome = tabela if tipo in ("mysql", "oracle") or esquema in ("public", "dbo") else f"{esquema}.{tabela}"
            achadas.setdefault(nome, []).append(coluna)
        return {"tabelas": [{"nome": n, "colunas": c} for n, c in achadas.items()]}


def consultar(endereco: str, consulta: str) -> dict:
    ordem = consulta.strip().rstrip(";").strip()
    if not re.match(r"(?is)^(select|with)\b", ordem) or ";" in ordem or "/*!" in ordem or PROIBIDO.search(ordem):
        raise ValueError("Consulta recusada: só um SELECT por vez, sem funções que mexem no servidor.")
    tipo = _partes(endereco)["tipo"]
    if tipo in DURO:
        # tira os textos entre aspas e os nomes entre colchetes antes de procurar palavras proibidas
        nu = re.sub(r"'(?:[^']|'')*'|\[[^\]]*\]|\"[^\"]*\"", " ", ordem)
        if DURO[tipo].search(nu) or "--" in nu or "/*" in nu:
            raise ValueError("Consulta recusada: só um SELECT simples, sem comentários.")
    with _abrir(endereco) as (tipo, cursor):
        try:
            cursor.execute(ordem.replace("%", "%%") if tipo == "postgres" else ordem)
            linhas = cursor.fetchmany(LIMITE_LINHAS + 1)
        except Exception as erro:
            raise ValueError(f"Consulta recusada: {erro}") from erro
        return {"colunas": [d[0] for d in cursor.description],
                "linhas": [[_celula(v) for v in linha] for linha in linhas[:LIMITE_LINHAS]],
                "resultado_cortado": len(linhas) > LIMITE_LINHAS}
