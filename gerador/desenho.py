"""Desenhista: transforma a descrição em funções, sempre a partir das peças testadas."""
import json
import keyword
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from .pecas import api

# O que cada peça sabe fazer, por tipo de ligação. O desenho só pode usar o que está aqui.
PECAS = {
    "listar": {
        "tipo": "pasta",
        "nome": "listar_arquivos",
        "descricao": "Lista os arquivos da pasta liberada.",
        "pistas": ("list", "quais", "mostr", "ver "),
    },
    "ler": {
        "tipo": "pasta",
        "nome": "ler_arquivo",
        "descricao": "Lê o texto de um arquivo da pasta liberada.",
        "pistas": ("ler", "leia", "abr", "conteudo", "conteúdo"),
    },
    "buscar": {
        "tipo": "pasta",
        "nome": "buscar_por_assunto",
        "descricao": "Procura, por palavras, nos nomes e no texto dos arquivos.",
        "pistas": ("busc", "procur", "ach", "encontr", "pesquis", "assunto"),
    },
    "tabelas": {
        "tipo": "banco",
        "nome": "ver_tabelas",
        "descricao": "Mostra as tabelas do banco de dados e as colunas de cada uma.",
        "pistas": (),
    },
    "consultar": {
        "tipo": "banco",
        "nome": "consultar_banco",
        "descricao": "Consulta o banco de dados com um comando SELECT (SQLite). Só lê.",
        "pistas": (),
    },
    "pedir": {
        "tipo": "api",
        "nome": "consultar_api",
        "descricao": "Faz uma consulta (GET) à API liberada. Só lê.",
        "pistas": (),
    },
    "pagina": {
        "tipo": "site",
        "nome": "ler_pagina",
        "descricao": "Abre uma página do site liberado e devolve o texto e os links. Só lê.",
        "pistas": (),
    },
}

EXTENSOES_BANCO = (".db", ".sqlite", ".sqlite3", ".db3")
RESERVADOS = ("servidor", "Path", "FastMCP", "Image", "peca_pasta", "peca_banco", "peca_ocr",
              "peca_imagem", "peca_audio", "peca_formatos", "peca_api", "ALVO")


def pecas_de(tipo: str) -> dict:
    escolhidas = {p: d for p, d in PECAS.items() if d["tipo"] == tipo}
    if not escolhidas:
        raise ValueError("Escolha ligar uma pasta, um banco de dados, uma API ou um site.")
    return escolhidas


def validar_nome(nome) -> str:
    nome = str(nome).strip()
    if not re.fullmatch(r"[a-z][a-z0-9-]{1,40}", nome):
        raise ValueError("Nome da ligação: use pelo menos duas letras minúsculas sem acento, números e traço.")
    return nome


def validar_caminho(tipo: str, texto) -> Path | str:
    if tipo in ("api", "site"):       # um endereço, não um arquivo deste computador
        return api.base(str(texto).strip())
    caminho = Path(str(texto).strip().strip('"'))
    if tipo == "banco":
        if not caminho.is_absolute() or not caminho.is_file():
            raise ValueError("Escolha um arquivo de banco de dados que exista no computador.")
        with open(caminho, "rb") as arquivo:
            if arquivo.read(16) != b"SQLite format 3\x00":
                raise ValueError("Esse arquivo não é um banco de dados do tipo SQLite, o único aceito por enquanto.")
        return caminho.resolve()
    if not caminho.is_absolute() or not caminho.is_dir():
        raise ValueError("Escolha uma pasta que exista no computador.")
    caminho = caminho.resolve()
    if caminho == Path(caminho.anchor) or caminho == Path.home().resolve():
        raise ValueError("Escolha uma pasta específica, não o disco inteiro nem a sua pasta de usuário.")
    return caminho


def validar(desenho: dict) -> dict:
    """Confere o desenho e devolve uma cópia limpa. Levanta ValueError com o motivo."""
    tipo = desenho.get("tipo", "pasta")
    pecas = pecas_de(tipo)
    nome_servidor = validar_nome(desenho.get("nome_servidor", ""))
    caminho = validar_caminho(tipo, desenho.get("caminho", ""))

    funcoes, nomes = [], set()
    for funcao in desenho.get("funcoes") or []:
        peca = funcao.get("peca")
        nome = str(funcao.get("nome", "")).strip()
        descricao = " ".join(str(funcao.get("descricao", "")).split())[:300]
        if peca not in pecas:
            raise ValueError(f"Peça desconhecida: {peca}")
        if not re.fullmatch(r"[a-z][a-z0-9_]{1,40}", nome) or keyword.iskeyword(nome):
            raise ValueError(f"Nome de função inválido: {nome!r}. Use letras minúsculas, números e _.")
        # Esses nomes já existem no código gerado.
        if nome in nomes or nome in RESERVADOS:
            raise ValueError(f"Nome de função repetido ou reservado: {nome}")
        nomes.add(nome)
        funcoes.append({"peca": peca, "nome": nome,
                        "descricao": descricao or pecas[peca]["descricao"]})
    if not funcoes:
        raise ValueError("Marque pelo menos um item.")
    return {"tipo": tipo, "nome_servidor": nome_servidor, "caminho": str(caminho), "funcoes": funcoes}


def _padrao(peca: str) -> dict:
    return {"peca": peca, "nome": PECAS[peca]["nome"], "descricao": PECAS[peca]["descricao"]}


def propor_local(descricao: str, tipo: str = "pasta") -> list[dict]:
    """Proposta por palavras-chave. Nada sai do computador."""
    texto = descricao.casefold()
    pecas = pecas_de(tipo)
    escolhidas = [p for p, d in pecas.items() if any(pista in texto for pista in d["pistas"])]
    return [_padrao(p) for p in (escolhidas or pecas)]


def _programa_claude() -> str | None:
    """Prefere o programa de verdade ao atalho .cmd, que pode embaralhar aspas."""
    atalho = shutil.which("claude")
    if not atalho:
        return None
    real = Path(atalho).parent / "node_modules/@anthropic-ai/claude-code/bin/claude.exe"
    return str(real) if real.is_file() else atalho


def propor_com_claude(descricao: str, tipo: str = "pasta") -> list[dict]:
    """Pede a proposta ao Claude já instalado. A descrição (e só ela) sai do computador."""
    pecas = pecas_de(tipo)
    programa = _programa_claude()
    if not programa:
        raise ValueError("O Claude não foi encontrado neste computador. Desmarque a opção do Claude.")
    esquema = {
        "type": "object",
        "required": ["funcoes"],
        "properties": {"funcoes": {"type": "array", "items": {
            "type": "object",
            "required": ["peca", "nome", "descricao"],
            "properties": {"peca": {"enum": list(pecas)},
                           "nome": {"type": "string"},
                           "descricao": {"type": "string"}},
        }}},
    }
    catalogo = "; ".join(f"{p}: {d['descricao']}" for p, d in pecas.items())
    pedido = (
        "Escolha, entre estas peças de leitura, as que atendem ao pedido. "
        f"Peças: {catalogo} Para cada uma dê um nome (minúsculas, sem acento, com _) "
        f"e uma descrição curta em português.\n\nPedido do usuário:\n{descricao}"
    )
    # Sem ferramentas e sem conectores: o Claude só responde, não mexe em nada.
    comando = [programa, "-p", "--safe-mode", "--tools", "", "--strict-mcp-config",
               "--no-session-persistence", "--output-format", "json",
               "--json-schema", json.dumps(esquema, separators=(",", ":"))]
    try:
        with tempfile.TemporaryDirectory() as vazia:
            saida = subprocess.run(comando, input=pedido, capture_output=True, text=True,
                                   encoding="utf-8", cwd=vazia, timeout=120)
        resposta = json.loads(saida.stdout)
        if resposta.get("api_error_status") == 401:
            raise ValueError("O Claude deste computador recusou o acesso. Abra o Terminal, digite "
                             "claude, entre na sua conta e tente de novo. Ou desmarque a opção do Claude.")
        return resposta["structured_output"]["funcoes"]
    except (subprocess.TimeoutExpired, json.JSONDecodeError, KeyError, TypeError) as erro:
        raise ValueError("O Claude não respondeu como esperado. "
                         "Tente de novo ou desmarque a opção do Claude.") from erro
