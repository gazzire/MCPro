"""Mostra fotos, páginas de PDF e imagens de dentro de documentos. Só lê."""
import io
import zipfile
from pathlib import Path

import peca_pasta

LADO_MAXIMO = 1600
FOTOS = peca_pasta.FOTOS
PACOTES = (".docx", ".xlsx", ".xlsm", ".pptx", ".epub", ".odt", ".ods", ".odp")


def _jpeg(imagem) -> bytes:
    """Reduz e converte para JPEG, com fundo branco onde era transparente."""
    from PIL import Image, ImageOps

    imagem = ImageOps.exif_transpose(imagem).convert("RGBA")
    imagem.thumbnail((LADO_MAXIMO, LADO_MAXIMO))
    fundo = Image.new("RGB", imagem.size, "white")
    fundo.paste(imagem, mask=imagem.getchannel("A"))
    saida = io.BytesIO()
    fundo.save(saida, "JPEG", quality=85)
    return saida.getvalue()


def _escolher(total: int, pagina: int) -> int:
    if not total:
        raise ValueError("Não há imagem neste arquivo.")
    if not 1 <= pagina <= total:
        raise ValueError(f"Este arquivo tem {total} página(s) ou imagem(ns).")
    return pagina - 1


def ver(raiz: Path, arquivo: str, pagina: int = 1) -> tuple[bytes, int]:
    """Devolve a imagem em JPEG e quantas páginas ou imagens o arquivo tem."""
    from PIL import Image

    alvo = peca_pasta._dentro(raiz, arquivo)
    if not alvo.is_file():
        raise ValueError("Arquivo não encontrado.")
    final = alvo.suffix.lower()

    if final in FOTOS:
        with Image.open(alvo) as foto:
            total = getattr(foto, "n_frames", 1)
            foto.seek(_escolher(total, pagina))
            return _jpeg(foto), total

    if final == ".pdf":
        import pypdfium2

        documento = pypdfium2.PdfDocument(alvo)
        try:
            total = len(documento)
            folha = documento[_escolher(total, pagina)]
            escala = min(LADO_MAXIMO / max(folha.get_size()), 4)
            return _jpeg(folha.render(scale=escala).to_pil()), total
        finally:
            documento.close()

    if final in PACOTES:
        with zipfile.ZipFile(alvo) as pacote:
            nomes = sorted(
                (i.filename for i in pacote.infolist()
                 if i.filename.lower().endswith(FOTOS) and i.file_size <= 50_000_000
                 and not i.filename.lower().startswith(("docprops/", "thumbnails/"))),
                key=peca_pasta._ordem,
            )
            nome = nomes[_escolher(len(nomes), pagina)]
            with Image.open(io.BytesIO(pacote.read(nome))) as foto:
                return _jpeg(foto), len(nomes)

    if final == ".eml":
        from email import message_from_bytes, policy

        carta = message_from_bytes(peca_pasta._bytes(alvo, peca_pasta.LIMITE_ANEXO), policy=policy.default)
        fotos = [p for p in carta.walk() if p.get_content_maintype() == "image"]
        with Image.open(io.BytesIO(fotos[_escolher(len(fotos), pagina)].get_payload(decode=True))) as foto:
            return _jpeg(foto), len(fotos)

    raise ValueError("Não sei mostrar imagem deste tipo de arquivo.")
