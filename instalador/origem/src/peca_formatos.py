"""Formatos antigos e especiais. Tudo é lido na memória: nada é gravado."""
import io
import re
import struct

MAXIMO = 60_000_000      # bytes de um arquivo lido inteiro


def bytes_de(fonte) -> bytes:
    """Aceita um caminho ou um arquivo que já está na memória (anexo, ZIP)."""
    if isinstance(fonte, io.BytesIO):
        return fonte.getvalue()
    with open(fonte, "rb") as arquivo:
        dados = arquivo.read(MAXIMO + 1)
    if len(dados) > MAXIMO:
        raise ValueError("Arquivo grande demais.")
    return dados


def _celula(celula, modo) -> str:
    import xlrd

    if celula.ctype == xlrd.XL_CELL_DATE:
        data = xlrd.xldate_as_datetime(celula.value, modo)
        return data.strftime("%d/%m/%Y %H:%M" if data.hour or data.minute else "%d/%m/%Y")
    if celula.ctype == xlrd.XL_CELL_BOOLEAN:
        return "VERDADEIRO" if celula.value else "FALSO"
    if celula.ctype == xlrd.XL_CELL_ERROR:
        return "#ERRO"
    if celula.ctype == xlrd.XL_CELL_NUMBER:
        if celula.value == int(celula.value):
            return str(int(celula.value))
        return f"{celula.value:.10g}".replace(".", ",")
    return str(celula.value)


def excel_antigo(fonte, limite: int) -> str:
    """Planilha .xls (Excel 97 a 2003)."""
    import xlrd

    livro = xlrd.open_workbook(file_contents=bytes_de(fonte), logfile=io.StringIO())
    partes, total = [], 0
    for planilha in livro.sheets():
        partes.append(f"## {planilha.name}")
        for numero in range(planilha.nrows):
            linha = "\t".join(_celula(c, livro.datemode) for c in planilha.row(numero)).rstrip()
            if linha:
                partes.append(linha)
                total += len(linha)
            if total > limite:
                return "\n".join(partes)
    return "\n".join(partes) if total else ""


def word_antigo(fonte, limite: int) -> str:
    """Documento .doc (Word 97 a 2003): segue a tabela de pedaços do próprio arquivo."""
    import olefile

    with olefile.OleFileIO(io.BytesIO(bytes_de(fonte))) as ole:
        documento = ole.openstream("WordDocument").read()
        marca, sinais = struct.unpack_from("<H", documento, 0)[0], struct.unpack_from("<H", documento, 0x0A)[0]
        if marca != 0xA5EC:
            return ""
        if sinais & 0x0100:
            raise ValueError("Documento com senha.")
        tabela = ole.openstream("1Table" if sinais & 0x0200 else "0Table").read()
    inicio, tamanho = struct.unpack_from("<II", documento, 0x01A2)
    clx = tabela[inicio:inicio + tamanho]
    i = 0
    while i < len(clx) and clx[i] == 1:
        i += 3 + struct.unpack_from("<H", clx, i + 1)[0]
    if i >= len(clx) or clx[i] != 2:
        return ""
    pedacos = clx[i + 5:i + 5 + struct.unpack_from("<I", clx, i + 1)[0]]
    quantos = (len(pedacos) - 4) // 12
    posicoes = struct.unpack_from(f"<{quantos + 1}I", pedacos, 0)
    partes, total = [], 0
    for n in range(quantos):
        onde = struct.unpack_from("<I", pedacos, 4 * (quantos + 1) + 8 * n + 2)[0]
        letras = min(posicoes[n + 1] - posicoes[n], limite + 1)
        if onde & 0x40000000:       # um byte por letra
            comeco = (onde & 0x3FFFFFFF) // 2
            partes.append(documento[comeco:comeco + letras].decode("cp1252", errors="replace"))
        else:                       # dois bytes por letra
            partes.append(documento[onde:onde + 2 * letras].decode("utf-16-le", errors="replace"))
        total += letras
        if total > limite:
            break
    return _limpar_word("".join(partes))


def _limpar_word(texto: str) -> str:
    """Tira os códigos de campo (índice, número de página) e os sinais de controle."""
    texto = re.sub(r"\x13[^\x13\x14\x15]*\x14|\x13[^\x13\x15]*\x15", "", texto).replace("\x15", "")
    texto = texto.replace("\x07", "\t").replace("\r", "\n").replace("\x0b", "\n").replace("\x0c", "\n")
    return re.sub(r"[\x00-\x08\x0e-\x1f]", "", texto).strip()
