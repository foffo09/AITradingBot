# Piano V1 — AITradingBot (MT5, tutto gratuito)

Branch `agents/claude-v1-review-20261124`, PR #11 (draft). Scadenza indicativa: Natale 2026.
Aggiornato a ogni fase. Lo stato dettagliato per criterio è in `docs/V1_RELEASE_REPORT.md`; il collaudo
Windows in `WINDOWS_V1_ACCEPTANCE_TEST.md`.

## Stato al 9 dicembre 2026

| Fase | Stato | Note |
|---|---|---|
| 0 Analisi | FATTA | vedi sotto |
| 1 Dati MT5 (tempo, tick, candele) | FATTA su Mac; **attende la diagnostica Windows** | calibrazione dell'ora del server, `docs/MT5_TIME.md` |
| 2 Test e CI | FATTA | job `security` (gitleaks, pip-audit, npm audit), Dependabot |
| 3 Login e avvio con un clic | DA FARE | aggancio automatico già presente su "Verifica"; mancano avvio automatico, login manuale con keyring |
| 4 Schermata unica | DA FARE | oggi l'app ha più pagine; Tailwind/shadcn/TanStack non ancora valutati |
| 5 Sicurezza | IN GRAN PARTE FATTA | loopback, cookie di sessione, Host/Origin, CSP Tauri esistono; mancano limiti di frequenza e test dedicati |
| 6 Dati, indicatori, strategie, backtest | IN GRAN PARTE FATTA | mancano: costi per strumento (spread, lotto minimo, valore punto), confronto incrociato con librerie |
| 7 Rischio e filtro eventi | PARZIALE | risk manager esiste; mancano i limiti 1%/3%/3% da file, il lotto minimo per simbolo, il semaforo eventi |
| 8 Preparazione V2 | DA FARE | solo progetto, nulla di attivo |
| 9 Collaudo, merge, pulizia | BLOCCATA | serve il collaudo Windows del proprietario e il suo via libera |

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
**Ipotesi verificata con i dati del proprietario** (4/12: +3835 s, quotazioni e candele rifiutate).
- MT5 scrive l'ora del server come epoch.
- I 3600 s sono l'offset del server, cioè UTC+1.
- I 235 s rimasti sono da attribuire all'orologio del PC o alla latenza: la diagnostica `w32tm` lo dirà.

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

**Serve dal proprietario:** `scripts/windows/diagnostica_mt5.ps1 -Symbol XAUUSD` in orario di mercato, poi
`collaudo\diagnostica_mt5.json` restituito a Claude.

## Prossimi passi (in ordine)
1. Analizzare la diagnostica Windows e correggere quello che mostra.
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
