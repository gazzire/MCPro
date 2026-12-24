"""Instalador: junta o servidor testado num pacote de um toque do Claude (.mcpb).

O pacote é um arquivo compactado. No tipo "uv", quem cuida do Python e do
FastMCP é o próprio Claude, a partir do pyproject.toml.
"""
import json
import zipfile
from pathlib import Path

from .construtor import modulo, modulos, nomes

FASTMCP = "fastmcp==4.2.11"   # a mesma versão usada nos testes

# O que o leitor de pastas precisa além do FastMCP
DA_PASTA = [linha for linha in (Path(__file__).parent.parent / "requirements.txt")
            .read_text(encoding="utf-8").splitlines() if linha and not linha.startswith("fastmcp")]


def empacotar(desenho: dict, destino: Path, revisao: int = 0) -> Path:
    """Cria o .mcpb dentro de destino. A revisão sobe a cada conserto, para o Claude atualizar."""
    nome = desenho["nome_servidor"]
    versao = f"0.1.{revisao}"
    o_que = {"banco": "o banco de dados", "api": "a API", "site": "o site"}.get(desenho["tipo"], "a pasta")
    manifesto = {
        "manifest_version": "0.4",
        "name": nome,
        "display_name": nome,
        "version": versao,
        "description": f"Só lê {o_que} {desenho['caminho']}. Não grava, não apaga e não envia nada.",
        "author": {"name": "MCPro"},
        "server": {
            "type": "uv",
            "entry_point": "src/server.py",
            "mcp_config": {"command": "uv",
                           "args": ["run", "--directory", "${__dirname}", "src/server.py"]},
        },
        "tools": [{"name": nome_, "description": descricao} for nome_, descricao in nomes(desenho["funcoes"])],
        "compatibility": {"platforms": ["win32", "darwin"], "runtimes": {"python": ">=3.12"}},
    }
    dependencias = [FASTMCP] + {"pasta": DA_PASTA, "site": ["lxml"]}.get(desenho["tipo"], [])
    projeto = (f'[project]\nname = "{nome}"\nversion = "{versao}"\n'
               f'requires-python = ">=3.12"\ndependencies = {json.dumps(dependencias)}\n')

    pacote = destino / f"{nome}.mcpb"
    with zipfile.ZipFile(pacote, "w", zipfile.ZIP_DEFLATED) as arquivo:
        arquivo.writestr("manifest.json", json.dumps(manifesto, ensure_ascii=False, indent=2))
        arquivo.writestr("pyproject.toml", projeto)
        arquivo.write(destino / "server.py", "src/server.py")
        for peca in modulos(desenho):
            arquivo.write(destino / f"{peca}.py", f"src/{peca}.py")
    return pacote
