# Collaudo V1 su Windows (conto Demo)

Circa 20 minuti. Solo conto **Demo**. Nessun passo invia ordini, modifica il conto, cambia impostazioni del PC o
richiede privilegi di amministratore. Non inviare mai password, numero di conto o schermate che li mostrano.

Apri PowerShell **nella cartella del progetto** ed esegui i comandi **uno per riga**. Fallo in un giorno feriale
con il mercato dell'oro aperto; il passo 5 si fa con MT5 chiuso.

## 1. Versione da collaudare

```powershell
git status --short
```
Atteso: nessuna riga. Se compaiono file, fermati e scrivi a Claude quali sono, senza cancellarli.
```powershell
git fetch origin
```
```powershell
git switch agents/claude-v1-review-20261124
```
```powershell
git pull --ff-only
```
```powershell
git rev-parse --short HEAD
```
Atteso: lo SHA indicato da Claude nel messaggio che ti chiede il collaudo.

## 2. Dipendenze

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```
```powershell
.\.venv\Scripts\python.exe -m pip install -r packaging\backend\requirements-mt5.txt
```
```powershell
npm ci
```
Se `.venv` non esiste, prima: `py -3.11 -m venv .venv`.

## 3. Test automatici

```powershell
.\.venv\Scripts\python.exe -m pytest -q -x
```
```powershell
npx vitest run
```
Atteso: `0 failed` in entrambi.

## 4. Diagnostica unica con MT5 aperto

Apri MetaTrader 5 sul conto Demo, poi:
```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\windows_diagnostica.ps1
```
Lo script, in sola lettura:
- controlla Python, la versione del pacchetto MetaTrader5 e il terminale;
- legge lo sfasamento dell'orologio del PC (`w32tm`);
- legge broker, server, valuta e tipo di conto e verifica che sia Demo;
- per EURUSD, XAUUSD e un simbolo crypto (nomi letti dal terminale, anche con suffissi):
  - separa ora locale di Windows, UTC, ora del server, orario del tick e della candela;
  - misura spread e costi e li confronta con la soglia `MT5_MAX_SPREAD_PRICE`;
- avvia il servizio e verifica l'aggancio automatico, senza premere nulla;
- controlla le candele sui 9 timeframe, i segnali, l'automazione STOPPED, l'invio ordini disabilitato e il semaforo;
- controlla che la password di prova e il token di sessione non compaiano mai nei log.

Crea `collaudo\diagnostica_windows_AAAAMMGG_HHMM.json` e `.txt`.

## 5. Diagnostica con MT5 chiuso

Chiudi MetaTrader 5, poi:
```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\windows_diagnostica.ps1 -Mt5Chiuso
```
Atteso: il servizio parte, non si aggancia e non scrive errori.

## 6. Avvio dell'app

Riapri MetaTrader 5 sul conto Demo, poi:
```powershell
powershell -ExecutionPolicy Bypass -File .\avvia_web.ps1 -Build
```
Fai la checklist della sezione 8, poi chiudi con Ctrl+C.

## 7. Installer (facoltativo)

Serve Rust. Se il primo comando dà errore, scrivi "installer: non provato (manca Rust)" e salta il resto.
```powershell
cargo --version
```
```powershell
.\.venv\Scripts\python.exe -m pip install -r packaging\backend\requirements.txt
```
```powershell
.\.venv\Scripts\python.exe scripts\build_backend.py
```
```powershell
npm run desktop:build -- --bundles nsis --no-sign
```
```powershell
Get-ChildItem src-tauri\target\release\bundle\nsis\*.exe | Get-FileHash -Algorithm SHA256
```
Installa, avvia "AITradingBot" dal menu Start e ripeti la checklist.

## 8. Checklist manuale (quello che lo script non vede)

| # | Cosa guardare | OK se |
|---|---|---|
| C1 | Barra in alto | "MT5: collegato", "Eventi: OPERARE", "Invio ordini disabilitato" e "Arresto di emergenza" sempre visibili |
| C2 | Conto | Balance, Equity, Margine e valuta USD uguali alla scheda Operazioni di MT5; nessun importo in EUR senza "≈" e cambio EURUSD |
| C3 | Grafico | Candele senza deformazioni (né schiacciate né tagliate) su 1 min, 1 ora, 1 giorno e 1 mese; indicatori che compaiono e scompaiono |
| C4 | Segnali e costi | Una riga per strategia, con la scritta "invio ordini disabilitato" |
| C5 | Arresto di emergenza | Premuto, compare "Automazione ferma" |
| C6 | Finestra stretta | Ridimensionando la finestra, nessun testo sovrapposto |
| C7 | Pagina unica (V1.1) | Le voci Conto, Grafico, Segnali, Rischio, Backtest e Stato portano alla sezione giusta; Backtest apre il suo pannello |
| C8 | Animazioni (V1.1) | Leggere, mai sopra grafico o numeri; in Stato → Impostazioni → Animazioni "Disattivate" si fermano, anche dopo il riavvio |

## 9. Cosa incollare a Claude

1. Il contenuto dei due file `.txt` dei passi 4 e 5.
2. Le ultime righe di pytest e la riga "Tests" di Vitest.
3. La checklist C1–C8, con OK o KO e una frase per ogni KO.
4. Facoltativo: l'hash dell'installer.
