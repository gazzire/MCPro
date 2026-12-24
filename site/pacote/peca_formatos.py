"""Formatos antigos e especiais. Tudo é lido na memória: nada é gravado."""
import io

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
