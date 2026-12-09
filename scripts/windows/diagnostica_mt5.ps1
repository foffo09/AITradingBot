<#
Diagnostica MT5 in SOLA LETTURA per AITradingBot (nessun ordine, nessuna modifica al conto o al sistema).
Uso, dalla cartella del progetto con MetaTrader 5 aperto su un conto Demo:
    powershell -ExecutionPolicy Bypass -File .\scripts\windows\diagnostica_mt5.ps1 -Symbol XAUUSD
Crea collaudo\diagnostica_mt5.json e collaudo\diagnostica_mt5.txt da restituire a Claude.
#>
param([string]$Symbol = 'XAUUSD')
$ErrorActionPreference = 'Continue'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$python = Join-Path $root '.venv\Scripts\python.exe'
$out = Join-Path $root 'collaudo'
New-Item -ItemType Directory -Force $out | Out-Null
Set-Location $root

Write-Host "== 1. Orologi del PC"
$now = Get-Date
$clock = [ordered]@{
    ora_locale = $now.ToString('o')
    utc = $now.ToUniversalTime().ToString('o')
    fuso_windows = (Get-TimeZone).Id
    utc_offset_windows = (Get-TimeZone).BaseUtcOffset.ToString()
}
# Scarto dell'orologio del PC rispetto all'ora di rete: sola lettura (nessuna risincronizzazione).
$strip = & w32tm /stripchart /computer:time.windows.com /samples:3 /dataonly 2>&1 | Out-String
$clock.w32tm_stripchart = $strip.Trim()
$offsets = [regex]::Matches($strip, '([+-]\d+[.,]\d+)s') | ForEach-Object { [double]($_.Groups[1].Value -replace ',', '.') }
$clock.scarto_pc_vs_rete_s = if ($offsets.Count) { [math]::Round(($offsets | Measure-Object -Average).Average, 1) } else { $null }
$clock.w32tm_status = (& w32tm /query /status 2>&1 | Out-String).Trim()
$clock | Format-List | Out-String | Write-Host

Write-Host "== 2. Terminale MetaTrader 5"
$terminal = Get-Process -Name terminal64, terminal -ErrorAction SilentlyContinue | Select-Object -First 1
$terminalInfo = [ordered]@{
    in_esecuzione = [bool]$terminal
    versione = if ($terminal -and $terminal.Path) { (Get-Item $terminal.Path).VersionInfo.FileVersion } else { $null }
}
$terminalInfo | Format-List | Out-String | Write-Host

Write-Host "== 3. Verifica API in sola lettura (9 passi, simbolo $Symbol, candele per timeframe)"
$report = Join-Path $out 'check_mt5_api.json'
& $python -m scripts.check_mt5_api --symbol $Symbol --json-out $report 2>&1 | Tee-Object (Join-Path $out 'diagnostica_mt5.txt')
$api = if (Test-Path $report) { Get-Content $report -Raw | ConvertFrom-Json } else { $null }

$summary = [ordered]@{
    generato = (Get-Date).ToUniversalTime().ToString('o')
    commit = (& git rev-parse --short HEAD).Trim()
    simbolo = $Symbol
    pc = $clock
    terminale = $terminalInfo
    server_mt5 = if ($api) { $api.account.server } else { $null }
    valuta_conto = if ($api) { $api.account.currency } else { $null }
    offset_server_misurato = if ($api) { $api.clock } else { $null }
    scarto_grezzo = if ($api) { $api.raw_server_gap } else { $null }
    candele_per_timeframe = if ($api) { $api.bars_per_timeframe } else { $null }
    passi = if ($api) { $api.steps } else { $null }
}
$summary | ConvertTo-Json -Depth 6 | Set-Content -Encoding UTF8 (Join-Path $out 'diagnostica_mt5.json')
Write-Host ""
Write-Host "Fatto. Restituisci a Claude: collaudo\diagnostica_mt5.json (non contiene password, numero di conto o saldi)."
Write-Host "Se 'scarto_pc_vs_rete_s' supera qualche secondo, l'orologio del PC e' sfasato: e' la spiegazione del residuo."
