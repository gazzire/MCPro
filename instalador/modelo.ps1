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
    [ValidateSet('pt', 'en')][string]$Idioma,
    [switch]$Testar,           # testa as conexoes no fim
    [string]$FotoDoFim,        # so para testes: testa, salva a imagem da janela final e sai
    [switch]$Desfazer
)
$ErrorActionPreference = 'Stop'
$anterior = $null
$escolhas = Join-Path $Destino 'escolhas.json'
if (Test-Path $escolhas) {
    try { $anterior = Get-Content $escolhas -Raw -Encoding UTF8 | ConvertFrom-Json } catch { $anterior = $null }
}
if (-not $Idioma -and $anterior.Idioma -in 'pt', 'en') { $Idioma = $anterior.Idioma }
if (-not $Idioma) { $Idioma = if ((Get-UICulture).TwoLetterISOLanguageName -eq 'pt') { 'pt' } else { 'en' } }
function T($pt, $en) { if ($script:Idioma -eq 'en') { $en } else { $pt } }
$FRASES_PT = @'
O QUE PEDIR AO CLAUDE

Comece com "Use o mcpro".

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
'@
$FRASES_EN = @'
WHAT TO ASK CLAUDE

Start with "Use mcpro".

DOCUMENTS
- Use mcpro to list my files.
- Summarize contract.pdf in 5 lines.
- Search my files for anything about rent.
- Compare the two quotes in the folder.

SPREADSHEETS
- Add up the values column in sales.xlsx.

PHOTOS
- Write alt text for the photos in the folder.
- What date and place do these photos have?
- Read the text in receipt.jpg.

AUDIO AND VIDEO (if you ticked it)
- Transcribe meeting.mp3 and list the decisions.

DATABASE, API, WEBSITE (if you ticked them)
- Use mcpro-banco to show the tables.
- Use mcpro-api to get today's orders.
- Use mcpro-site to read the home page.
'@
$ProgressPreference = 'SilentlyContinue'

function Stop-Mcpro($msg) { Write-Host $msg -ForegroundColor Red; exit 1 }
function Write-Passo($msg, $pct) {
    if ($null -eq $pct) { Write-Host "- $msg"; return }
    $cheio = [int]($pct / 5)
    Write-Host ('[{0}{1}] {2,3}%  {3}' -f ('#' * $cheio), ('-' * (20 - $cheio)), $pct, $msg) -ForegroundColor Cyan
}

# 0. Escolher o que usar (antes de mexer em qualquer coisa)
function Select-Itens {
    Add-Type -AssemblyName System.Windows.Forms, System.Drawing
    [System.Windows.Forms.Application]::EnableVisualStyles()
    $textos = New-Object System.Collections.ArrayList
    function Set-Texto($controle, $pt, $en) { $null = $textos.Add(@($controle, $pt, $en)); $controle.Text = T $pt $en; $controle }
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
    $lingua = New-Object Windows.Forms.ComboBox -Property @{ DropDownStyle = 'DropDownList' }
    $lingua.Items.AddRange(@('Português', 'English')); $lingua.SelectedIndex = [int]($Idioma -eq 'en')
    $null = Add-Item $lingua 420 26 120; $script:yy += 30
    $null = Add-Item (Set-Texto (New-Object Windows.Forms.Label -Property @{ Font = (New-Object Drawing.Font('Segoe UI', 12, [Drawing.FontStyle]::Bold)) }) 'O que o Claude vai poder ler?' 'What may Claude read?') 20 28; $script:yy += 30
    $null = Add-Item (Set-Texto (New-Object Windows.Forms.Label -Property @{ ForeColor = 'DimGray' }) $(if ($anterior) { 'Já instalado. Confira e clique em Atualizar. Senha em branco mantém a anterior.' } else { 'Marque só o que for usar. Ele só lê, nunca muda.' }) $(if ($anterior) { 'Already installed. Check and click Update. Blank password keeps the old one.' } else { 'Tick only what you will use. It reads, never changes.' })) 20 24; $script:yy += 34

    $inicial = if ($Pasta) { $Pasta } elseif ($anterior.Pasta) { $anterior.Pasta } else { Join-Path ([Environment]::GetFolderPath('Desktop')) 'MCPro' }
    $cPasta = Set-Texto (New-Object Windows.Forms.CheckBox -Property @{ Checked = $true }) 'Uma pasta: documentos, planilhas, fotos' 'A folder: documents, spreadsheets, photos'
    $null = Add-Item $cPasta 20 26; $script:yy += 28
    $tPasta = New-Object Windows.Forms.TextBox -Property @{ Text = $inicial }
    $null = Add-Item $tPasta 40 26 390
    $bPasta = Set-Texto (New-Object Windows.Forms.Button) 'Escolher...' 'Choose...'
    $null = Add-Item $bPasta 440 28 100; $script:yy += 32
    $bPasta.Add_Click({
            $d = New-Object Windows.Forms.FolderBrowserDialog
            $d.Description = if ($lingua.SelectedIndex) { 'Folder Claude may READ' } else { 'Pasta que o Claude pode LER' }
            $d.SelectedPath = $tPasta.Text
            if ($d.ShowDialog($f) -eq 'OK') { $tPasta.Text = $d.SelectedPath }
        }.GetNewClosure())
    $cAudio = Set-Texto (New-Object Windows.Forms.CheckBox) 'Também áudio e vídeo (baixa cerca de 500 MB)' 'Also audio and video (downloads about 500 MB)'
    $null = Add-Item $cAudio 40 26 500; $script:yy += 40

    if ($anterior) { $cPasta.Checked = $anterior.Usar -contains 'pasta'; $cAudio.Checked = $anterior.Usar -contains 'audio' }
    $campos = @{}
    foreach ($item in @(
            @('banco', @('Um banco de dados', 'A database'), @('Arquivo .db ou mysql://usuario@servidor/banco (postgresql, sqlserver, oracle)', '.db file or mysql://user@server/database (postgresql, sqlserver, oracle)'), $true),
            @('api', @('Uma API (só leitura)', 'An API (read only)'), @('Endereço que começa com https://', 'Address starting with https://'), $true),
            @('site', @('Um site', 'A website'), @('Endereço que começa com https://', 'Address starting with https://'), $false))) {
        $c = Set-Texto (New-Object Windows.Forms.CheckBox) $item[1][0] $item[1][1]
        $null = Add-Item $c 20 26; $script:yy += 26
        $null = Add-Item (Set-Texto (New-Object Windows.Forms.Label -Property @{ ForeColor = 'DimGray'; Font = (New-Object Drawing.Font('Segoe UI', 8.5)) }) $item[2][0] $item[2][1]) 40 18; $script:yy += 19
        $t = New-Object Windows.Forms.TextBox -Property @{ Enabled = $false }
        $null = Add-Item $t 40 26 $(if ($item[3]) { 290 } else { 500 })
        $senha = $null
        if ($item[3]) {
            $senha = New-Object Windows.Forms.TextBox -Property @{ Enabled = $false; UseSystemPasswordChar = $true }
            $null = Add-Item (Set-Texto (New-Object Windows.Forms.Label) 'Senha' 'Password') 340 22 78
            $null = Add-Item $senha 420 26 120
        }
        $c.Add_CheckedChanged({ $t.Enabled = $c.Checked; if ($senha) { $senha.Enabled = $c.Checked } }.GetNewClosure())
        if ($anterior.Usar -contains $item[0]) { $t.Text = $anterior.($item[0]); $c.Checked = $true }
        $campos[$item[0]] = @($c, $t, $senha)
        $script:yy += 40
    }
    $script:yy += 8
    $ok = Set-Texto (New-Object Windows.Forms.Button -Property @{ DialogResult = 'OK'; BackColor = 'Gold'; FlatStyle = 'Flat' }) $(if ($anterior) { 'Atualizar' } else { 'Instalar' }) $(if ($anterior) { 'Update' } else { 'Install' })
    $null = Add-Item $ok 300 36 140
    $nao = Set-Texto (New-Object Windows.Forms.Button -Property @{ DialogResult = 'Cancel' }) 'Cancelar' 'Cancel'
    $null = Add-Item $nao 450 36 90
    $f.AcceptButton = $ok; $f.CancelButton = $nao
    $lingua.Add_SelectedIndexChanged({ foreach ($t in $textos) { $t[0].Text = $t[1 + $lingua.SelectedIndex] } }.GetNewClosure())
    $f.ClientSize = New-Object Drawing.Size(560, ($script:yy + 56))

    if ($FotoDaJanela) {
        $f.Show(); [Windows.Forms.Application]::DoEvents()
        $img = New-Object Drawing.Bitmap($f.Width, $f.Height)
        $f.DrawToBitmap($img, (New-Object Drawing.Rectangle(0, 0, $f.Width, $f.Height)))
        $img.Save($FotoDaJanela); $f.Close(); exit 0
    }
    $resultado = $f.ShowDialog()
    $script:Idioma = @('pt', 'en')[$lingua.SelectedIndex]
    if ($resultado -ne 'OK') { Stop-Mcpro (T 'Instalação cancelada. Nada foi mudado.' 'Cancelled. Nothing was changed.') }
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
        Write-Host (T 'Marque o que quer usar na janela que abriu.' 'Choose in the window that opened.')
        $r = Select-Itens
        $interativo = $true
        $Usar = $r.Usar; $Pasta = $r.Pasta; $Banco = $r.banco; $Api = $r.api; $Site = $r.site
        $SenhaBanco = $r['senha-banco']; $SenhaApi = $r['senha-api']
    }
    if (-not ($Usar | Where-Object { $_ -ne 'audio' })) { Stop-Mcpro (T 'Nada foi marcado.' 'Nothing selected.') }
    if ($Usar -contains 'pasta') {
        if (-not $Pasta) { Stop-Mcpro (T 'Falta escolher a pasta.' 'Pick a folder.') }
        $Pasta = [IO.Path]::GetFullPath($Pasta)
        if ($Pasta.TrimEnd('\') -eq $env:USERPROFILE -or $Pasta -eq [IO.Path]::GetPathRoot($Pasta)) {
            Stop-Mcpro (T 'Escolha uma pasta específica, não o disco inteiro nem a pasta de usuário.' 'Pick a specific folder, not the whole disk or your user folder.')
        }
    }
    if ($Usar -contains 'banco') {
        if ($Banco -match '^(mysql|mariadb|postgresql|postgres|sqlserver|mssql|oracle)://[^/@\s]+@[^/\s]+/\S+$') {
            if ($Banco -match '://[^/@]*:[^/@]*@') { Stop-Mcpro (T 'Não ponha a senha no endereço; use o campo Senha.' 'Keep the password out of the address; use the Password field.') }
        }
        elseif (-not ($Banco -and (Test-Path $Banco -PathType Leaf))) { Stop-Mcpro (T 'Banco: informe um arquivo que exista ou tipo://usuario@servidor/banco.' 'Database: give an existing file or type://user@server/database.') }
        else { $Banco = (Resolve-Path $Banco).Path }
    }
    foreach ($par in @(@('api', $Api), @('site', $Site))) {
        if ($Usar -contains $par[0] -and $par[1] -notmatch '^(https://|http://(localhost|127\.0\.0\.1)[:/])') {
            Stop-Mcpro (T "$($par[0]): o endereço precisa começar com https://." "$($par[0]): the address must start with https://.")
        }
    }
}

# Senha em branco numa atualizacao: vale a anterior, somente para o mesmo endereco
function Get-SenhaAnterior($nome, $alvo) {
    $arquivo = Join-Path $Destino "senha-$nome.txt"
    if ($anterior.Usar -contains $nome -and $anterior.$nome -ceq $alvo -and (Test-Path $arquivo)) {
        ConvertTo-SecureString ((Get-Content $arquivo -Raw).Trim())
    }
}
if (-not $Desfazer) {
    if ($Usar -contains 'banco' -and -not $SenhaBanco) { $SenhaBanco = Get-SenhaAnterior 'banco' $Banco }
    if ($Usar -contains 'api' -and -not $SenhaApi) { $SenhaApi = Get-SenhaAnterior 'api' $Api }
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
    else { Write-Host (T 'Abra o Claude.' 'Open Claude.') }
}

# Liga cada conexao instalada e devolve uma linha por conexao
function Test-Ligacoes($nomes) {
    $saida = Join-Path $Destino 'teste.txt'
    Remove-Item $saida -ErrorAction SilentlyContinue
    $antes = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
    & $python (Join-Path $Destino 'src\teste.py') $Config $saida @nomes 2>$null | Out-Null
    $ErrorActionPreference = $antes
    if (-not (Test-Path $saida)) { return T 'Não consegui testar.' 'Could not run the test.' }
    $rotulos = @{ 'mcpro' = (T 'Pasta' 'Folder'); 'mcpro-banco' = (T 'Banco de dados' 'Database'); 'mcpro-api' = 'API'; 'mcpro-site' = (T 'Site' 'Website') }
    foreach ($linha in Get-Content $saida -Encoding UTF8) {
        $nome, $ok, $problema = $linha -split '\|', 3
        if ($ok -eq '1') { "$(T 'OK' 'OK')     $($rotulos[$nome]): $(T 'funcionando' 'working')" }
        else { "$(T 'FALHOU' 'FAILED')  $($rotulos[$nome]): $problema" }
    }
}

# Tela para montar o proprio servidor e ver o codigo (vem no ZIP, na pasta gerador)
function Start-Construtor {
    $env:MCPRO_SERVIDORES = Join-Path $HOME 'MCPro - meus servidores'
    $env:PYTHONUTF8 = '1'
    Start-Process $python -ArgumentList '-m', 'gerador.tela' -WorkingDirectory $Destino
}

# Janela final, com o botao Testar
function Show-Fim($nomes) {
    Add-Type -AssemblyName System.Windows.Forms, System.Drawing
    [System.Windows.Forms.Application]::EnableVisualStyles()
    $f = New-Object Windows.Forms.Form -Property @{ Text = 'MCPro'; ClientSize = '560,330'; StartPosition = 'CenterScreen'; FormBorderStyle = 'FixedDialog'; MaximizeBox = $false; TopMost = $true; Font = (New-Object Drawing.Font('Segoe UI', 10)); BackColor = 'White' }
    $titulo = New-Object Windows.Forms.Label -Property @{ Left = 20; Top = 16; Width = 520; Height = 28; Text = (T 'Pronto, o MCPro foi instalado.' 'Done, MCPro is installed.'); Font = (New-Object Drawing.Font('Segoe UI', 12, [Drawing.FontStyle]::Bold)) }
    $dica = New-Object Windows.Forms.Label -Property @{ Left = 20; Top = 50; Width = 520; Height = 44; Text = (T 'Abra o Claude e escreva: Use o mcpro para listar meus arquivos' 'Open Claude and type: Use mcpro to list my files') }
    $caixa = New-Object Windows.Forms.TextBox -Property @{ Left = 20; Top = 100; Width = 520; Height = 160; Multiline = $true; ReadOnly = $true; ScrollBars = 'Vertical'; BackColor = 'WhiteSmoke'; TabStop = $false; Text = (T 'Clique em Testar para conferir se está funcionando.' 'Click Test to check that it works.') }
    $testar = New-Object Windows.Forms.Button -Property @{ Left = 300; Top = 278; Width = 140; Height = 36; Text = (T 'Testar' 'Test'); BackColor = 'Gold'; FlatStyle = 'Flat' }
    $fechar = New-Object Windows.Forms.Button -Property @{ Left = 450; Top = 278; Width = 90; Height = 36; Text = (T 'Fechar' 'Close'); DialogResult = 'Cancel' }
    $testar.Add_Click({
            $testar.Enabled = $false
            $caixa.Text = T 'Testando, aguarde...' 'Testing, please wait...'
            $f.Refresh()
            $caixa.Text = (Test-Ligacoes $nomes) -join "`r`n"
            $testar.Enabled = $true
        })
    $f.Controls.AddRange(@($titulo, $dica, $caixa, $testar, $fechar))
    if (Test-Path (Join-Path $Destino 'gerador\tela.py')) {
        $criar = New-Object Windows.Forms.Button -Property @{ Left = 20; Top = 278; Width = 260; Height = 36; Text = (T 'Criar o meu (com o código)' 'Build my own (in Portuguese)') }
        $criar.Add_Click({ Start-Construtor })
        $f.Controls.Add($criar)
    }
    $f.CancelButton = $fechar; $f.ActiveControl = $testar
    if ($FotoDoFim) {
        $f.Show(); $testar.PerformClick(); [Windows.Forms.Application]::DoEvents()
        $img = New-Object Drawing.Bitmap($f.Width, $f.Height)
        $f.DrawToBitmap($img, (New-Object Drawing.Rectangle(0, 0, $f.Width, $f.Height)))
        $img.Save($FotoDoFim); $f.Close(); return
    }
    $null = $f.ShowDialog()
}

$testando = [bool]$Config
$uvClaude = $null
if (-not $Config) {
    if (Get-ClaudeAberto) {
        Write-Host (T 'O Claude está aberto e precisa ser fechado. Termine o que estiver fazendo nele.' 'Claude is open and must be closed. Finish what you are doing in it.') -ForegroundColor Yellow
        $resposta = Read-Host (T 'Fechar o Claude agora? (S/N)' 'Close Claude now? (Y/N)')
        if ($resposta -notmatch '^[sSyY]') { Stop-Mcpro (T 'Nada foi mudado.' 'Nothing was changed.') }
        Get-ClaudeAberto | Stop-Process -Force -ErrorAction SilentlyContinue
        Start-Sleep -Seconds 3
        if (Get-ClaudeAberto) { Stop-Mcpro (T 'Não consegui fechar o Claude. Reinicie o computador e rode de novo.' 'Could not close Claude. Restart the computer and run again.') }
        $reabrir = $true
    }

    $loja = Get-ChildItem (Join-Path $env:LOCALAPPDATA 'Claude-Data\*\claude_desktop_config.json') -ErrorAction SilentlyContinue |
        Sort-Object LastWriteTime | Select-Object -Last 1
    $comum = Join-Path $env:APPDATA 'Claude'
    if ($loja) { $Config = $loja.FullName }
    elseif (Test-Path $comum) { $Config = Join-Path $comum 'claude_desktop_config.json' }
    else { Stop-Mcpro (T 'Não achei o Claude. Instale, abra uma vez, feche e rode de novo.' 'Claude not found. Install it, open it once, close it and run again.') }
}
$uvClaude = Get-ChildItem (Join-Path (Split-Path $Config) 'uv-runtime\*\uv.exe') -ErrorAction SilentlyContinue | Select-Object -Last 1

function Read-Config {
    if ((Test-Path $Config) -and (Get-Content $Config -Raw)) {
        try { $j = Get-Content $Config -Raw -Encoding UTF8 | ConvertFrom-Json }
        catch { Stop-Mcpro (T "A configuração do Claude está com erro, nada foi mudado: $Config" "Claude settings file is broken, nothing was changed: $Config") }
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
        catch { Write-Host (T "Não mexi no ${nome}: o arquivo tem comentários ou erro: $arquivo" "${nome} skipped: the file has comments or errors: $arquivo"); return }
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
    Write-Passo (T "$nome atualizado" "$nome updated")
}

if ($Desfazer) {
    if ($VSCode) { Set-Outro 'VS Code' $VSCode 'servers' $null }
    if ($Cursor) { Set-Outro 'Cursor' $Cursor 'mcpServers' $null }
    $j = Read-Config
    foreach ($n in $NOMES + 'mcpro-teste') { $j.mcpServers.PSObject.Properties.Remove($n) }
    Save-Config $j
    if (Test-Path (Join-Path $Destino 'src\server.py')) {
        try { Remove-Item $Destino -Recurse -Force }
        catch { Write-Host (T "Algum programa ainda usa o MCPro. Feche-o e apague a pasta: $Destino" "A program is still using MCPro. Close it and delete the folder: $Destino") -ForegroundColor Yellow }
    }
    Write-Host (T 'MCPro removido. A sua pasta de arquivos não foi apagada.' 'MCPro removed. Your folder was not deleted.') -ForegroundColor Green
    Start-ClaudeDeNovo
    exit 0
}

$j = Read-Config   # confere antes de instalar qualquer coisa

# 2. Gravar os arquivos do servidor
Write-Passo (T 'Gravando os arquivos' 'Writing files') 10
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
    Write-Passo (T 'Baixando o instalador do Python (uv)' 'Downloading the Python installer (uv)') 20
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    $arq = if ($env:PROCESSOR_ARCHITECTURE -eq 'ARM64') { 'uv-aarch64-pc-windows-msvc.zip' } else { 'uv-x86_64-pc-windows-msvc.zip' }
    $url = "https://github.com/astral-sh/uv/releases/download/0.9.7/$arq"
    $pacote = Join-Path $Destino $arq
    Invoke-WebRequest $url -OutFile $pacote -UseBasicParsing
    Invoke-WebRequest "$url.sha256" -OutFile "$pacote.sha256" -UseBasicParsing
    $esperado = ((Get-Content "$pacote.sha256" -Raw) -split '\s+')[0]
    if ((Get-FileHash $pacote -Algorithm SHA256).Hash -ne $esperado) { Stop-Mcpro (T 'O arquivo baixado veio com defeito. Rode de novo.' 'The download is damaged. Run again.') }
    Expand-Archive $pacote (Join-Path $Destino 'uv') -Force
    Remove-Item $pacote, "$pacote.sha256"
}

# 4. Preparar tudo agora, para o Claude abrir sem demora
Write-Passo (T 'Preparando o Python, pode levar alguns minutos.' 'Setting up Python, it may take a few minutes.') 30
$env:UV_PYTHON_INSTALL_DIR = Join-Path $Destino 'python'
$extras = @()
if ($Usar -contains 'audio') { $extras += '--extra', 'audio' }
if ($Usar -contains 'banco' -and $Banco -match '://') { $extras += '--extra', 'banco' }
$sync = @('sync') + $extras + @('--frozen', '--link-mode=copy', '--compile-bytecode', '--python-preference', 'only-managed', '--python', '3.12', '--directory', $Destino)
& $uv @sync
if ($LASTEXITCODE -ne 0) { Stop-Mcpro (T 'Não consegui preparar o Python. Confira a internet e rode de novo.' 'Python setup failed. Check the internet and run again.') }
$python = Join-Path $Destino '.venv\Scripts\python.exe'
function Test-Instalacao {
    $antes = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
    & $python -c 'from fastmcp import FastMCP' 2>$null
    $ErrorActionPreference = $antes
    $LASTEXITCODE -eq 0
}
if (-not (Test-Instalacao)) {
    Write-Passo (T 'Consertando uma instalação incompleta' 'Repairing an incomplete install') 70
    & $uv @sync --reinstall
    if (-not (Test-Instalacao)) { Stop-Mcpro (T 'A instalação ficou incompleta. Feche os programas que usam o MCPro e rode de novo.' 'Incomplete install. Close programs using MCPro and run again.') }
}

# 5. Ligar ao Claude só o que foi marcado
Write-Passo (T 'Ligando ao Claude' 'Connecting to Claude') 90

# A senha vai cifrada pelo Windows para um arquivo; o Claude só recebe o caminho
function New-Ligacao($pode, $alvo, $senha, $nomeSenha) {
    $l = [ordered]@{ command = $python; args = @((Join-Path $Destino 'src\server.py'), '--pode', $pode, '--alvo', $alvo) }
    if ($senha) {
        $arquivo = Join-Path $Destino "senha-$nomeSenha.txt"
        Set-Content $arquivo (ConvertFrom-SecureString $senha) -Encoding Ascii
        $l.env = [pscustomobject]@{ MCPRO_SENHA_ARQUIVO = $arquivo }
    }
    elseif ($nomeSenha) {
        # sem senha agora: apaga a antiga, para nunca ser enviada a outro endereco
        Remove-Item (Join-Path $Destino "senha-$nomeSenha.txt") -ErrorAction SilentlyContinue
    }
    [pscustomobject]$l
}

# Copia o construtor, quando o instalador veio com a pasta gerador
$construtor = Join-Path $PSScriptRoot '..\gerador'
if (Test-Path (Join-Path $construtor 'tela.py')) {
    Remove-Item (Join-Path $Destino 'gerador') -Recurse -Force -ErrorAction SilentlyContinue
    Copy-Item $construtor (Join-Path $Destino 'gerador') -Recurse
    Copy-Item (Join-Path $PSScriptRoot '..\requirements.txt') $Destino -Force
}

$ligacoes = [ordered]@{}
if ($Usar -contains 'pasta') {
    New-Item -ItemType Directory -Force $Pasta | Out-Null
    $frases = Join-Path $Pasta (T 'O que pedir ao Claude.txt' 'What to ask Claude.txt')
    if (-not (Test-Path $frases)) { Set-Content $frases (T $FRASES_PT $FRASES_EN) -Encoding UTF8 }
    $ligacoes['mcpro'] = New-Ligacao 'listar,ler,buscar' $Pasta $null $null
}
if ($Usar -contains 'banco') { $ligacoes['mcpro-banco'] = New-Ligacao 'tabelas,consultar' $Banco $SenhaBanco 'banco' }
if ($Usar -contains 'api') { $ligacoes['mcpro-api'] = New-Ligacao 'api' $Api $SenhaApi 'api' }
if ($Usar -contains 'site') { $ligacoes['mcpro-site'] = New-Ligacao 'web' $Site $null $null }

# Criar servidores por conversa: em uma ligacao so, para a ferramenta nao aparecer repetida
if ($ligacoes.Count -and (Test-Path (Join-Path $Destino 'gerador\conversa.py'))) {
    $primeira = $ligacoes[0]
    $primeira.args[2] = "$($primeira.args[2]),criar"
}

foreach ($n in $NOMES + 'mcpro-teste') { $j.mcpServers.PSObject.Properties.Remove($n) }
foreach ($n in $ligacoes.Keys) { $j.mcpServers | Add-Member -NotePropertyName $n -NotePropertyValue $ligacoes[$n] }
Save-Config $j
$guardar = [ordered]@{ Idioma = $Idioma; Usar = @($Usar); Pasta = $Pasta; banco = $Banco; api = $Api; site = $Site }
[IO.File]::WriteAllText($escolhas, ($guardar | ConvertTo-Json), (New-Object Text.UTF8Encoding $false))

foreach ($outro in @(
        @{ nome = 'VS Code'; arquivo = $VSCode; lista = 'servers'; tipo = 'stdio' },
        @{ nome = 'Cursor'; arquivo = $Cursor; lista = 'mcpServers'; tipo = $null })) {
    if (-not $outro.arquivo) { continue }
    if (-not $testando) {
        $resposta = Read-Host (T "Ligar também no $($outro.nome)? (S/N)" "Also connect $($outro.nome)? (Y/N)")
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

Write-Passo (T 'Concluído' 'Finished') 100
Write-Host ''
Write-Host (T 'Pronto. No Claude, escreva: Use o mcpro para listar meus arquivos' 'Done. In Claude, type: Use mcpro to list my files') -ForegroundColor Green
if ($Usar -contains 'pasta') {
    Write-Host (T "Pasta liberada: $Pasta" "Shared folder: $Pasta")
    Write-Host (T 'Exemplos do que pedir estão na pasta, em "O que pedir ao Claude.txt".' 'Examples are in the folder, in "What to ask Claude.txt".')
}
if ($Testar) { Test-Ligacoes @($ligacoes.Keys) | ForEach-Object { Write-Host $_ } }
Start-ClaudeDeNovo
if ($interativo -or $FotoDoFim) { Show-Fim @($ligacoes.Keys) }
