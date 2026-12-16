# Avvio e test su Windows

Questa guida rapida riguarda l'applicazione corrente React/FastAPI/Tauri.
Per la procedura completa e i limiti di piattaforma consultare
[INSTALLATION_WINDOWS.md](INSTALLATION_WINDOWS.md) e
[Applicazione locale](LOCAL_APPLICATION.md). Le vecchie istruzioni basate su
Streamlit e `app.py` non sono valide per questo branch.

## Preparazione e avvio (PowerShell)

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\avvia_web.ps1 -Build
```

Arrestare con Ctrl+C nella finestra del launcher oppure eseguire
`.\arresta_web.ps1` da una seconda PowerShell. Non copiare `.env`, database o
impostazioni personali in una copia di prova.

## Test offline

Eseguire dalla root del repository:

```powershell
.\.venv\Scripts\python.exe -m compileall -q config src scripts tests
.\.venv\Scripts\python.exe -m pytest -q
npm.cmd run typecheck
npm.cmd run lint
npm.cmd test
npm.cmd run build
git diff --check
```

Registrare l'output, lo SHA e il sistema operativo su cui i comandi sono stati
eseguiti. I risultati storici non attestano l'esecuzione di questi comandi sul
checkout o sulla macchina Windows attuali. I test non richiedono credenziali,
server, broker, ordini o automazione; il guard offline in `conftest.py` deve
restare attivo.

Questa suite non equivale al collaudo manuale Windows 11 né a una prova MT5
autentica. Non collegare account Paper o MT5 per seguire queste istruzioni.
