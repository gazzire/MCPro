"""Consulta a uma API de um site. Só faz pedidos GET, sempre ao mesmo endereço."""
import os
import urllib.error
import urllib.request
from urllib.parse import unquote, urlencode, urlsplit

LIMITE_BYTES = 200_000


class _SemDesvio(urllib.request.HTTPRedirectHandler):
    """Só segue redirecionamento dentro do mesmo endereço: nada vai parar em outro site."""

    def redirect_request(self, pedido, resposta, codigo, motivo, cabecalhos, novo):
        antes, depois = urlsplit(pedido.full_url), urlsplit(novo)
        if (antes.scheme, antes.netloc) != (depois.scheme, depois.netloc):
            return None
        return super().redirect_request(pedido, resposta, codigo, motivo, cabecalhos, novo)


def base(endereco: str) -> str:
    url = urlsplit(endereco)
    local = url.hostname in ("localhost", "127.0.0.1", "::1")
    if not url.hostname or url.username or url.query or url.scheme not in (("http", "https") if local else ("https",)):
        raise ValueError("Use um endereço que comece com https://, sem senha nem '?'.")
    return endereco.rstrip("/")


def pagina(endereco: str, caminho: str = "") -> dict:
    """Abre uma página do site liberado e devolve só o texto visível."""
    from lxml import etree, html

    resposta = pedir(endereco, caminho)
    bruto = resposta["conteudo"]
    if "<" in bruto:
        arvore = html.fromstring(bruto.encode("utf-8"), parser=html.HTMLParser(encoding="utf-8"))
        links = [f"{(a.text_content() or '').strip()[:80]} -> {a.get('href')}" for a in arvore.iter("a") if a.get("href")]
        etree.strip_elements(arvore, "script", "style", "head", with_tail=False)
        for no in arvore.iter("p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4"):
            no.tail = "\n" + (no.tail or "")
        linhas = (linha.strip() for linha in arvore.text_content().splitlines())
        resposta["conteudo"] = "\n".join(linha for linha in linhas if linha)
        resposta["links"] = links[:100]
    return resposta


def pedir(endereco: str, caminho: str = "", parametros: dict | None = None) -> dict:
    raiz = base(endereco)
    caminho = caminho.strip().lstrip("/")
    partes = urlsplit(caminho)
    if partes.scheme or partes.netloc or "\\" in caminho or ".." in unquote(partes.path).split("/"):
        raise ValueError("Informe só o caminho dentro da API liberada.")
    url = f"{raiz}/{caminho}" if caminho else raiz
    if parametros:
        url += ("&" if "?" in url else "?") + urlencode(parametros, doseq=True)
    pedido = urllib.request.Request(url, method="GET",
                                    headers={"Accept": "application/json", "User-Agent": "MCPro"})
    chave = os.environ.get("MCPRO_SENHA", "")
    if chave and not chave.startswith("${"):
        pedido.add_unredirected_header("Authorization", f"Bearer {chave}")
    try:
        with urllib.request.build_opener(_SemDesvio).open(pedido, timeout=20) as resposta:
            dados, estado = resposta.read(LIMITE_BYTES + 1), resposta.status
    except urllib.error.HTTPError as erro:
        dados, estado = erro.read(2000), erro.code
    except urllib.error.URLError as erro:
        raise ValueError(f"Não consegui falar com a API: {erro.reason}") from erro
    return {"estado": estado, "conteudo": dados[:LIMITE_BYTES].decode("utf-8", errors="replace"),
            "texto_cortado": len(dados) > LIMITE_BYTES}
