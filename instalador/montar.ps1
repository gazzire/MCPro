# Junta os arquivos do servidor dentro do modelo.ps1 e gera o instalar-mcpro.ps1
param([string]$Origem = (Join-Path $PSScriptRoot 'origem'))
$ErrorActionPreference = 'Stop'

$linhas = foreach ($nome in 'pyproject.toml', 'uv.lock', 'src\server.py', 'src\peca_pasta.py', 'src\peca_imagem.py', 'src\peca_ocr.py', 'src\peca_audio.py', 'src\peca_formatos.py', 'src\peca_sql.py', 'src\peca_api.py', 'src\peca_banco.py', 'src\teste.py') {
    $bytes = [IO.File]::ReadAllBytes((Join-Path $Origem $nome))
    $mem = New-Object IO.MemoryStream
    $zip = New-Object IO.Compression.GZipStream($mem, [IO.Compression.CompressionMode]::Compress)
    $zip.Write($bytes, 0, $bytes.Length); $zip.Close()
    "    '$nome' = '" + [Convert]::ToBase64String($mem.ToArray()) + "'"
}
$modelo = Get-Content (Join-Path $PSScriptRoot 'modelo.ps1') -Raw -Encoding UTF8
$final = $modelo.Replace('__ARQUIVOS__', ($linhas -join "`r`n"))
[IO.File]::WriteAllText((Join-Path $PSScriptRoot 'instalar-mcpro.ps1'), $final, (New-Object Text.UTF8Encoding $true))
"gerado"
