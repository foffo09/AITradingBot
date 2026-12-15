# Piano V1 — AITradingBot (MT5, tutto gratuito)

Branch `agents/claude-v1-review-20261124`, PR #11 (draft). Scadenza indicativa: Natale 2026.
Aggiornato a ogni fase. Lo stato dettagliato per criterio è in `docs/V1_RELEASE_REPORT.md`; il collaudo
Windows in `docs/COLLAUDO_WINDOWS.md` (diagnostica unica `scripts/windows_diagnostica.ps1`).
Contratto in vigore: `CONTRATTO_CHIUSURA_V1.md` (15/12).

## Stato al 10 dicembre 2026 — punti del prompt finale

Legenda: FATTO = fatto e provato su Mac o in CI · PARZIALE · NON FATTO · DA PROVARE SU WINDOWS.

| Punto | Stato | Prova |
|---|---|---|
| A1 Ora del server MT5 | FATTO · confermato su Windows il 10/12 | +7200 s (UTC+2), residuo 0, 9/9 PASS su `ec80b59` |
| A2 W1 e MN1 | FATTO · confermato su Windows l'11/12 (W1 0,61 s, MN1 0,03 s) | primo scaricamento oltre 30 s (30,25 s) gestito: stato "scaricamento storico in corso", riconnessione automatica, al massimo 3 tentativi, nessuna candela inventata (`test_history_download_timeout_reports_loading…`) |
| A3 Riconnessione dopo timeout, diagnostica su tutti i timeframe | FATTO su Mac · DA PROVARE SU WINDOWS | `needs_reconnect`, ciclo su 9 timeframe isolati |
| A4 Messaggi distinti | FATTO | fasi `platform`/`import`/`terminal_not_running`/`initialize`/`terminal_info`/`account`; codici MT5 −6, −10001…−10005 con il passo da fare; mercato chiuso o feed fermo; storico e dati non validi |
| A5 Ora legale nello storico | LIMITE NOTO | non correggibile senza le regole del fuso del broker; segnalato sotto il grafico e in `docs/MT5_TIME.md` |
| A6 Grafico a mercato chiuso | FATTO su Mac · DA PROVARE SU WINDOWS | calibrazione su crypto 24/7 oppure ultimo offset misurato sullo stesso server (≤ 31 giorni) mostrato NON VERIFICATO con data, segnali bloccati; `docs/MT5_TIME.md` |
| B1 Avvio con un clic e aggancio automatico | FATTO su Mac · DA PROVARE SU WINDOWS | all'avvio (solo Windows) un tentativo di aggancio in sola lettura al terminale già aperto, senza mai avviarlo; `AITB_MT5_AUTOCONNECT=0` lo disattiva; launcher, arresto, istanza unica e cartella dati invariati; `test_mt5_is_attached_once_at_start_up_when_enabled` |
| B2 Login manuale solo Demo, keyring facoltativo | FATTO su Mac · DA PROVARE SU WINDOWS | `POST /api/v1/connections/mt5/login` e modulo in Connessioni: solo se nessun conto è attivo, conto reale rifiutato, password mai restituita o registrata; "Ricorda" usa il portachiavi di sistema (`keyring` 25.7.0, facoltativo); `test_login_*` |
| C Schermata unica | FATTO su Mac · DA PROVARE SU WINDOWS | Panoramica = schermata unica: barra fissa con stato MT5, "Invio ordini disabilitato" e "Arresto di emergenza" su ogni pagina; grafico grande con strumento, timeframe e indicatori attivabili; card conto nella valuta reale; segnali compatti a fianco del grafico (MT5); strategie e backtest, diagnostica e connessioni, impostazioni a scomparsa (montati solo se aperti); passa da sola a MT5/XAUUSD quando il servizio si è agganciato; Streamlit già rimosso (`test_streamlit_retired.py`); test frontend + verifica end-to-end in `scripts/check_local_service.py` (eseguita dalla CI sul servizio vero e sul binario) |
| D1 Indicatori (SMA 10, BB 20, RSI 14, Stoch %K, MACD, ATR 14) | FATTO | `tests/test_indicators.py` |
| D2 Strategie configurabili (SMA, RSI, MACD, Bollinger, Breakout) | FATTO | `tests/test_indicator_strategies.py`; backtest configurabile; con MT5 tutte e 5 generano segnali (D3) |
| D3 Segnali BUY/SELL/NEUTRAL con SL/TP | FATTO su Mac · DA PROVARE SU WINDOWS | `GET /api/v1/signals/mt5` + pulsante "Segnali e costi": 5 strategie sull'ultima candela chiusa, SL/TP da ATR14 e struttura attorno a bid/ask live; bloccati senza tick live, con orologio non verificato, spread anomalo (> 0,5 × ATR14) o MT5 non collegato; `tests/test_mt5_signals.py` |
| D4 Backtest (costi, SL/TP, drawdown, buy and hold, walk-forward) | FATTO | `src/backtesting/engine.py`, walk-forward SMA |
| D5 Costi per simbolo (spread, lotto minimo, valore punto, volatilità) | FATTO su Mac · DA PROVARE SU WINDOWS | spread (prezzo e punti), lotto minimo e passo, valore di un punto per lotto, ATR14 letti da MT5 nello stesso pannello |
| E Limiti di rischio 1% / 3% / 3% da file, lotto minimo | FATTO su Mac · DA PROVARE SU WINDOWS | `config/risk_limits.json`, `src/risk/mt5_lot.py`; lotto minimo e valore del tick letti da MT5, rischio aperto solo con stop loss, perdita del giorno; `GET /api/v1/risk/mt5` e pulsante "Verifica rischio" nel riquadro Conto MT5 |
| F1 Sicurezza backend (127.0.0.1, sessione, Host/Origin, CSP Tauri) | FATTO | `test_local_service.py`, `tauri.conf.json` |
| F2 Limiti di frequenza | FATTO | `src/api/rate_limit.py`: login MT5 5 tentativi ogni 5 minuti, connessioni 10/min, sessione 30/min, API 600/min, risposta 429 con Retry-After; `tests/test_security_local.py` (anche: ogni route API senza sessione → 401, Host estraneo → 403, Origin estraneo → 403, token e password mai nei log) |
| F3 Elenco librerie (scopo, versione, licenza) | FATTO | `THIRD_PARTY_NOTICES.md` con colonna Scopo, generata da `scripts/third_party_notices.py`; licenze di `keyring` e dipendenze verificate dai wheel |
| G Semaforo eventi, progetto V2 | FATTO | `config/eventi.json` (OPERARE/PRUDENZA/BLOCCO, eventi con orario UTC) letto da `src/risk/events.py`: BLOCCO ferma segnali e verifica rischio, PRUDENZA dimezza il rischio per operazione, file illeggibile = BLOCCO; badge "Eventi" nella barra in alto; `tests/test_events.py`; V2 solo come documento in `docs/PROGETTO_V2.md` |
| H1 Nessun ordine verificato nel codice | FATTO | `tests/test_no_orders.py`: scansione di tutto il repository, elenco consentito vuoto |
| H2 Conto reale lungo tutto il flusso | FATTO su Mac · DA PROVARE SU WINDOWS | rifiutato in aggancio, login, quotazioni, candele, rischio, API; l'API MT5 non ha logout: il messaggio dice di cambiare conto in MT5 |
| H3 File eventi mancante = BLOCCO | FATTO | `tests/test_events.py`; file predefiniti inclusi nel servizio Windows |
| H4 Soglia spread configurabile | FATTO su Mac · DA PROVARE SU WINDOWS | `MT5_MAX_SPREAD_PRICE` (0,1% predefinito, non validato su broker reale); spread reale nella diagnostica (`S-…`) |
| H5 Password e keyring | FATTO | `tests/test_mt5_credentials.py`: keyring assente o guasto, nessuna password in log, eccezioni o risposte |
| H6 Push solo a suite verde | FATTO | `scripts/verifica.sh` (si ferma al primo errore), `scripts/push_verificato.sh`, hook facoltativo `.githooks/pre-push` |
| H7 Causa dell'offset 3835 s | DA PROVARE SU WINDOWS | ipotesi documentata in `docs/MT5_TIME.md` (tick fermo, UTC+2); conferma dai controlli `T-…` della diagnostica |
| Collaudo Windows finale | DA PROVARE SU WINDOWS | `docs/COLLAUDO_WINDOWS.md`, `scripts/windows_diagnostica.ps1` |

## Fase 0 — analisi (9/12)
- **Architettura:**
  - frontend React+TS+Vite (`frontend/src`);
  - backend FastAPI (`src/api/local_app.py`) con worker MT5 in un processo separato (`src/broker/mt5_process.py`, `mt5_readonly.py`);
  - ledger SQLite per Demo e Simulazione (`src/simulation`), rischio (`src/risk`), backtest (`src/backtesting`);
  - shell Tauri 2 (`src-tauri`), launcher PowerShell (`avvia_web.ps1`, `scripts/start_local.py`).
- **Branch:** 27 remoti. 26 sono interamente contenuti nel branch V1. `mie-modifiche` ha 1 commit unico (`1afd8fb`, 3/11,
  Streamlit/OMEGA con automazione Paper): escluso dalla V1 e conservato. Dettaglio in `docs/MASTER_AUDIT.md`.
  Nulla è stato eliminato.
- **Test di partenza su `eb99771`:** pytest 973/2 saltati, Vitest 92, tsc, ESLint, build, Ruff verdi; CI 5/5 verde.
  Nessun fallimento da correggere.
- **Segreti:** scansione della cronologia git (tutti i branch) con pattern per chiavi AWS, GitHub, Slack, Google,
  Alpaca, chiavi private e password scritte nel codice: nessun risultato. Da ora gitleaks controlla l'intera
  cronologia in CI.
- **Notion:** non collegato a questa sessione; l'Agent Operating Guide non è stata letta.

## Fase 1 — dati MT5
**Verificato sul Windows del proprietario il 10/12** (TenTrade-Server): MT5 scrive l'ora del server come epoch.
L'offset misurato è +7200 s (UTC+2), il residuo è 0 e il PC è allineato all'ora di rete. L'ipotesi del 4/12
("UTC+1 più 235 s") **non è confermata**: quel +3835 s era uno scarto grezzo letto su un tick non fresco.

**Cosa fa ora il codice:**
- misura l'offset da tick che avanzano, lo arrotonda al quarto d'ora e lo rimisura a ogni lettura (ora legale
  compresa);
- converte in UTC sia i tick sia le candele;
- mostra il residuo e blocca i segnali sopra `MT5_MAX_CLOCK_SKEW_SECONDS` (60 s);
- a mercato chiuso senza calibrazione mostra N/D, mai un offset predefinito;
- chiama `symbol_select` prima di leggere;
- usa XAUUSD come strumento predefinito.

**Rischi residui:**
- lo storico precedente a un cambio d'ora del server resta spostato di un'ora;
- l'API Python non espone gli orari delle sessioni di trading, quindi "mercato chiuso" e "feed fermo" non sono
  distinguibili.

**Serve dal proprietario:** ripetere la diagnostica sul nuovo commit per confermare W1 e MN1.

## Prossimi passi (in ordine)
1. Confermare W1 e MN1 sul Windows del proprietario.
2. Fase 7, rischio:
   - limiti 1% / 3% / 3% da file di configurazione;
   - lotto minimo e valore del punto per simbolo, letti da MT5;
   - messaggio esplicito quando con circa 100 USD il lotto minimo di XAUUSD supera il rischio consentito.
3. Fase 3: avvio con un clic e aggancio automatico al terminale; login manuale solo Demo, con keyring opzionale.
4. Fase 4: schermata unica (grafico XAUUSD al centro, card essenziali, pannelli a scomparsa), valutando
   Tailwind/shadcn/TanStack Query solo se riducono codice.
5. Fase 7, filtro eventi: semaforo da file locale modificabile; una fonte web solo se i suoi termini lo consentono.
6. Fase 8: progetto della V2, senza attivarla.

## Regole che restano valide
- Solo Demo.
- Invio ordini disabilitato e automazione `STOPPED`.
- Nessun offset inventato e nessun dato inventato.
- Niente merge e niente eliminazione di branch senza via libera esplicito.
