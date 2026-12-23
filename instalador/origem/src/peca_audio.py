"""Transcreve áudio e vídeo no próprio computador. O arquivo não sai daqui.

Na primeira vez baixa o modelo de voz (cerca de 500 MB). Gravação longa roda
em segundo plano: quem pede recebe o andamento e pede de novo depois.
"""
import os
import threading
from pathlib import Path

SONS = (".mp3", ".wav", ".m4a", ".ogg", ".opus", ".flac", ".aac", ".wma", ".mp4", ".mov", ".mkv", ".webm", ".avi")
MODELO = "small"
ESPERA = 40     # segundos antes de devolver o andamento

_trabalhos: dict = {}
_um_por_vez = threading.Lock()
_modelo = None


def _chave(caminho: Path) -> tuple:
    info = caminho.stat()
    return str(caminho), info.st_mtime_ns, info.st_size


def _carregar():
    global _modelo
    if _modelo is None:
        from faster_whisper import WhisperModel

        pasta = os.environ.get("MCPRO_MODELOS") or str(Path.home() / ".mcpro-modelos")
        _modelo = WhisperModel(MODELO, device="cpu", compute_type="int8", download_root=pasta)
    return _modelo


def _fazer(caminho: str, trabalho: dict) -> None:
    try:
        with _um_por_vez:
            modelo = _carregar()
            trechos, info = modelo.transcribe(caminho, vad_filter=True)
            linhas = []
            for t in trechos:
                linhas.append(f"[{int(t.start) // 60:02d}:{int(t.start) % 60:02d}] {t.text.strip()}")
                trabalho["feito"] = min(99, int(100 * t.end / (info.duration or 1)))
            trabalho["texto"] = "\n".join(linhas) or "(não há fala neste arquivo)"
    except Exception as erro:   # o motivo volta para a conversa
        trabalho["erro"] = str(erro)


def transcrever(caminho: Path, espera: float = ESPERA) -> tuple[str, bool]:
    """Devolve (texto, pronto)."""
    from importlib.util import find_spec

    if find_spec("faster_whisper") is None:
        raise ValueError("A transcrição não foi instalada. Rode o instalador de novo e marque Áudio e vídeo.")
    chave = _chave(caminho)
    trabalho = _trabalhos.get(chave)
    if trabalho is None or "erro" in trabalho:
        trabalho = _trabalhos[chave] = {"feito": 0}
        trabalho["linha"] = threading.Thread(target=_fazer, args=(str(caminho), trabalho), daemon=True)
        trabalho["linha"].start()
    trabalho["linha"].join(espera)
    if "erro" in trabalho:
        raise ValueError(f"Não consegui transcrever: {trabalho['erro']}")
    if "texto" in trabalho:
        return trabalho["texto"], True
    return (f"Transcrevendo: {trabalho['feito']}% feito. Na primeira vez o modelo de voz é baixado. "
            "Peça o mesmo arquivo de novo em um minuto."), False


def pronto(caminho: Path) -> str | None:
    """Transcrição já feita, para a busca. Não começa trabalho novo."""
    return _trabalhos.get(_chave(caminho), {}).get("texto")
