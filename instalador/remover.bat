@echo off
rem Dois cliques para remover o MCPro / Double-click to remove MCPro
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0instalar-mcpro.ps1" -Desfazer
pause
