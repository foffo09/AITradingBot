# Usare l'applicazione locale

L'interfaccia corrente usa React e TypeScript, serviti dal servizio locale
FastAPI; la versione desktop usa Tauri. Non avviare Streamlit né `app.py`:
non fanno parte dell'applicazione corrente. Per i contratti e i limiti vedere
[Applicazione locale](LOCAL_APPLICATION.md).

## Avvio per sviluppo

### Windows (PowerShell)

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\avvia_web.ps1 -Build
```

Il launcher compila e avvia l'interfaccia locale. Fermarlo con Ctrl+C oppure,
da una seconda PowerShell, eseguire:

```powershell
.\arresta_web.ps1
```

### macOS / Linux

```sh
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
npm ci
npm run build
.venv/bin/python -m scripts.start_local
```

Il servizio stampa l'indirizzo locale `127.0.0.1`. Da un'altra finestra,
usare `.venv/bin/python -m scripts.start_local --stop` per arrestarlo.
Per installazione desktop e dettagli aggiuntivi, consultare
[README](../README.md) e [guida applicazione locale](LOCAL_APPLICATION.md).

## Uso in sola lettura

Per questa verifica selezionare **Demo** e non collegare account Paper o MT5.
La fonte sintetica Demo è indicata come tale: non rappresenta prezzi reali né
previsioni. Non premere azioni che modificano ledger o automazione; nessun
segnale autorizza l'invio di ordini. La barra di sicurezza deve restare visibile
con gli ordini disabilitati e l'automazione ferma.

L'app è una sola pagina con sei sezioni: Conto, Grafico, Segnali, Rischio,
Backtest e Stato. La barra laterale porta alla sezione scelta e, per Backtest,
apre il pannello. Watchlist, ordini, storico, automazione, connessioni e
impostazioni sono pannelli a scomparsa: si aprono cliccando il titolo. Fonte,
unità, valuta del conto e timestamp vanno letti insieme ai numeri. Se un dato
manca o non è verificabile, l'interfaccia deve mostrare `N/D` e il motivo:
non interpretarlo come zero e non sostituirlo con valori del mock di design.

## Controlli automatici

Da una venv Python preparata e con Node/npm disponibili, eseguire dalla root:

```sh
python -m compileall -q config src scripts tests
python -m pytest -q
npm run typecheck
npm run lint
npm test
npm run build
```

I test Python sono offline e protetti da `conftest.py`; non disabilitare le
guardie e non inserire credenziali reali. Questi controlli non attestano la
resa manuale su Windows, la connessione a broker o un conto autentico. Per le
evidenze specifiche per piattaforma consultare [matrice test](MATRICE_TEST.md).
