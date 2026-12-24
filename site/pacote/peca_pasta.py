"""Peça testada: leitura de uma pasta do computador.

Só lê. Nada aqui grava, apaga ou envia. Toda função recebe a pasta liberada
(a "raiz") e nunca sai dela.
"""
import io
import itertools
import os
import posixpath
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

try:
    import peca_ocr
except ImportError:     # dentro do gerador, a peça é parte do pacote
    from . import peca_ocr
try:
    import peca_audio
except ImportError:
    from . import peca_audio
try:
    import peca_formatos
except ImportError:
    from . import peca_formatos

LIMITE_ARQUIVOS = 5000
LIMITE_LEITURA = 100_000          # caracteres devolvidos por parte
LIMITE_TOTAL = 5_000_000          # caracteres tirados de um arquivo (50 partes)
LIMITE_BUSCA = 2_000_000          # bytes examinados por arquivo na busca
LIMITE_RESULTADOS = 30
LIMITE_PAGINAS_OCR = 300            # páginas escaneadas lidas por arquivo
FOTOS = (".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".tif", ".tiff")
SEGUNDOS_OCR_NA_BUSCA = 40
LIMITE_ANEXO = 30_000_000           # bytes de um e-mail ou anexo

# Arquivos que costumam guardar chave ou senha ficam sempre de fora.
FINAIS_SECRETOS = (".pem", ".key", ".pfx", ".p12", ".kdbx")


def _escondido(nome: str) -> bool:
    baixo = nome.lower()
    return baixo.startswith(".") or baixo.endswith(FINAIS_SECRETOS)


def _dentro(raiz: Path, relativo: str) -> Path:
    """Devolve o caminho completo, recusando tudo que fuja da pasta liberada."""
    raiz = raiz.resolve()
    alvo = (raiz / relativo).resolve()
    if not alvo.is_relative_to(raiz):
        raise ValueError("Esse caminho está fora da pasta liberada.")
    if any(_escondido(parte) for parte in alvo.relative_to(raiz).parts):
        raise ValueError("Arquivo protegido: pode conter chave ou senha.")
    return alvo


def _arquivos(raiz: Path):
    """Percorre os arquivos visíveis, sem seguir atalhos para fora da pasta."""
    raiz = raiz.resolve()
    for atual, pastas, nomes in os.walk(raiz):
        pastas[:] = sorted(
            p for p in pastas
            if not _escondido(p)
            and not os.path.islink(os.path.join(atual, p))
            and not os.path.isjunction(os.path.join(atual, p))
        )
        for nome in sorted(nomes):
            caminho = Path(atual, nome)
            if not _escondido(nome) and caminho.resolve().is_relative_to(raiz):
                yield caminho


def _pdf(caminho: Path, limite: int) -> str:
    """Página sem texto (escaneada) passa pelo OCR."""
    import pypdfium2
    from pypdf import PdfReader

    partes, total, lidas, imagens = [], 0, 0, None
    dados = caminho if isinstance(caminho, Path) else caminho.getvalue()
    try:
        for numero, pagina in enumerate(PdfReader(caminho).pages):
            texto = pagina.extract_text() or ""
            if not texto.strip() and lidas < LIMITE_PAGINAS_OCR and not peca_ocr.sem_tempo():
                imagens = imagens or pypdfium2.PdfDocument(dados)
                folha = imagens[numero]
                escala = min(2500 / max(folha.get_size()), 4)
                texto = peca_ocr.ler_imagem(folha.render(scale=escala).to_pil())
                lidas += 1
            partes.append(texto)
            total += len(texto)
            if total > limite:
                break
    finally:
        if imagens:
            imagens.close()
    return "\n".join(partes).strip()


def _letras(valor) -> str:
    """Texto de EXIF ou IPTC chega em bytes ou com os acentos trocados."""
    if isinstance(valor, bytes):
        try:
            valor = valor.decode("utf-8")
        except UnicodeDecodeError:
            valor = valor.decode("cp1252", errors="replace")
    else:
        try:
            valor = str(valor).encode("latin-1").decode("utf-8")
        except UnicodeError:
            valor = str(valor)
    return valor.replace("\x00", "").strip()


def _xmp(foto) -> dict:
    """Metadados XMP (os que o Bridge, o Lightroom e o Photoshop gravam)."""
    from lxml import etree

    bruto = foto.info.get("xmp") or foto.info.get("XML:com.adobe.xmp")
    if not bruto:
        return {}
    if isinstance(bruto, str):
        bruto = bruto.encode("utf-8")
    leitor = etree.XMLParser(resolve_entities=False, no_network=True, recover=True)
    raiz = etree.fromstring(bruto.strip(b"\x00 \n"), leitor)
    if raiz is None:
        return {}
    campos = {}
    for no in raiz.iter("{*}*"):
        nome = etree.QName(no).localname
        if nome == "Description":   # campos curtos podem vir como atributos
            for chave, valor in no.attrib.items():
                campos.setdefault(etree.QName(chave).localname, valor.strip())
            continue
        itens = [li.text.strip() for li in no.iter("{*}li") if li.text and li.text.strip()]
        valor = "; ".join(itens) or (no.text or "").strip()
        if valor:
            campos.setdefault(nome, valor)
    return campos


def _metadados(foto) -> str:
    """Título, descrição, autor, data, câmera e local gravados na foto."""
    from PIL import IptcImagePlugin

    def tentar(leitura, vazio):
        try:
            return leitura() or vazio
        except Exception:   # metadado estragado não impede a leitura da foto
            return vazio

    exif = tentar(foto.getexif, {})
    detalhe = tentar(lambda: exif.get_ifd(0x8769), {})
    gps = tentar(lambda: exif.get_ifd(0x8825), {})
    iptc = tentar(lambda: IptcImagePlugin.getiptcinfo(foto), {})
    xmp = tentar(lambda: _xmp(foto), {})

    def i(numero):
        valor = iptc.get((2, numero))
        if isinstance(valor, list):
            return "; ".join(_letras(v) for v in valor)
        return _letras(valor) if valor else ""

    def e(tabela, numero):
        return _letras(tabela[numero]) if tabela.get(numero) else ""

    def local() -> str:
        def graus(valor, lado):
            g, m, s = (float(v) for v in valor)
            return (g + m / 60 + s / 3600) * (-1 if lado in ("S", "W") else 1)

        return f"{graus(gps[2], gps.get(1)):.6f}, {graus(gps[4], gps.get(3)):.6f}" if 2 in gps and 4 in gps else ""

    campos = (
        ("Tamanho", f"{foto.width} x {foto.height} px"),
        ("Título", xmp.get("title") or i(5)),
        ("Legenda ou descrição", xmp.get("description") or i(120) or e(exif, 270)),
        ("Texto alternativo gravado", xmp.get("AltTextAccessibility")),
        ("Palavras-chave", xmp.get("subject") or i(25)),
        ("Autor", xmp.get("creator") or i(80) or e(exif, 315)),
        ("Direitos", xmp.get("rights") or i(116) or e(exif, 33432)),
        ("Cidade", xmp.get("City") or i(90)),
        ("País", xmp.get("Country") or i(101)),
        ("Data da foto", re.sub(r"^(\d{4}):(\d\d):(\d\d)", r"\3/\2/\1", e(detalhe, 36867) or xmp.get("DateCreated") or e(exif, 306))),
        ("Câmera", " ".join(x for x in (e(exif, 271), e(exif, 272)) if x)),
        ("Local (GPS)", tentar(local, "")),
    )
    return "\n".join(f"{nome}: {valor}" for nome, valor in campos if valor)


def _foto(caminho: Path, limite: int) -> str:
    """Foto: primeiro os metadados, depois o texto que aparece nela."""
    from PIL import Image

    textos = []
    with Image.open(caminho) as foto:
        dados = _metadados(foto)
        try:
            for numero in range(min(getattr(foto, "n_frames", 1), LIMITE_PAGINAS_OCR)):
                if peca_ocr.sem_tempo():
                    break
                foto.seek(numero)
                textos.append(peca_ocr.ler_imagem(foto))
                if foto.format == "GIF":
                    break
        except Exception:   # sem OCR, os metadados continuam valendo
            textos.append("(não foi possível fazer OCR)")
    texto = _juntar(textos, limite)
    return f"## Metadados da foto\n{dados}" + (f"\n## Texto na imagem (OCR)\n{texto}" if texto else "")


def _word(caminho: Path, limite: int) -> str:
    from docx import Document
    import zipfile

    from docx.table import Table

    partes, total = [], 0
    for bloco in Document(str(caminho) if isinstance(caminho, Path) else caminho).iter_inner_content():
        if isinstance(bloco, Table):
            linhas = [" | ".join(c.text for c in linha.cells) for linha in bloco.rows]
        else:
            linhas = [bloco.text]
        partes.extend(linhas)
        total += sum(len(t) for t in linhas)
        if total > limite:
            break
    with zipfile.ZipFile(caminho) as pacote:
        partes.extend(_graficos(pacote))
    return "\n".join(partes).strip()


def _xml(pacote, nome: str):
    """Abre um XML de dentro de um zip, recusando partes gigantes."""
    from lxml import etree

    if pacote.getinfo(nome).file_size > 50_000_000:
        raise ValueError("Parte grande demais.")
    leitor = etree.XMLParser(resolve_entities=False, no_network=True)
    return etree.fromstring(pacote.read(nome), leitor)


def _juntar(blocos, limite: int) -> str:
    """Junta os blocos de texto e para quando passa do limite."""
    partes, total = [], 0
    for bloco in blocos:
        bloco = bloco.strip()
        if bloco:
            partes.append(bloco)
            total += len(bloco)
        if total > limite:
            break
    return "\n".join(partes)


def _graficos(pacote):
    """Os números de cada gráfico ficam guardados no próprio arquivo do Office."""
    nomes = [n for n in pacote.namelist() if re.search(r"/charts/chart\d*\.xml$", n)]
    for numero, nome in enumerate(sorted(nomes, key=_ordem), 1):
        grafico = _xml(pacote, nome)
        titulo = "".join(t.text or "" for no in grafico.iter("{*}title") for t in no.iter("{*}t"))
        linhas = [f"## Gráfico {numero}: {titulo}".rstrip(": ")]
        for serie in grafico.iter("{*}ser"):
            def pontos(*marcas):
                for marca in marcas:
                    no = serie.find("{*}" + marca)
                    if no is not None:
                        return {p.get("idx"): p.findtext("{*}v") or "" for p in no.iter("{*}pt")}
                return {}

            rotulo = " ".join(v.text or "" for no in serie.findall("{*}tx") for v in no.iter("{*}v"))
            categorias, valores = pontos("cat", "xVal"), pontos("val", "yVal")
            dados = "; ".join(f"{categorias.get(i, i)} = {v}" for i, v in valores.items())
            origem = ", ".join(f.text or "" for f in serie.iter("{*}f"))
            linhas.append(f"{rotulo or 'Série'}: {dados or 'números nas células ' + origem}")
        yield "\n".join(linhas)


def _ordem(nome: str) -> list:
    """Ordena "imagem2" antes de "imagem10"."""
    return [int(p) if p.isdigit() else p for p in re.split(r"(\d+)", nome)]


def _idml(caminho: Path, limite: int) -> str:
    """IDML (InDesign) é um zip de XML: o texto fica nas "stories"."""
    import zipfile

    def blocos(pacote):
        for item in _xml(pacote, "designmap.xml").iter("{*}Story"):
            if item.get("src"):
                nos = _xml(pacote, item.get("src")).iter("Content", "Br")
                texto = "".join("\n" if no.tag == "Br" else "".join(no.itertext()) for no in nos)
                yield texto.replace("\u2028", "\n")

    with zipfile.ZipFile(caminho) as pacote:
        return _juntar(blocos(pacote), limite)


def _relacoes(pacote, parte: str) -> dict:
    """Arquivos do Office ligam as partes por um código: devolve código -> caminho."""
    pasta, nome = posixpath.split(parte)
    ligacoes = _xml(pacote, f"{pasta}/_rels/{nome}.rels")
    return {
        r.get("Id"): posixpath.normpath(posixpath.join("/" + pasta, r.get("Target"))).lstrip("/")
        for r in ligacoes.iter("{*}Relationship")
    }


ID_RELACAO = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"


def _numero(valor: str, formato: str, inicio) -> str:
    """Mostra o número como a planilha mostra: data, porcentagem ou dinheiro."""
    from datetime import timedelta

    try:
        numero = float(valor)
    except ValueError:
        return valor
    positivo = formato.split(";")[0]
    moeda = re.search(r"R\$|US\$|€|£|\$", re.sub(r"\[\$([^-\]]*)[^\]]*\]", r"\1", positivo))
    limpo = re.sub(r'"[^"]*"|\[[^\]]*\]|\\.|_.|\*.', "", positivo.lower())
    casas = re.search(r"\.(0+)", limpo)
    casas = len(casas.group(1)) if casas else 0

    def br(n: float, c: int) -> str:
        return f"{n:,.{c}f}".translate(str.maketrans(",.", ".,"))

    if "%" in limpo:
        return br(numero * 100, casas) + "%"
    if moeda:
        return f"{'-' if numero < 0 else ''}{moeda.group()} {br(abs(numero), casas)}"
    if re.search("[dy]", limpo):
        data = inicio + timedelta(days=numero)
        hora = " %H:%M" if (data.hour, data.minute) != (0, 0) else ""
        return data.strftime("%d/%m/%Y" + hora)
    return valor


def _excel(caminho: Path, limite: int) -> str:
    import zipfile
    from datetime import datetime

    def blocos(pacote):
        nomes = set(pacote.namelist())
        textos = []
        if "xl/sharedStrings.xml" in nomes:
            for si in _xml(pacote, "xl/sharedStrings.xml").iter("{*}si"):
                textos.append("".join(t.text or "" for t in si.iter("{*}t")
                                      if not t.getparent().tag.endswith("}rPh")))
        formatos = []   # formato de cada estilo de célula
        if "xl/styles.xml" in nomes:
            estilos = _xml(pacote, "xl/styles.xml")
            codigos = {str(n): c for n, c in ((9, "0%"), (10, "0.00%"), (14, "d"), (15, "d"), (16, "d"), (17, "y"), (22, "d"))}
            codigos.update({n.get("numFmtId"): n.get("formatCode", "") for n in estilos.iter("{*}numFmt")})
            for lista in estilos.iter("{*}cellXfs"):
                formatos = [codigos.get(xf.get("numFmtId"), "") for xf in lista]
        livro = _xml(pacote, "xl/workbook.xml")
        inicio = datetime(1899, 12, 30)
        if any(p.get("date1904") in ("1", "true") for p in livro.iter("{*}workbookPr")):
            inicio = datetime(1904, 1, 1)
        relacoes = _relacoes(pacote, "xl/workbook.xml")
        for aba in livro.iter("{*}sheet"):
            yield f"## Planilha: {aba.get('name')}"
            for linha in _xml(pacote, relacoes[aba.get(ID_RELACAO)]).iter("{*}row"):
                celulas = []
                for c in linha.iter("{*}c"):
                    tipo = c.get("t")
                    if tipo == "inlineStr":
                        valor = "".join(t.text or "" for t in c.iter("{*}t"))
                    else:
                        valor = c.findtext("{*}v") or ""
                        if valor and tipo == "s":
                            valor = textos[int(valor)]
                        elif valor and tipo == "b":
                            valor = "VERDADEIRO" if valor == "1" else "FALSO"
                        elif valor and tipo in (None, "n"):
                            estilo = int(c.get("s", "0"))
                            valor = _numero(valor, formatos[estilo] if estilo < len(formatos) else "", inicio)
                    formula = c.find("{*}f")
                    if formula is not None:
                        conta = f"={formula.text}" if formula.text else "fórmula repetida"
                        valor = f"{valor} ({conta})".strip()
                    if valor:
                        celulas.append(f"{c.get('r', '')}: {valor}")
                yield " | ".join(celulas)

    with zipfile.ZipFile(caminho) as pacote:
        return _juntar(itertools.chain(blocos(pacote), _graficos(pacote)), limite)


def _paragrafos(raiz) -> str:
    return "\n".join("".join(t.text or "" for t in p.iter("{*}t")) for p in raiz.iter("{*}p"))


def _powerpoint(caminho: Path, limite: int) -> str:
    import zipfile

    def blocos(pacote):
        relacoes = _relacoes(pacote, "ppt/presentation.xml")
        lista = _xml(pacote, "ppt/presentation.xml").iter("{*}sldId")
        for numero, item in enumerate(lista, 1):
            texto = _paragrafos(_xml(pacote, relacoes[item.get(ID_RELACAO)]))
            yield f"## Slide {numero}\n{texto}"

    with zipfile.ZipFile(caminho) as pacote:
        return _juntar(itertools.chain(blocos(pacote), _graficos(pacote)), limite)


def _sem_marcas(dados) -> str:
    """Texto visível de um HTML."""
    from lxml import etree, html

    if not dados.strip():
        return ""
    leitor = None
    if isinstance(dados, bytes):
        try:    # sem isto, página em UTF-8 sem aviso sai com os acentos trocados
            dados.decode("utf-8")
            leitor = html.HTMLParser(encoding="utf-8")
        except UnicodeDecodeError:
            pass
    pagina = html.fromstring(dados, parser=leitor)
    etree.strip_elements(pagina, "script", "style", "head", with_tail=False)
    for no in pagina.iter("p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6"):
        no.tail = "\n" + (no.tail or "")
    linhas = (linha.strip() for linha in pagina.text_content().splitlines())
    return "\n".join(linha for linha in linhas if linha)


def _epub(caminho: Path, limite: int) -> str:
    import zipfile
    from urllib.parse import unquote

    def blocos(pacote):
        opf = next(_xml(pacote, "META-INF/container.xml").iter("{*}rootfile")).get("full-path")
        livro = _xml(pacote, opf)
        itens = {i.get("id"): i.get("href") for i in livro.iter("{*}item")}
        for ref in livro.iter("{*}itemref"):
            nome = posixpath.normpath(posixpath.join(posixpath.dirname(opf), unquote(itens[ref.get("idref")])))
            if pacote.getinfo(nome).file_size <= 50_000_000:
                yield _sem_marcas(pacote.read(nome))

    with zipfile.ZipFile(caminho) as pacote:
        if "META-INF/encryption.xml" in pacote.namelist():
            protegido = _xml(pacote, "META-INF/encryption.xml")
            # fontes embaralhadas são comuns; texto cifrado é que impede a leitura
            if any("html" in r.get("URI", "") for r in protegido.iter("{*}CipherReference")):
                return ""
        return _juntar(blocos(pacote), limite)


def _libreoffice(caminho: Path, limite: int) -> str:
    """ODT, ODS e ODP: todos guardam o texto em content.xml."""
    import zipfile

    def texto(no) -> str:
        partes = [no.text or ""]
        for filho in no:
            nome = filho.tag.rsplit("}", 1)[-1] if isinstance(filho.tag, str) else ""
            if nome == "s":
                partes.append(" ")
            elif nome == "tab":
                partes.append("\t")
            elif nome == "line-break":
                partes.append("\n")
            elif nome:
                partes.append(texto(filho))
            partes.append(filho.tail or "")
        return "".join(partes)

    def blocos(no):
        for filho in no:
            nome = filho.tag.rsplit("}", 1)[-1] if isinstance(filho.tag, str) else ""
            if nome in ("p", "h"):
                yield texto(filho)
            elif nome == "table-row":
                celulas = (" ".join(blocos(c)) for c in filho)
                yield " | ".join(c for c in celulas if c)
            else:
                if nome == "table":
                    yield "## " + next((v for k, v in filho.attrib.items() if k.endswith("}name")), "Tabela")
                yield from blocos(filho)

    with zipfile.ZipFile(caminho) as pacote:
        return _juntar(blocos(_xml(pacote, "content.xml")), limite)


def _email(caminho: Path, limite: int) -> str:
    from email import message_from_bytes, policy

    dados = _bytes(caminho, LIMITE_ANEXO + 1)
    if len(dados) > LIMITE_ANEXO:
        return ""
    return _carta(message_from_bytes(dados, policy=policy.default), limite, 0)


def _carta(carta, limite: int, nivel: int) -> str:
    partes = [
        f"{rotulo}: {carta[campo]}"
        for campo, rotulo in (("From", "De"), ("To", "Para"), ("Cc", "Cópia"), ("Date", "Data"), ("Subject", "Assunto"))
        if carta[campo]
    ]
    corpo = carta.get_body(preferencelist=("plain", "html"))
    if corpo:
        conteudo = corpo.get_content()
        partes.append(_sem_marcas(conteudo) if corpo.get_content_subtype() == "html" else conteudo)
    for anexo in carta.iter_attachments():
        nome = anexo.get_filename() or "sem nome"
        texto = None
        try:
            if anexo.get_content_type() == "message/rfc822":
                if nivel < 2:
                    texto = _carta(anexo.get_content(), limite, nivel + 1)
            elif not _escondido(nome):
                dados = anexo.get_payload(decode=True) or b""
                texto = _anexo(Path(nome).suffix.lower(), dados, limite, nivel)
        except Exception:   # um anexo estragado não derruba o e-mail
            texto = None
        partes.append(f"## Anexo: {nome}\n{texto or '(não foi possível ler o texto)'}")
    return _juntar(partes, limite)


def _anexo(final: str, dados: bytes, limite: int, nivel: int) -> str | None:
    """Lê o anexo direto da memória: nada é gravado no computador."""
    if len(dados) > LIMITE_ANEXO:
        return None
    if final == ".eml":
        from email import message_from_bytes, policy

        return _carta(message_from_bytes(dados, policy=policy.default), limite, nivel + 1) if nivel < 2 else None
    extrair = DOCUMENTOS.get(final)
    if extrair:
        return extrair(io.BytesIO(dados), limite) or None
    return _decodificar(dados)


def _html(caminho: Path, limite: int) -> str:
    """Página salva da web: só o texto visível, sem o código."""
    dados = caminho.getvalue() if isinstance(caminho, io.BytesIO) else _bytes(caminho, LIMITE_ANEXO)
    return _sem_marcas(dados)[:limite + 1]


def _rtf(caminho: Path, limite: int) -> str:
    from striprtf.striprtf import rtf_to_text

    dados = caminho.getvalue() if isinstance(caminho, io.BytesIO) else _bytes(caminho, LIMITE_ANEXO)
    return rtf_to_text(dados.decode("latin-1"), errors="ignore").strip()[:limite + 1]


def _campo(ole, pasta: list, codigo: str) -> str:
    """Um texto de dentro de um .msg (001F é Unicode, 001E é o formato antigo)."""
    for final, formato in (("001F", "utf-16-le"), ("001E", "cp1252")):
        nome = pasta + [f"__substg1.0_{codigo}{final}"]
        if ole.exists(nome):
            return ole.openstream(nome).read().decode(formato, errors="replace").replace("\x00", "").strip()
    return ""


def _mensagem(ole, limite: int) -> str:
    partes = [f"{rotulo}: {valor}" for rotulo, codigo in
              (("De", "0C1A"), ("Para", "0E04"), ("Cópia", "0E03"), ("Assunto", "0037"))
              if (valor := _campo(ole, [], codigo))]
    corpo = _campo(ole, [], "1000")
    if not corpo and ole.exists(["__substg1.0_10130102"]):
        corpo = _sem_marcas(ole.openstream(["__substg1.0_10130102"]).read())
    partes.append(corpo)
    anexos = sorted({item[0] for item in ole.listdir() if item[0].startswith("__attach_version1.0_")})
    for pasta in anexos:
        nome = _campo(ole, [pasta], "3707") or _campo(ole, [pasta], "3704") or "sem nome"
        dados, texto = [pasta, "__substg1.0_37010102"], None
        try:
            if not _escondido(nome) and ole.exists(dados) and ole.get_size(dados) <= LIMITE_ANEXO:
                texto = _anexo(Path(nome).suffix.lower(), ole.openstream(dados).read(), limite, 1)
        except Exception:
            texto = None
        partes.append(f"## Anexo: {nome}\n{texto or '(não foi possível ler o texto)'}")
    return _juntar(partes, limite)


def _outlook(caminho: Path, limite: int) -> str:
    import olefile

    with olefile.OleFileIO(caminho) as ole:
        return _mensagem(ole, limite)


def _compactado(caminho: Path, limite: int) -> str:
    """ZIP: lista o conteúdo e lê cada arquivo na memória, sem extrair no disco."""
    import zipfile

    def blocos(pacote):
        itens = [i for i in pacote.infolist()
                 if not i.is_dir() and not any(_escondido(p) for p in i.filename.split("/") if p != "..")]
        yield "## Arquivos dentro do ZIP\n" + "\n".join(i.filename for i in itens[:1000])
        gasto = 0
        for item in itens[:200]:
            final = Path(item.filename).suffix.lower()
            if (item.flag_bits & 1 or final in peca_audio.SONS or final == ".zip" or item.file_size > LIMITE_ANEXO):
                continue
            gasto += item.file_size
            if gasto > 200_000_000:
                break
            try:
                texto = _anexo(final, pacote.read(item), limite, 1)
            except Exception:
                texto = None
            if texto:
                yield f"## {item.filename}\n{texto}"

    with zipfile.ZipFile(caminho) as pacote:
        return _juntar(blocos(pacote), limite)


def _outro_compactado(caminho: Path, limite: int, final: str) -> str:
    """.7z e .rar: lista o conteúdo e lê cada arquivo na memória, como no ZIP."""
    def visivel(nome):
        return not any(_escondido(p) for p in nome.replace("\\", "/").split("/") if p != "..")

    def aceitar(nome, tamanho):
        extensao = Path(nome).suffix.lower()
        return visivel(nome) and extensao not in peca_audio.SONS and extensao not in (".zip", ".7z", ".rar")

    nomes, conteudo = peca_formatos.abrir_compactado(caminho, final, aceitar, LIMITE_ANEXO)

    def blocos():
        yield f"## Arquivos dentro do {final[1:].upper()}\n" + "\n".join([n for n in nomes if visivel(n)][:1000])
        for nome, dados in conteudo:
            try:
                texto = _anexo(Path(nome).suffix.lower(), dados, limite, 1)
            except Exception:
                texto = None
            if texto:
                yield f"## {nome}\n{texto}"

    return _juntar(blocos(), limite)


def _mobi(caminho: Path, limite: int) -> str:
    return _sem_marcas(peca_formatos.mobi(caminho, limite).encode("utf-8"))[:limite + 1]


def _bytes(fonte, maximo: int) -> bytes:
    with open(fonte, "rb") as arquivo:
        return arquivo.read(maximo)


def _decodificar(dados: bytes) -> str | None:
    if b"\x00" in dados:
        return None
    try:
        return dados.decode("utf-8-sig")
    except UnicodeDecodeError:
        return dados.decode("cp1252", errors="replace")


DOCUMENTOS = {
    ".pdf": _pdf, ".docx": _word, ".idml": _idml,
    ".xlsx": _excel, ".xlsm": _excel, ".xls": peca_formatos.excel_antigo, ".doc": peca_formatos.word_antigo, ".ppt": peca_formatos.powerpoint_antigo,
    ".pptx": _powerpoint,
    ".eml": _email, ".epub": _epub,
    ".msg": _outlook, ".rtf": _rtf, ".mobi": _mobi, ".zip": _compactado,
    ".7z": lambda c, l: _outro_compactado(c, l, ".7z"), ".rar": lambda c, l: _outro_compactado(c, l, ".rar"),
    ".html": _html, ".htm": _html,
    ".odt": _libreoffice, ".ods": _libreoffice, ".odp": _libreoffice,
    **dict.fromkeys(FOTOS, _foto),
}


@lru_cache(maxsize=16)
def _guardado(caminho: Path, limite: int, versao: tuple) -> str | None:
    return _texto(caminho, limite)


def _texto(caminho: Path, limite: int) -> str | None:
    """Lê um arquivo de texto ou documento. Devolve None se não der para tirar texto."""
    if caminho.suffix.lower() in peca_audio.SONS:
        return peca_audio.pronto(caminho)
    extrair = DOCUMENTOS.get(caminho.suffix.lower())
    if extrair:
        try:
            return extrair(caminho, limite) or None
        except Exception:   # arquivo com senha, estragado ou fora do padrão
            return None
    return _decodificar(_bytes(caminho, limite))


def _simples(texto: str) -> str:
    """Tira acentos e maiúsculas, para a busca achar "relatorio" em "Relatório"."""
    normal = unicodedata.normalize("NFKD", texto.casefold())
    return "".join(c for c in normal if not unicodedata.combining(c))


def listar(raiz: Path) -> dict:
    raiz = raiz.resolve()
    nomes = []
    for caminho in _arquivos(raiz):
        if len(nomes) == LIMITE_ARQUIVOS:
            return {"arquivos": nomes, "lista_incompleta": True}
        nomes.append(caminho.relative_to(raiz).as_posix())
    return {"arquivos": nomes, "lista_incompleta": False}


def ler(raiz: Path, arquivo: str, parte: int = 1) -> dict:
    alvo = _dentro(raiz, arquivo)
    if not alvo.is_file():
        raise ValueError("Arquivo não encontrado.")
    peca_ocr.prazo(None)
    info = alvo.stat()
    if alvo.suffix.lower() in peca_audio.SONS:
        texto, acabou = peca_audio.transcrever(alvo)
        if not acabou:
            return {"conteudo": texto, "em_andamento": True, "parte": 1, "total_de_partes": 1, "texto_cortado": False}
    else:
        texto = _guardado(alvo, LIMITE_TOTAL + 1, (info.st_mtime_ns, info.st_size))
    if texto is None:
        raise ValueError(
            "Não consegui tirar texto deste arquivo. Se for foto ou desenho sem letras, use view_file. "
            "Arquivo com senha não abre."
        )
    cortado = len(texto) > LIMITE_TOTAL
    texto = texto[:LIMITE_TOTAL]
    total = max(1, -(-len(texto) // LIMITE_LEITURA))
    if not 1 <= parte <= total:
        raise ValueError(f"Este arquivo tem {total} parte(s).")
    return {
        "conteudo": texto[(parte - 1) * LIMITE_LEITURA:parte * LIMITE_LEITURA],
        "parte": parte,
        "total_de_partes": total,
        "texto_cortado": cortado,
    }


def buscar(raiz: Path, assunto: str) -> dict:
    raiz = raiz.resolve()
    palavras = _simples(assunto).split()
    if not palavras:
        raise ValueError("Diga o que procurar.")
    achados = []
    peca_ocr.prazo(SEGUNDOS_OCR_NA_BUSCA)
    for numero, caminho in enumerate(_arquivos(raiz)):
        if numero == LIMITE_ARQUIVOS or len(achados) == LIMITE_RESULTADOS:
            return {"resultados": achados, "busca_incompleta": True}
        relativo = caminho.relative_to(raiz).as_posix()
        try:
            texto = _texto(caminho, LIMITE_BUSCA) or ""
        except OSError:
            continue
        if not all(p in _simples(relativo + "\n" + texto) for p in palavras):
            continue
        trecho = next(
            (linha.strip()[:200] for linha in texto.splitlines()
             if any(p in _simples(linha) for p in palavras)),
            "",
        )
        achados.append({"arquivo": relativo, "trecho": trecho})
    return {"resultados": achados, "busca_incompleta": peca_ocr.sem_tempo()}
