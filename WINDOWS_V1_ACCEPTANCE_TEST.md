# Collaudo V1 su Windows 11 con MT5 Demo — procedura unica

Una sola sequenza, da eseguire dall'inizio alla fine (circa 30 minuti). Ogni sezione dice cosa fare, cosa
aspettarsi e quando è **PASS** o **FAIL**. Alla fine (sezione 13) c'è il modulo da restituire a Claude.

Regole: solo conto **Demo**. Nessun comando cancella dati, nessun passo invia ordini. Non incollare mai password,
numero di conto o screenshot che li mostrano.

## 0. Versione da collaudare

| Voce | Valore |
|---|---|
| Repository | `foffo09/AITradingBot` |
| Branch | `agents/claude-v1-review-20261124` (PR #11) |
| Commit | il più recente del branch: il suo SHA è indicato nell'ultimo commento di Claude nell'issue #9 |

## 1. Requisiti (una tantum)

- Windows 10/11 x64; Python 3.11 (`py -3.11 --version`); Git; Node ≥ 22.12 (`node --version`).
- MetaTrader 5 installato, **aperto**, collegato a un conto **Demo**. Strumento principale: `XAUUSD` (l'app lo
  aggiunge da sola al Market Watch; se il broker usa un altro nome, usalo ovunque al posto di `XAUUSD`).
- Il checkout esistente del progetto (non serve un nuovo clone).

## 2. Controlli preliminari e aggiornamento

Apri PowerShell **nella cartella del progetto**.

```powershell
git status --short
```
Atteso: nessuna riga. Se compaiono file modificati **fermati** e scrivi a Claude quali sono (non cancellarli).

```powershell
git fetch origin
git switch agents/claude-v1-review-20261124
git pull --ff-only
git log -1 --format="%h %s"
```
PASS: lo SHA stampato coincide con quello dell'ultimo commento di Claude nell'issue #9.

Se è aperta una vecchia istanza dell'app, chiudila ora (Ctrl+C nella sua finestra).

## 3. Dipendenze

```powershell
if (-not (Test-Path .\.venv)) { py -3.11 -m venv .venv }
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pip show MetaTrader5 | Select-String Version
npm ci
```
PASS: `Version: 5.0.6231` e nessun errore di installazione.

## 4. Test automatici su Windows

```powershell
New-Item -ItemType Directory -Force collaudo | Out-Null
.\.venv\Scripts\python.exe -m pytest -q 2>&1 | Tee-Object collaudo\pytest.txt | Select-Object -Last 3
npx vitest run 2>&1 | Tee-Object collaudo\vitest.txt | Select-String "Tests"
```
PASS: pytest `0 failed` (circa 975 passati su Windows); Vitest `0 failed`.

## 5. Diagnostica MT5 (solo lettura, simbolo XAUUSD)

Con MT5 aperto su un giorno feriale (mercato dell'oro aperto):
```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\windows\diagnostica_mt5.ps1 -Symbol XAUUSD
```
Produce `collaudo\diagnostica_mt5.json`. Contiene:
- ora locale e UTC del PC;
- scarto dell'orologio del PC dall'ora di rete (`w32tm`, sola lettura);
- versione del terminale, server e valuta del conto;
- offset del server misurato dai tick;
- candele per ciascuno dei 9 timeframe;
- l'esito dei 9 passi qui sotto.

| Passo | PASS se | Se FAIL |
|---|---|---|
| 1 SDK | `imported` | ripeti la sezione 3 |
| 2 terminale | `running` | MT5 non aperto o installazione non standard |
| 3 worker | `started` | allega tutto l'output |
| 4 connessione | `read-only, verified` | leggi il motivo: conto non Demo, terminale non connesso al server |
| 5 conto | `currency/server present` | allega l'output |
| 6 quotazione | `digits 5` (3 per le coppie JPY) | se c'è "… s vs UTC" vedi passo 8 |
| 7 candele | `200 bars` (e un numero > 0 per ogni timeframe in `bars_per_timeframe`) | "Symbol … is not available": usa il nome esatto del broker |
| 8 orari | `server UTC+2 h measured from live XAUUSD ticks; PC clock skew` entro ±60 s (TenTrade, 10/12: UTC+2, skew 0) | skew oltre 60 s: sincronizza l'ora di Windows (Impostazioni → Ora e lingua → Sincronizza ora) e ripeti; "not calibrated": mercato chiuso, riprova in orario di mercato |
| 9 chiusura | `service exit 0` | allega l'output |

In fondo: `MT5 API CHECK: PASS`. La riga `MT5 MARKET READ` dice se le candele sono state accettate.

Causa del vecchio errore "Terminal worker failed or exceeded its deadline": il servizio teneva un thread
bloccato sulla stessa pipe di input che il worker ereditava, e il worker non partiva mai. È stato corretto alla
radice (pipe privata non ereditabile, input del worker su NUL), senza aumentare i timeout; il passo 3 lo
verifica sul tuo PC.

## 6. Avvio dell'app

```powershell
.\avvia_web.ps1 -Build
```
PASS: si apre il browser su `http://127.0.0.1:<porta>`; la finestra PowerShell resta aperta (annota la porta).
Se invece segnala un avvio precedente rimasto appeso, usa una sola volta `.\avvia_web.ps1 -Build -RecoverStale`.

## 7. Collegamento MT5 e conto

1. **Connessioni** → **Verifica MetaTrader 5**.
   PASS: stato `connected` e l'app passa da sola al contesto **MetaTrader 5**.
2. **Panoramica**, riquadro "Conto MT5". Compila la tabella confrontando con MT5 (finestra Terminale → Trading):

| Campo | App | Terminale MT5 | Uguale? |
|---|---|---|---|
| Server | | | |
| Broker | | | |
| Tipo conto | "Demo (verificato dal terminale)" | Demo | |
| Balance (con valuta) | | | |
| Equity | | | |
| Margine | | | |
| Margine libero | | | |
| Posizioni / ordini pendenti | | | |

PASS: tutti uguali (Equity e margini possono differire di pochi centesimi per il movimento dei prezzi).
Un campo che il terminale non fornisce deve essere `N/D`, mai `0`. Non deve comparire 10.000 USD.

## 8. Valuta (EUR)

- Conto in **EUR**: gli importi sono come `1.234,56 €`, nessuna conversione. PASS se coincidono col terminale.
- Conto in **altra valuta** (es. USD): importo nella valuta del conto e sotto `≈ … € · EURUSD 1,0xxxx · ora`,
  oppure `Controvalore EUR: N/D`. PASS se il cambio mostrato è quello di EURUSD in MT5 in quel momento.

## 9. Grafici e timeframe

**Mercati**, contesto MetaTrader 5, strumento XAUUSD (predefinito).

1. Per ciascun intervallo **1 min, 5 min, 15 min, 30 min, 1 ora, 4 ore, 1 giorno, 1 settimana, 1 mese**: le
   candele compaiono, prezzi con 5 decimali, nessuna candela "esplosa".
   PASS per intervallo. Sotto il grafico deve comparire "Ora server MT5: UTC+… · scarto orologio PC … s".
2. Intervallo 1 ora: confronta l'**ultima candela chiusa** con MT5 (grafico H1, finestra Dati con Ctrl+D):
   Open/High/Low/Close uguali. L'orario dell'app (UTC) deve essere quello di MT5 meno l'offset del server
   (es. candela MT5 delle 14:00 con server UTC+2 = 12:00 UTC nell'app).
3. Bid/Ask sopra il grafico: uguali a Market Watch, oppure `N/D` con il motivo, e le candele restano visibili.
4. Attiva SMA10, BB20, RSI14, Stoch %K, MACD, ATR14: ognuno nel suo pannello; nelle prime barre la linea
   manca (N/D), poi compare.
5. Zoom con rotella, trascinamento, pulsante "Adatta", crosshair con OHLC in alto: funzionano.
6. Scrivi `EURUSD` in "Simbolo broker" e premi Invio: il grafico passa a EURUSD con 5 decimali.

## 10. Strategie e backtesting

**Backtesting** (contesto Demo e poi MetaTrader 5):

1. Per ogni strategia (SMA, RSI, MACD, Bollinger, Breakout) con i valori predefiniti premi "Esegui backtest"
   due volte. PASS: risultati identici; se ci sono operazioni, commissioni/spread/slippage > 0.
2. Metti RSI "Ipervenduto" a 80. PASS: errore di parametro, nessun risultato.
3. **Segnali**: la proposta mostra direzione e motivo; se è BUY/SELL valida, nel grafico compaiono le linee
   tratteggiate "Proposta … ingresso / Stop loss teorico / Take profit teorico". Nessun pulsante invia ordini.

## 11. Sicurezza e riconnessione

1. **Stato sistema**: "Invio ordini: disabilitato"; in basso a sinistra "Automazione ferma".
2. Chiudi MetaTrader 5. Premi "↻ Aggiorna dati". PASS: conto `N/D` con motivo, nessun valore vecchio, nessun
   10.000 USD.
3. Riapri MT5 (Demo), **Connessioni** → **Verifica MetaTrader 5**. PASS: torna `connected` con i valori corretti.

## 12. Chiusura e log

Nella finestra dell'app premi Ctrl+C. Poi:
```powershell
$port = <porta annotata al punto 6>
Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
Get-Process | Where-Object { $_.ProcessName -like "*aitradingbot*" }
```
PASS: entrambi i comandi non stampano nulla (porta libera, nessun processo rimasto).

I file da allegare sono in `collaudo\`: `pytest.txt`, `vitest.txt`, `mt5_check.txt`. Controlla che non
contengano il numero di conto (non dovrebbero) e cancella a mano il nome del server se preferisci.

## 13. Risultato da restituire a Claude

Incolla nella chat o come commento nell'issue #9:

```text
SHA collaudato:
Sezione 2 aggiornamento: PASS / FAIL
Sezione 3 dipendenze: PASS / FAIL
Sezione 4 test automatici: pytest … passati / … falliti; vitest … / …
Sezione 5 diagnostica: allega collaudo\diagnostica_mt5.json (o incolla le 9 righe PASS/FAIL)
Sezione 7 conto: tabella compilata (senza numero di conto)
Sezione 8 valuta: valuta del conto … ; PASS / FAIL
Sezione 9 grafici: intervalli OK … ; intervalli con errore … ; confronto H1: uguale / diverso (orari MT5 … / app …)
Sezione 10 strategie: PASS / FAIL (quale)
Sezione 11 sicurezza e riconnessione: PASS / FAIL
Sezione 12 chiusura: PASS / FAIL
Note:
```

Claude analizza il risultato, corregge, pubblica un nuovo SHA e aggiorna questa procedura; poi si ripete dalla
sezione 2.
