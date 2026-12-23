"""Tira o texto de imagens com o OCR que já vem no Windows. Nada sai do computador."""
import sys
import time

_limite_de_tempo = None     # usado pela busca, para não demorar demais


def prazo(segundos: float | None) -> None:
    global _limite_de_tempo
    _limite_de_tempo = None if segundos is None else time.monotonic() + segundos


def sem_tempo() -> bool:
    return _limite_de_tempo is not None and time.monotonic() > _limite_de_tempo


def _leitor():
    from winrt.windows.globalization import Language
    from winrt.windows.media.ocr import OcrEngine

    portugues = Language("pt-BR")
    if OcrEngine.is_language_supported(portugues):
        return OcrEngine.try_create_from_language(portugues)
    leitor = OcrEngine.try_create_from_user_profile_languages()
    ingles = Language("en-US")
    if leitor is None and OcrEngine.is_language_supported(ingles):
        leitor = OcrEngine.try_create_from_language(ingles)
    return leitor


def ler_imagem(imagem) -> str:
    """Recebe uma imagem do Pillow e devolve o texto que aparece nela."""
    if sys.platform != "win32":     # o leitor de texto é do Windows
        return ""
    from PIL import Image, ImageOps
    from winrt.windows.graphics.imaging import BitmapPixelFormat, SoftwareBitmap
    from winrt.windows.media.ocr import OcrEngine
    from winrt.windows.storage.streams import DataWriter

    leitor = _leitor()
    if leitor is None:
        raise ValueError("O Windows não tem leitor de texto (OCR) instalado para o seu idioma.")
    cinza = ImageOps.exif_transpose(imagem).convert("RGBA")
    cinza.thumbnail((OcrEngine.max_image_dimension,) * 2)
    fundo = Image.new("RGBA", cinza.size, "white")   # transparência vira branco
    cinza = Image.alpha_composite(fundo, cinza)
    escritor = DataWriter()
    escritor.write_bytes(cinza.tobytes("raw", "BGRA"))
    mapa = SoftwareBitmap.create_copy_from_buffer(
        escritor.detach_buffer(), BitmapPixelFormat.BGRA8, cinza.width, cinza.height
    )
    return "\n".join(linha.text for linha in leitor.recognize_async(mapa).get().lines)
