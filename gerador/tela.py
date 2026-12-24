"""Tela: uma página local, aberta no Google Chrome, acessível só neste computador."""
import json
import os
import re
import secrets
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import desenho, ligacoes, testador

RAIZ = Path(__file__).resolve().parent.parent
PAGINA = Path(__file__).with_name("tela.html")
SAIDA = Path(os.environ.get("MCPRO_SERVIDORES") or RAIZ / "servidores")
TOKEN = secrets.token_urlsafe(24)   # impede que outro site dê ordens ao aplicativo

def _janela(titulo: str, pedido: str) -> str:
    """Abre a janela do Windows para escolher pasta ou arquivo."""
    return ("import sys, tkinter, tkinter.filedialog as d;"
            "j = tkinter.Tk(); j.withdraw(); j.attributes('-topmost', True);"
            "sys.stdout.reconfigure(encoding='utf-8');"
            f"print(d.{pedido}(title={titulo!r}))")


JANELAS = {
    "pasta": _janela("Escolha a pasta", "askdirectory"),
    "banco": _janela("Escolha o arquivo do banco de dados", "askopenfilename"),
}


def propor(pedido: dict) -> dict:
    descricao = str(pedido.get("descricao", "")).strip()
    tipo = pedido.get("tipo", "pasta")
    if tipo == "pasta" and not descricao:
        raise ValueError("Escreva o que você quer fazer.")
    propositor = desenho.propor_com_claude if pedido.get("usar_claude") else desenho.propor_local
    return {"funcoes": propositor(descricao, tipo)}


def gerar(pedido: dict, raiz: Path | None = None) -> dict:
    raiz = raiz or SAIDA
    limpo = desenho.validar(pedido)
    destino = raiz / limpo["nome_servidor"]
    anterior = testador.ler_local(destino)
    if anterior and anterior["caminho"] != limpo["caminho"]:
        raise ValueError("Já existe uma ligação com esse nome, para outro lugar. "
                         "Mude o nome em \"Mudar o nome desta ligação\".")
    revisao = anterior.get("revisao", 0) + 1 if anterior else 0
    return testador.criar(limpo, raiz, revisao)


def escolher(pedido: dict) -> dict:
    codigo = JANELAS["banco" if pedido.get("tipo") == "banco" else "pasta"]
    saida = subprocess.run([sys.executable, "-c", codigo],
                           capture_output=True, text=True, encoding="utf-8")
    return {"caminho": saida.stdout.strip()}


def salvas(_pedido: dict) -> dict:
    return {"ligacoes": ligacoes.listar(SAIDA)}


def conferir(pedido: dict) -> dict:
    return ligacoes.conferir(SAIDA, pedido.get("nome_servidor", ""))


def consertar(pedido: dict) -> dict:
    return ligacoes.consertar(SAIDA, pedido.get("nome_servidor", ""), str(pedido.get("caminho", "")))


def instalar(pedido: dict) -> dict:
    """Mostra o pacote no Explorador. Quem instala é a pessoa, dentro do Claude.

    O Claude para Windows não abre .mcpb com duplo clique em todas as instalações.
    """
    nome = str(pedido.get("nome_servidor", ""))
    pacote = SAIDA / nome / f"{nome}.mcpb"
    if not re.fullmatch(r"[a-z][a-z0-9-]{1,40}", nome) or not pacote.is_file():
        raise ValueError("Pacote não encontrado. Gere e teste o servidor de novo.")
    subprocess.Popen(f'explorer /select,"{pacote}"')
    return {"pacote": str(pacote)}


ACOES = {"/api/instalar": instalar, "/api/propor": propor, "/api/gerar": gerar, "/api/escolher": escolher,
         "/api/salvas": salvas, "/api/conferir": conferir, "/api/consertar": consertar}


class Atendente(BaseHTTPRequestHandler):
    def _responder(self, codigo: int, corpo: bytes, tipo: str) -> None:
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(corpo)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(corpo)

    def _json(self, codigo: int, dados: dict) -> None:
        self._responder(codigo, json.dumps(dados).encode(), "application/json")

    def _endereco_certo(self) -> bool:
        return self.headers.get("Host") == f"127.0.0.1:{self.server.server_port}"

    def do_GET(self):
        if not self._endereco_certo() or self.path != "/":
            return self._json(404, {"erro": "Não encontrado."})
        pagina = PAGINA.read_text(encoding="utf-8").replace("__TOKEN__", TOKEN)
        self._responder(200, pagina.encode(), "text/html; charset=utf-8")

    def do_POST(self):
        acao = ACOES.get(self.path)
        chave = self.headers.get("X-Token", "")
        if not (self._endereco_certo() and acao and secrets.compare_digest(chave, TOKEN)):
            return self._json(403, {"erro": "Recusado. Recarregue a página."})
        try:
            tamanho = int(self.headers.get("Content-Length", 0))
            if not 0 <= tamanho <= 100_000:
                raise ValueError("Pedido grande demais.")
            self._json(200, acao(json.loads(self.rfile.read(tamanho) or b"{}")))
        except ValueError as erro:
            self._json(400, {"erro": str(erro)})
        except Exception as erro:
            self._json(500, {"erro": f"Algo falhou: {erro}"})

    def log_message(self, *_):
        pass


def abrir_no_chrome(endereco: str) -> None:
    for base in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
        chrome = Path(os.environ.get(base, ""), "Google/Chrome/Application/chrome.exe")
        if chrome.is_file():
            subprocess.Popen([str(chrome), endereco])
            return
    print("Google Chrome não encontrado. Abra o endereço acima nele.")


def main() -> None:
    porta = int(os.environ.get("GERADOR_PORTA", "0"))   # 0 = porta livre qualquer
    servidor = ThreadingHTTPServer(("127.0.0.1", porta), Atendente)
    endereco = f"http://127.0.0.1:{servidor.server_port}/"
    print(f"Aplicativo aberto em {endereco}\nFeche esta janela para encerrar.", flush=True)
    if "--sem-abrir" not in sys.argv:
        abrir_no_chrome(endereco)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
