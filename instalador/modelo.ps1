# MCPro: liga o Claude a uma pasta do computador (somente leitura).
#   Instalar:     rode o script
#   A pasta e escolhida numa janela (ou use -Pasta "C:\caminho\da\pasta")
#   Remover:      -Desfazer
param(
    [string]$Pasta,
    [string[]]$Usar,           # pasta, audio, banco, api, site (sem isto, abre a janela)
    [string]$Banco,            # arquivo .db ou endereco tipo://usuario@servidor/banco
    [string]$Api,
    [string]$Site,
    [securestring]$SenhaBanco,
    [securestring]$SenhaApi,
    [string]$FotoDaJanela,     # so para testes: salva a imagem da janela e sai
    [string]$Destino = (Join-Path $env:USERPROFILE '.mcpro'),
    [string]$Config,            # so para testes
    [string]$VSCode,            # so para testes: arquivo mcp.json
    [string]$Cursor,            # so para testes: arquivo mcp.json
    [switch]$Desfazer
)
$ErrorActionPreference = 'Stop'
$FRASES = @'
O QUE PEDIR AO CLAUDE / WHAT TO ASK CLAUDE

Comece com "Use o mcpro" / Start with "Use mcpro".

DOCUMENTOS
- Use o mcpro para listar meus arquivos.
- Resuma o PDF contrato.pdf em 5 linhas.
- Procure nos meus arquivos onde se fala de aluguel.
- Compare os dois orçamentos da pasta.

PLANILHAS
- Some a coluna de valores da planilha vendas.xlsx.

FOTOS
- Faça o alt text das fotos da pasta, em português.
- Que data e local têm estas fotos?
- Leia o texto do recibo.jpg.

ÁUDIO E VÍDEO (se você marcou)
- Transcreva reuniao.mp3 e liste as decisões.

BANCO DE DADOS, API, SITE (se você marcou)
- Use o mcpro-banco para mostrar as tabelas.
- Use o mcpro-api para buscar os pedidos de hoje.
- Use o mcpro-site para ler a página inicial.

IN ENGLISH
- List my files.  - Summarize contract.pdf.  - Write alt text for the photos.
- Transcribe meeting.mp3.  - Show the database tables.
'@
$ProgressPreference = 'SilentlyContinue'

function Stop-Mcpro($msg) { Write-Host $msg -ForegroundColor Red; exit 1 }
function Write-Passo($msg) { Write-Host "- $msg" }

# 0. Escolher o que usar (antes de mexer em qualquer coisa)
function Select-Itens {
    Add-Type -AssemblyName System.Windows.Forms, System.Drawing
    [System.Windows.Forms.Application]::EnableVisualStyles()
    $f = New-Object System.Windows.Forms.Form -Property @{
        Text = 'MCPro'; ClientSize = '560,600'; StartPosition = 'CenterScreen'; FormBorderStyle = 'FixedDialog'
        MaximizeBox = $false; TopMost = $true; Font = (New-Object System.Drawing.Font('Segoe UI', 10))
        AutoScaleMode = 'Font'; BackColor = 'White'
    }
    $y = 16
    function Add-Item($controle, $x, $alto, $largo = 520) {
        $controle.Left = $x; $controle.Top = $script:yy; $controle.Width = $largo; $controle.Height = $alto
        $f.Controls.Add($controle); $controle
    }
    $script:yy = 16
    $null = Add-Item (New-Object Windows.Forms.Label -Property @{ Text = 'O que o Claude vai poder ler? / What may Claude read?'; Font = (New-Object Drawing.Font('Segoe UI', 12, [Drawing.FontStyle]::Bold)) }) 20 28; $script:yy += 30
    $null = Add-Item (New-Object Windows.Forms.Label -Property @{ Text = 'Marque só o que for usar. Ele só lê, nunca muda. / Read only.'; ForeColor = 'DimGray' }) 20 24; $script:yy = 80

    $inicial = Join-Path ([Environment]::GetFolderPath('Desktop')) 'MCPro'
    $cPasta = New-Object Windows.Forms.CheckBox -Property @{ Text = 'Uma pasta: documentos, planilhas, fotos / A folder'; Checked = $true }
    $null = Add-Item $cPasta 20 26; $script:yy += 28
    $tPasta = New-Object Windows.Forms.TextBox -Property @{ Text = $inicial }
    $null = Add-Item $tPasta 40 26 390
    $bPasta = New-Object Windows.Forms.Button -Property @{ Text = 'Escolher...' }
    $null = Add-Item $bPasta 440 28 100; $script:yy += 32
    $bPasta.Add_Click({
            $d = New-Object Windows.Forms.FolderBrowserDialog
            $d.Description = 'Pasta que o Claude pode LER / Folder Claude may READ'
            $d.SelectedPath = $tPasta.Text
            if ($d.ShowDialog($f) -eq 'OK') { $tPasta.Text = $d.SelectedPath }
        }.GetNewClosure())
    $cAudio = New-Object Windows.Forms.CheckBox -Property @{ Text = 'Também áudio e vídeo (baixa cerca de 500 MB) / Audio and video' }
    $null = Add-Item $cAudio 40 26 500; $script:yy += 40

    $campos = @{}
    foreach ($item in @(
            @('banco', 'Um banco de dados / A database', 'Arquivo .db ou mysql://usuario@servidor/banco (postgresql, sqlserver, oracle)', $true),
            @('api', 'Uma API (só leitura) / An API', 'Endereço que começa com https://', $true),
            @('site', 'Um site / A website', 'Endereço que começa com https://', $false))) {
        $c = New-Object Windows.Forms.CheckBox -Property @{ Text = $item[1] }
        $null = Add-Item $c 20 26; $script:yy += 26
        $null = Add-Item (New-Object Windows.Forms.Label -Property @{ Text = $item[2]; ForeColor = 'DimGray'; Font = (New-Object Drawing.Font('Segoe UI', 8.5)) }) 40 18; $script:yy += 19
        $t = New-Object Windows.Forms.TextBox -Property @{ Enabled = $false }
        $null = Add-Item $t 40 26 $(if ($item[3]) { 320 } else { 500 })
        $senha = $null
        if ($item[3]) {
            $senha = New-Object Windows.Forms.TextBox -Property @{ Enabled = $false; UseSystemPasswordChar = $true }
            $null = Add-Item (New-Object Windows.Forms.Label -Property @{ Text = 'Senha' }) 368 22 50
            $null = Add-Item $senha 420 26 120
        }
        $c.Add_CheckedChanged({ $t.Enabled = $c.Checked; if ($senha) { $senha.Enabled = $c.Checked } }.GetNewClosure())
        $campos[$item[0]] = @($c, $t, $senha)
        $script:yy += 40
    }
    $script:yy += 8
    $ok = New-Object Windows.Forms.Button -Property @{ Text = 'Instalar / Install'; DialogResult = 'OK'; BackColor = 'Gold'; FlatStyle = 'Flat' }
    $null = Add-Item $ok 300 36 140
    $nao = New-Object Windows.Forms.Button -Property @{ Text = 'Cancelar'; DialogResult = 'Cancel' }
    $null = Add-Item $nao 450 36 90
    $f.AcceptButton = $ok; $f.CancelButton = $nao
    $f.ClientSize = New-Object Drawing.Size(560, ($script:yy + 56))

    if ($FotoDaJanela) {
        $f.Show(); [Windows.Forms.Application]::DoEvents()
        $img = New-Object Drawing.Bitmap($f.Width, $f.Height)
        $f.DrawToBitmap($img, (New-Object Drawing.Rectangle(0, 0, $f.Width, $f.Height)))
        $img.Save($FotoDaJanela); $f.Close(); exit 0
    }
    if ($f.ShowDialog() -ne 'OK') { Stop-Mcpro 'Instalação cancelada. Nada foi mudado. / Cancelled. Nothing was changed.' }
    $r = @{ Usar = @(); Pasta = $tPasta.Text.Trim() }
    if ($cPasta.Checked) { $r.Usar += 'pasta'; if ($cAudio.Checked) { $r.Usar += 'audio' } }
    foreach ($nome in 'banco', 'api', 'site') {
        $c, $t, $senha = $campos[$nome]
        if ($c.Checked) {
            $r.Usar += $nome; $r[$nome] = $t.Text.Trim()
            if ($senha -and $senha.Text) { $r["senha-$nome"] = ConvertTo-SecureString $senha.Text -AsPlainText -Force }
        }
    }
    $r
}

if (-not $Desfazer) {
    if ($Usar) { $Usar = @($Usar -split ',') }
    elseif ($Pasta -and -not $FotoDaJanela) { $Usar = @('pasta') }
    else {
        Write-Host 'Marque o que quer usar na janela que abriu. / Choose in the window that opened.'
        $r = Select-Itens
        $Usar = $r.Usar; $Pasta = $r.Pasta; $Banco = $r.banco; $Api = $r.api; $Site = $r.site
        $SenhaBanco = $r['senha-banco']; $SenhaApi = $r['senha-api']
    }
    if (-not ($Usar | Where-Object { $_ -ne 'audio' })) { Stop-Mcpro 'Nada foi marcado. / Nothing selected.' }
    if ($Usar -contains 'pasta') {
        if (-not $Pasta) { Stop-Mcpro 'Falta escolher a pasta. / Pick a folder.' }
        $Pasta = [IO.Path]::GetFullPath($Pasta)
        if ($Pasta.TrimEnd('\') -eq $env:USERPROFILE -or $Pasta -eq [IO.Path]::GetPathRoot($Pasta)) {
            Stop-Mcpro 'Escolha uma pasta específica, não o disco inteiro nem a pasta de usuário. / Pick a specific folder.'
        }
    }
    if ($Usar -contains 'banco') {
        if ($Banco -match '^(mysql|mariadb|postgresql|postgres|sqlserver|mssql|oracle)://[^/@\s]+@[^/\s]+/\S+$') {
            if ($Banco -match '://[^/@]*:[^/@]*@') { Stop-Mcpro 'Não ponha a senha no endereço; use o campo Senha. / Keep the password out of the address.' }
        }
        elseif (-not ($Banco -and (Test-Path $Banco -PathType Leaf))) { Stop-Mcpro 'Banco: informe um arquivo que exista ou tipo://usuario@servidor/banco. / Invalid database.' }
        else { $Banco = (Resolve-Path $Banco).Path }
    }
    foreach ($par in @(@('api', $Api), @('site', $Site))) {
        if ($Usar -contains $par[0] -and $par[1] -notmatch '^(https://|http://(localhost|127\.0\.0\.1)[:/])') {
            Stop-Mcpro "$($par[0]): o endereço precisa começar com https://. / Must start with https://."
        }
    }
}

# 1. Achar a configuracao do Claude (Microsoft Store ou instalador comum)
function Get-ClaudeAberto {
    Get-Process claude -ErrorAction SilentlyContinue |
        Where-Object { $_.Path -like '*\WindowsApps\Claude_*' -or $_.Path -like '*\AnthropicClaude\*' }
}

# No fim, abre o Claude de novo se foi o instalador que fechou
$reabrir = $false
function Start-ClaudeDeNovo {
    if (-not $script:reabrir) { return }
    $app = Get-StartApps | Where-Object { $_.AppID -like 'Claude_*!*' -or $_.AppID -like '*AnthropicClaude*' } | Select-Object -First 1
    if ($app) { Start-Process "shell:AppsFolder\$($app.AppID)" }
    else { Write-Host 'Abra o Claude. / Open Claude.' }
}

$testando = [bool]$Config
$uvClaude = $null
if (-not $Config) {
    if (Get-ClaudeAberto) {
        Write-Host 'O Claude esta aberto e precisa ser fechado. / Claude is open and must be closed. Finish what you are doing in it.' -ForegroundColor Yellow
        $resposta = Read-Host 'Fechar o Claude agora? / Close Claude now? (S/N, Y/N)'
        if ($resposta -notmatch '^[sSyY]') { Stop-Mcpro 'Nada foi mudado. / Nothing was changed.' }
        Get-ClaudeAberto | Stop-Process -Force -ErrorAction SilentlyContinue
        Start-Sleep -Seconds 3
        if (Get-ClaudeAberto) { Stop-Mcpro 'Nao consegui fechar o Claude. Reinicie o computador e rode de novo. / Could not close Claude. Restart the computer and run again.' }
        $reabrir = $true
    }

    $loja = Get-ChildItem (Join-Path $env:LOCALAPPDATA 'Claude-Data\*\claude_desktop_config.json') -ErrorAction SilentlyContinue |
        Sort-Object LastWriteTime | Select-Object -Last 1
    $comum = Join-Path $env:APPDATA 'Claude'
    if ($loja) { $Config = $loja.FullName }
    elseif (Test-Path $comum) { $Config = Join-Path $comum 'claude_desktop_config.json' }
    else { Stop-Mcpro 'Nao achei o Claude. Instale, abra uma vez, feche e rode de novo. / Claude not found. Install it, open it once, close it and run again.' }
}
$uvClaude = Get-ChildItem (Join-Path (Split-Path $Config) 'uv-runtime\*\uv.exe') -ErrorAction SilentlyContinue | Select-Object -Last 1

function Read-Config {
    if ((Test-Path $Config) -and (Get-Content $Config -Raw)) {
        try { $j = Get-Content $Config -Raw -Encoding UTF8 | ConvertFrom-Json }
        catch { Stop-Mcpro "A configuracao do Claude esta com erro, nada foi mudado. / Claude settings file is broken, nothing was changed: $Config" }
    } else { $j = [pscustomobject]@{} }
    if (-not $j.mcpServers) { $j | Add-Member -NotePropertyName mcpServers -NotePropertyValue ([pscustomobject]@{}) -Force }
    $j
}

function Save-Config($j) {
    if (Test-Path $Config) { Copy-Item $Config ("$Config.antes-do-mcpro-" + (Get-Date -Format 'yyyyMMdd-HHmmss')) }
    $texto = $j | ConvertTo-Json -Depth 100
    [IO.File]::WriteAllText($Config, $texto, (New-Object Text.UTF8Encoding $false))
}

# Outros programas que usam MCP (so os que existirem neste computador)
if (-not $testando) {
    if (Test-Path (Join-Path $env:APPDATA 'Code\User')) { $VSCode = Join-Path $env:APPDATA 'Code\User\mcp.json' }
    if (Test-Path (Join-Path $env:USERPROFILE '.cursor')) { $Cursor = Join-Path $env:USERPROFILE '.cursor\mcp.json' }
}

$NOMES = 'mcpro', 'mcpro-banco', 'mcpro-api', 'mcpro-site'

# Acrescenta ou tira o mcpro da lista de um programa, sem mexer no resto
function Set-Outro($nome, $arquivo, $lista, $servidor) {
    $j = [pscustomobject]@{}
    if ((Test-Path $arquivo) -and (Get-Content $arquivo -Raw)) {
        try { $j = Get-Content $arquivo -Raw -Encoding UTF8 | ConvertFrom-Json -ErrorAction Stop }
        catch { Write-Host "Nao mexi no ${nome}: o arquivo tem comentarios ou erro. / ${nome} skipped: file has comments or errors: $arquivo"; return }
    }
    if (-not $j.$lista) {
        if (-not $servidor) { return }
        $j | Add-Member -NotePropertyName $lista -NotePropertyValue ([pscustomobject]@{}) -Force
    }
    if (-not $servidor -and -not ($NOMES | Where-Object { $j.$lista.$_ })) { return }
    if (Test-Path $arquivo) { Copy-Item $arquivo ("$arquivo.antes-do-mcpro-" + (Get-Date -Format 'yyyyMMdd-HHmmss')) }
    foreach ($n in $NOMES) { $j.$lista.PSObject.Properties.Remove($n) }
    if ($servidor) { foreach ($n in $servidor.Keys) { $j.$lista | Add-Member -NotePropertyName $n -NotePropertyValue $servidor[$n] } }
    New-Item -ItemType Directory -Force (Split-Path $arquivo) | Out-Null
    [IO.File]::WriteAllText($arquivo, ($j | ConvertTo-Json -Depth 100), (New-Object Text.UTF8Encoding $false))
    Write-Passo "$nome atualizado / updated"
}

if ($Desfazer) {
    if ($VSCode) { Set-Outro 'VS Code' $VSCode 'servers' $null }
    if ($Cursor) { Set-Outro 'Cursor' $Cursor 'mcpServers' $null }
    $j = Read-Config
    foreach ($n in $NOMES + 'mcpro-teste') { $j.mcpServers.PSObject.Properties.Remove($n) }
    Save-Config $j
    if (Test-Path (Join-Path $Destino 'src\server.py')) {
        try { Remove-Item $Destino -Recurse -Force }
        catch { Write-Host "Algum programa ainda usa o MCPro. Feche-o e apague a pasta: $Destino / A program is still using MCPro. Close it and delete the folder." -ForegroundColor Yellow }
    }
    Write-Host 'MCPro removido. A sua pasta de arquivos nao foi apagada. / MCPro removed. Your folder was not deleted.' -ForegroundColor Green
    Start-ClaudeDeNovo
    exit 0
}

$j = Read-Config   # confere antes de instalar qualquer coisa

# 2. Gravar os arquivos do servidor
Write-Passo 'Gravando os arquivos / Writing files'
$arquivos = @{
__ARQUIVOS__
}
foreach ($nome in $arquivos.Keys) {
    $alvo = Join-Path $Destino $nome
    New-Item -ItemType Directory -Force (Split-Path $alvo) | Out-Null
    $zip = New-Object IO.Compression.GZipStream((New-Object IO.MemoryStream(, [Convert]::FromBase64String($arquivos[$nome]))), [IO.Compression.CompressionMode]::Decompress)
    $saida = [IO.File]::Create($alvo)
    $zip.CopyTo($saida)
    $saida.Close(); $zip.Close()
}

# 3. Conseguir o uv (programa gratuito que instala o Python)
$uv = if ($uvClaude) { $uvClaude.FullName } else { (Get-Command uv -ErrorAction SilentlyContinue).Source }
if (-not $uv) { $uv = Join-Path $Destino 'uv\uv.exe' }
if (-not (Test-Path $uv)) {
    Write-Passo 'Baixando o instalador do Python (uv) / Downloading the Python installer (uv)'
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    $arq = if ($env:PROCESSOR_ARCHITECTURE -eq 'ARM64') { 'uv-aarch64-pc-windows-msvc.zip' } else { 'uv-x86_64-pc-windows-msvc.zip' }
    $url = "https://github.com/astral-sh/uv/releases/download/0.9.7/$arq"
    $pacote = Join-Path $Destino $arq
    Invoke-WebRequest $url -OutFile $pacote -UseBasicParsing
    Invoke-WebRequest "$url.sha256" -OutFile "$pacote.sha256" -UseBasicParsing
    $esperado = ((Get-Content "$pacote.sha256" -Raw) -split '\s+')[0]
    if ((Get-FileHash $pacote -Algorithm SHA256).Hash -ne $esperado) { Stop-Mcpro 'O arquivo baixado veio com defeito. Rode de novo. / The download is damaged. Run again.' }
    Expand-Archive $pacote (Join-Path $Destino 'uv') -Force
    Remove-Item $pacote, "$pacote.sha256"
}

# 4. Preparar tudo agora, para o Claude abrir sem demora
Write-Passo 'Preparando o Python, pode levar alguns minutos. / Setting up Python, may take a few minutes.'
$env:UV_PYTHON_INSTALL_DIR = Join-Path $Destino 'python'
$extras = @()
if ($Usar -contains 'audio') { $extras += '--extra', 'audio' }
if ($Usar -contains 'banco' -and $Banco -match '://') { $extras += '--extra', 'banco' }
$sync = @('sync') + $extras + @('--frozen', '--link-mode=copy', '--compile-bytecode', '--python-preference', 'only-managed', '--python', '3.12', '--directory', $Destino)
& $uv @sync
if ($LASTEXITCODE -ne 0) { Stop-Mcpro 'Não consegui preparar o Python. Confira a internet e rode de novo. / Python setup failed. Check the internet and run again.' }
$python = Join-Path $Destino '.venv\Scripts\python.exe'
function Test-Instalacao {
    $antes = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
    & $python -c 'from fastmcp import FastMCP' 2>$null
    $ErrorActionPreference = $antes
    $LASTEXITCODE -eq 0
}
if (-not (Test-Instalacao)) {
    Write-Passo 'Consertando uma instalação incompleta / Repairing an incomplete install'
    & $uv @sync --reinstall
    if (-not (Test-Instalacao)) { Stop-Mcpro 'A instalação ficou incompleta. Feche os programas que usam o MCPro e rode de novo. / Incomplete install. Close programs using MCPro and run again.' }
}

# 5. Ligar ao Claude só o que foi marcado
Write-Passo 'Ligando ao Claude / Connecting to Claude'

# A senha vai cifrada pelo Windows para um arquivo; o Claude só recebe o caminho
function New-Ligacao($pode, $alvo, $senha, $nomeSenha) {
    $l = [ordered]@{ command = $python; args = @((Join-Path $Destino 'src\server.py'), '--pode', $pode, '--alvo', $alvo) }
    if ($senha) {
        $arquivo = Join-Path $Destino "senha-$nomeSenha.txt"
        Set-Content $arquivo (ConvertFrom-SecureString $senha) -Encoding Ascii
        $l.env = [pscustomobject]@{ MCPRO_SENHA_ARQUIVO = $arquivo }
    }
    [pscustomobject]$l
}

$ligacoes = [ordered]@{}
if ($Usar -contains 'pasta') {
    New-Item -ItemType Directory -Force $Pasta | Out-Null
    $frases = Join-Path $Pasta 'O que pedir ao Claude.txt'
    if (-not (Test-Path $frases)) { Set-Content $frases $FRASES -Encoding UTF8 }
    $ligacoes['mcpro'] = New-Ligacao 'listar,ler,buscar' $Pasta $null $null
}
if ($Usar -contains 'banco') { $ligacoes['mcpro-banco'] = New-Ligacao 'tabelas,consultar' $Banco $SenhaBanco 'banco' }
if ($Usar -contains 'api') { $ligacoes['mcpro-api'] = New-Ligacao 'api' $Api $SenhaApi 'api' }
if ($Usar -contains 'site') { $ligacoes['mcpro-site'] = New-Ligacao 'web' $Site $null $null }

foreach ($n in $NOMES + 'mcpro-teste') { $j.mcpServers.PSObject.Properties.Remove($n) }
foreach ($n in $ligacoes.Keys) { $j.mcpServers | Add-Member -NotePropertyName $n -NotePropertyValue $ligacoes[$n] }
Save-Config $j

foreach ($outro in @(
        @{ nome = 'VS Code'; arquivo = $VSCode; lista = 'servers'; tipo = 'stdio' },
        @{ nome = 'Cursor'; arquivo = $Cursor; lista = 'mcpServers'; tipo = $null })) {
    if (-not $outro.arquivo) { continue }
    if (-not $testando) {
        $resposta = Read-Host "Ligar tambem no $($outro.nome)? / Also connect $($outro.nome)? (S/N, Y/N)"
        if ($resposta -notmatch '^[sSyY]') { continue }
    }
    $copia = [ordered]@{}
    foreach ($n in $ligacoes.Keys) {
        $entrada = $ligacoes[$n] | Select-Object *
        if ($outro.tipo) { $entrada | Add-Member -NotePropertyName type -NotePropertyValue $outro.tipo }
        $copia[$n] = $entrada
    }
    Set-Outro $outro.nome $outro.arquivo $outro.lista $copia
}

Write-Host ''
Write-Host 'Pronto. No Claude, escreva: Use o mcpro para listar meus arquivos / Done. In Claude, type: Use mcpro to list my files' -ForegroundColor Green
if ($Usar -contains 'pasta') {
    Write-Host "Pasta liberada / Folder: $Pasta"
    Write-Host 'Exemplos do que pedir estão na pasta, em "O que pedir ao Claude.txt". / Examples are inside the folder.'
}
Start-ClaudeDeNovo
