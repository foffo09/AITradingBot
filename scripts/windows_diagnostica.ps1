<#
Diagnostica unica di collaudo V1 in SOLA LETTURA (nessun ordine, nessuna modifica al conto, ai file o al PC).
Nessun privilegio di amministratore richiesto. Dalla cartella del progetto:

  MT5 aperto sul conto Demo:   powershell -ExecutionPolicy Bypass -File .\scripts\windows_diagnostica.ps1
  MT5 chiuso:                  powershell -ExecutionPolicy Bypass -File .\scripts\windows_diagnostica.ps1 -Mt5Chiuso

Crea collaudo\diagnostica_windows_AAAAMMGG_HHMM.json e .txt (senza password, token, numero di conto o saldi).
#>
param([switch]$Mt5Chiuso)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$python = Join-Path $root '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) {
    Write-Host "KO: manca .venv. Esegui prima:  py -3.11 -m venv .venv  e  .\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt"
    exit 1
}
Set-Location $root
$arguments = @('-m', 'scripts.windows_diagnostica')
if ($Mt5Chiuso) { $arguments += '--mt5-chiuso' }
& $python @arguments
$code = $LASTEXITCODE
Write-Host ""
if ($code -eq 0) { Write-Host "ESITO: nessun KO. Incolla a Claude il contenuto del file .txt indicato sopra." }
else { Write-Host "ESITO: ci sono KO. Incolla a Claude il contenuto del file .txt indicato sopra (e il .json se te lo chiede)." }
exit $code
