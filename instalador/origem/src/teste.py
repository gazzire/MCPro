"""Liga cada conexao instalada e pergunta se esta funcionando.
Uso: teste.py <config do Claude> <arquivo de saida> <nome>..."""
import asyncio
import json
import os
import sys
from pathlib import Path

from fastmcp import Client
from fastmcp.client.transports import StdioTransport


async def testar(c, log):
    transporte = StdioTransport(c["command"], c["args"], env={**os.environ, **c.get("env", {})},
                                keep_alive=False, log_file=log)
    async with Client(transporte, timeout=60) as cliente:
        r = (await cliente.call_tool("check_connection", {})).data
    return bool(r.get("working")), str(r.get("problem") or "")


async def main(config, saida, *nomes):
    ligacoes = json.loads(Path(config).read_text(encoding="utf-8-sig"))["mcpServers"]
    linhas = []
    for nome in nomes:
        try:
            ok, problema = await testar(ligacoes[nome], Path(saida + ".log"))
        except Exception as erro:  # qualquer falha vira uma linha para a pessoa ler
            ok, problema = False, str(erro)
        linhas.append(f"{nome}|{int(ok)}|{' '.join(problema.split())[:200]}")
    Path(saida).write_text("\n".join(linhas), encoding="utf-8")


if __name__ == "__main__":
    asyncio.run(main(*sys.argv[1:]))
