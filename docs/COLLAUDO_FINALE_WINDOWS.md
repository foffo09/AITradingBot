# Collaudo finale V1 su Windows (conto Demo, MT5 aperto)

Circa 40 minuti. Solo conto **Demo**: nessun passo invia ordini. Non inviare mai password, numero di conto o
schermate che li mostrano. Esegui i comandi **uno per riga** in PowerShell. Se un passo è FAIL, continua con gli altri
e segnalalo nel modulo finale.

Fai il collaudo **in un giorno feriale con il mercato dell'oro aperto**. Il passo 9 si ripete poi una volta a mercato chiuso
(sabato o domenica).

## 1. Versione

```powershell
cd $HOME\AITradingBot-collaudo
```
```powershell
git status --short
```
Atteso: nessuna riga (altrimenti fermati e scrivimi quali file compaiono, senza cancellarli).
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
**Hash atteso**: lo SHA indicato nell'ultimo commento di Claude nell'issue #9 e nel report finale.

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
PASS: nessun errore. Il secondo comando installa anche `keyring` (facoltativo, per "Ricorda" nel login Demo).

## 3. Test automatici

```powershell
New-Item -ItemType Directory -Force collaudo | Out-Null
```
```powershell
.\.venv\Scripts\python.exe -m pytest -q 2>&1 | Tee-Object collaudo\pytest.txt | Select-Object -Last 3
```
```powershell
npx vitest run 2>&1 | Tee-Object collaudo\vitest.txt | Select-String "Tests"
```
PASS: `0 failed` in entrambi.

## 4. Diagnostica MT5 (sola lettura)

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\windows\diagnostica_mt5.ps1 -Symbol XAUUSD
```
PASS: 9/9 passi PASS, 200 candele su tutti i 9 timeframe, server UTC+2 (o UTC+3 in ora legale), residuo entro ±60 s.
Produce `collaudo\diagnostica_mt5.json`.

## 5. Avvio con un clic e aggancio automatico (B1)

Con MT5 **già aperto** sul conto Demo:
```powershell
powershell -ExecutionPolicy Bypass -File .\avvia_web.ps1 -Build
```
PASS se, entro circa 10 secondi e **senza premere nulla**:
- nella barra in alto compaiono "MT5: collegato", "Eventi: OPERARE", "Invio ordini disabilitato" e "Arresto di emergenza";
- la schermata passa da sola a MetaTrader 5 con XAUUSD.

## 6. Conto (valori da confrontare con MT5, scheda "Operazioni")

Nella schermata unica (Panoramica) confronta con MT5: Balance, Equity, Profitto, Margine, Margine libero, Livello margine,
numero di posizioni, valuta del conto (USD), broker, server, tipo conto "Demo".
PASS: stessi valori (al centesimo; il profitto può cambiare di pochi centesimi tra una lettura e l'altra).

## 7. Grafico, 9 timeframe, indicatori

1. Cambia l'intervallo su 1 min, 5 min, 15 min, 30 min, 1 ora, 4 ore, 1 giorno, 1 settimana, 1 mese.
   PASS: ogni volta compaiono le candele. Gli orari corrispondono a quelli di MT5 meno 2 ore (meno 3 in ora legale), perché l'app mostra l'ora UTC.
   Se compare "Scaricamento dello storico in corso", aspetta 15 s: deve sparire da solo.
2. Attiva e disattiva SMA 10, Bollinger 20, RSI 14, Stocastico, MACD, ATR 14. PASS: ogni indicatore compare e scompare.

## 8. Segnali, costi, rischio, semaforo

1. Accanto al grafico, nel pannello "Segnali", premi "Segnali e costi XAUUSD". PASS:
   - una riga per ciascuna delle 5 strategie (ACQUISTO / VENDITA / NEUTRO, con prezzo, stop loss, take profit e candela chiusa);
   - spread, lotto minimo e valore del punto uguali alle specifiche di XAUUSD in MT5 (clic destro → Specifiche);
   - la scritta "invio ordini disabilitato".
2. Nel riquadro Conto MT5 premi "Verifica rischio XAUUSD". PASS: con circa 100 USD di saldo la risposta è il rifiuto del lotto minimo, con il motivo.
3. Apri `config\eventi.json` con Blocco note, cambia `"stato": "OPERARE"` in `"stato": "BLOCCO"` e salva. Entro 5 s il badge diventa
   "Eventi: BLOCCO", e i pulsanti dei punti 1 e 2 rispondono "BLOCCO". Rimetti `"OPERARE"` e salva.
4. Premi "Arresto di emergenza". PASS: compare "Automazione ferma".

## 9. Mercato chiuso (sabato o domenica)

Avvia di nuovo l'app come al passo 5. PASS se:
- le candele compaiono comunque;
- sotto il grafico c'è "Ora server MT5: UTC+2 (misurata dai tick …)" se il broker quota crypto nel weekend, oppure "Ora server MT5: UTC+2 NON VERIFICATA (ultima misura dai tick: …)";
- i segnali sono bloccati con il motivo.

## 10. Login manuale Demo (B2)

Facoltativo, solo se hai a disposizione un secondo conto Demo. Altrimenti scrivi "non provato".

1. In MT5 esci dal conto (File → Accedi a un conto di trading → annulla, oppure chiudi la sessione).
2. Nell'app vai in Connessioni → "Accesso manuale (solo conto Demo)". Inserisci numero, server e password e premi "Accedi al conto Demo".

PASS: "MT5: collegato". Un conto reale deve essere rifiutato con il motivo.

## 11. Arresto e installer

Chiudi l'app con Ctrl+C nella finestra di PowerShell. PASS: si chiude senza errori rossi.

L'installer richiede Rust. Se `cargo --version` dà errore, salta il resto di questo passo e scrivi "installer: non provato (manca Rust)".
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
Installa l'eseguibile, avvia "AITradingBot" dal menu Start e ripeti i passi 5 e 6. Chiudi la finestra: PASS se il
servizio si ferma (nessun processo `aitradingbot-service` in Gestione attività).

## 12. Cosa mandarmi

1. `collaudo\diagnostica_mt5.json`
2. le ultime 3 righe di `collaudo\pytest.txt` e la riga "Tests" di `collaudo\vitest.txt`
3. l'hash dell'installer (passo 11)
4. per ogni passo da 5 a 11: PASS o FAIL, con il testo del messaggio se FAIL (senza dati personali)
