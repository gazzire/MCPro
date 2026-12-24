"""Criação por conversa: o Claude pede, o MCPro gera, testa e empacota.

Não instala nada: quem instala o pacote é a pessoa, dentro do Claude. Assim um
texto lido em algum arquivo não consegue dar ao Claude acesso a outro lugar.
"""
import os
import subprocess
from pathlib import Path

from . import desenho, tela

SAIDA = Path(os.environ.get("MCPRO_SERVIDORES") or Path.home() / "MCPro - meus servidores")


def criar(tipo: str, alvo: str, nome: str) -> dict:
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
