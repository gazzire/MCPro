@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe python -m venv .venv
rem instala o que faltar (tambem depois de uma atualizacao)
.venv\Scripts\python.exe -c "import fastmcp, pypdf, docx, lxml, PIL, pypdfium2, olefile, striprtf, faster_whisper, winrt.windows.media.ocr" 2>nul || .venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m gerador.tela
pause
