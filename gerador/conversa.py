"""Criação por conversa: o Claude pede, o MCPro gera, testa e empacota.

Não instala nada: quem instala o pacote é a pessoa, dentro do Claude. Assim um
texto lido em algum arquivo não consegue dar ao Claude acesso a outro lugar.
"""
import csv
import io
import os
import subprocess
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

from . import desenho, tela

SAIDA = Path(os.environ.get("MCPRO_SERVIDORES") or Path.home() / "MCPro - meus servidores")
INDICE_ALEXANDRIA = "https://raw.githubusercontent.com/gazzire/Alexandria-Biblioteca/main/indice.csv"


_SEM_SERVICO = {"www", "api", "app", "web", "com", "org", "io", "net", "co", "dev", "cloud"}


def _nome_do_servico(alvo: str) -> str:
    """'api.notion.com' -> 'notion'. O índice da Alexandria só guarda link de repositório
    do GitHub (nunca o domínio do serviço), então o cruzamento é por esse nome, não por domínio."""
    partes = [p for p in (urlsplit(alvo).hostname or "").lower().split(".") if p not in _SEM_SERVICO]
    return partes[0] if partes else ""


def consultar_alexandria(alvo: str) -> list[dict]:
    """Para tipo 'api' ou 'site': já existe um MCP ou plugin pronto para esse serviço no
    catálogo da Alexandria? Só leitura, sem chave. Rede fora ou nada achado: lista vazia,
    nunca trava a criação."""
    servico = _nome_do_servico(alvo)
    if not servico:
        return []
    try:
        pedido = urllib.request.Request(INDICE_ALEXANDRIA, headers={"User-Agent": "mcpro"})
        with urllib.request.urlopen(pedido, timeout=10) as resposta:
            texto = resposta.read().decode("utf-8", "replace")
    except (urllib.error.URLError, OSError):
        return []
    achados = [
        {"codigo": linha["codigo"], "titulo": linha["titulo"], "categoria": linha["categoria"], "link": linha["link"]}
        for linha in csv.DictReader(io.StringIO(texto))
        if linha.get("categoria") in ("MCP", "Plugin") and servico in linha.get("titulo", "").lower()
    ]
    return achados[:5]


def criar(tipo: str, alvo: str, nome: str, ignorar_catalogo: bool = False) -> dict:
    if tipo in ("api", "site") and not ignorar_catalogo:
        ja_existe = consultar_alexandria(alvo)
        if ja_existe:
            return {"created": False, "ja_existe": ja_existe,
                    "next_step": ("Something for this address may already exist in the Alexandria catalog "
                                  "(gazzire/Alexandria-Biblioteca) — see 'ja_existe'. Tell the user, with "
                                  "each link, and ask whether to use one of those or build a custom one "
                                  "anyway. To build anyway, call create_mcp again with ignorar_catalogo=true.")}
    funcoes = [{"peca": p, "nome": d["nome"], "descricao": d["descricao"]}
               for p, d in desenho.pecas_de(tipo).items()]
    resposta = tela.gerar({"tipo": tipo, "nome_servidor": nome, "caminho": alvo, "funcoes": funcoes}, SAIDA)
    if not resposta["aprovado"]:
        return {"created": False, "tests": resposta["resultados"]}
    pacote = Path(resposta["destino"]) / f"{nome}.mcpb"
    if os.name == "nt" and not os.environ.get("MCPRO_SEM_JANELA"):
        subprocess.Popen(f'explorer /select,"{pacote}"')     # mostra o arquivo para a pessoa
    return {
        "created": True,
        "package": str(pacote),
        "code": str(pacote.parent / "server.py"),
        "tests": resposta["resultados"],
        "next_step": ("Not installed yet. The person installs it in Claude: Settings > Extensions > "
                      "Advanced settings > Install extension, and picks the package file."),
    }
