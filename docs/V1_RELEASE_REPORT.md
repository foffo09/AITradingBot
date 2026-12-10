# AITradingBot v1.0 — report di release (aggiornato al 30 novembre 2026)

**Decisione: V1.0 NON APPROVATA per la release pubblica; candidata privata pronta per il collaudo del
proprietario.** I controlli tecnici eseguibili dagli agenti sono PASS (sotto). Restano aperti:
1. la prova MT5 Demo reale su Windows 11 (BLOCKED: solo il proprietario);
2. le revisioni indipendenti di Codex e Gemini (NON VERIFICATO: richieste, nessuna risposta);
3. licenza del progetto, firma Authenticode / Developer ID, notarizzazione, approvazione del merge
   (BLOCKED: decisioni del proprietario).

L'SDK MetaTrader5 viene incluso nell'installer Windows (decisione del proprietario, 25/11/2026).

Nessun merge su `main`, nessuna release. Trading reale disattivato, MT5 solo lettura,
`order_submission = disabled`, automazione `STOPPED`.

## Candidata
- **Branch:** `agents/claude-v1-review-20261124` (PR draft #11 verso `main`, contiene #7, #8 e #10). La
  storia è conservata, senza force-push. Coordinamento nell'issue #9.
- **Stabilizzazione del 25/11:** branch `agents/claude-v1-stabilization-20261125`, integrato nella PR #11 con
  fast-forward. Commit:
  - `b288890`: formatter di Codex (numeri piccoli, orari senza offset), applicato invariato dal suo diff
    pubblicato nell'issue;
  - `9db868d`: precisione dei prezzi dello strumento;
  - `47f91d0`: test diagnostica;
  - `a404e82`: script di verifica MT5 in 9 passi;
  - `f54279d`: versione di schema e backup del ledger;
  - `9e0898d`: NOTICE con MetaTrader5;
  - `1aeba37`: chiusura del servizio su Windows senza traceback;
  - `49079ab`: build Windows che rifiuta di produrre l'installer senza l'SDK MetaTrader5.
- **Stabilizzazione del 27/11** (stessa PR, senza nuovi branch): conto MT5 con broker (`company`) e tipo conto
  verificato; licenza MIT di MetaTrader5 verificata nel wheel e spedita nel sidecar (`--copy-metadata`);
  `THIRD_PARTY_NOTICES.md` incluso nell'installer.
- **Non integrati:** commit Codex `11696c1` (handshake versionato) e `b7eb4b3` (migrazioni SQLite). Il 27/11
  non esistono né nel clone né su GitHub ("No commit found for SHA"); il branch
  `agents/codex-v1-integration-20261124` non è sul remote. La candidata copre gli stessi temi
  (`api_version`, identità del processo; `user_version`, backup e rifiuto delle versioni future).
- **Branch:** audit dei 27 branch remoti in `MASTER_AUDIT.md`. 26 sono già interamente nella candidata;
  `mie-modifiche` (Streamlit/OMEGA con automazione Paper) resta escluso e intatto.

## Correzioni del 25/11
| Problema | Correzione | Prova |
|---|---|---|
| Prezzi arrotondati a 4 decimali: EURUSD 1,08345 e 1,08347 entrambi "1,0835"; 0,00015 → "0,0002" | MT5 dichiara `symbol_info.digits` per strumento (EURUSD 5, USDJPY 3), Demo/Simulazione dichiarano 2; `price()` usa quei decimali, zeri finali compresi. Se la precisione è ignota usa 10 cifre significative. La scala del grafico usa la stessa precisione. | `format.test.ts` (forex, JPY, valori nulli, precisione non valida), `test_bars_carry_only_broker_declared_price_digits` |
| Test Windows instabile: `'100'` cercato nell'intera diagnostica (corrispondeva al PID 10044) | controllo strutturato: nessun campo conto e nessun valore del saldo nella diagnostica, PID escluso; controllo provato da un test dedicato | `test_leak_check_flags_account_values_but_not_a_pid_containing_the_same_digits` |
| Ora del server MT5 diversa da UTC (R8) | nessun offset inventato: tick e candele "nel futuro" sono scartati, con lo scarto misurato nel messaggio. Senza dati verificati la proposta resta `NO_TRADE`. | `test_server_time_ahead_of_utc_is_reported_not_converted` |
| Verifica Windows senza quotazioni né orari | `check_mt5_api`: 9 passi read-only con PASS/FAIL, età della quota e della candela rispetto a UTC, codice di uscita del servizio | `tests/test_check_mt5_api.py`; su macOS si ferma alla fase `platform` |
| Ledger SQLite senza versione né backup | `PRAGMA user_version = 1`, `quick_check` e backup SQLite prima di migrare; un ledger più recente viene rifiutato senza toccarlo | `tests/test_ledger_schema.py` |
| MetaTrader5 assente dai NOTICE | nota nel generatore e nel file: licenza dichiarata MIT su PyPI, modulo binario nativo, redistribuzione da confermare | `THIRD_PARTY_NOTICES.md` |

## Checklist V1 (aggiornata al 30/11, candidata `9047744` + documenti) — **V1 IN ATTESA DI VERIFICA WINDOWS**

Stati: PASS = eseguito e superato nell'ambiente indicato; NOT VERIFIED = non ancora eseguito; BLOCKED = serve
un intervento del proprietario. Nessuna percentuale: 8 criteri PASS su Mac/CI, 0 verificati dall'utente su
Windows. Procedura unica di collaudo: [`WINDOWS_V1_ACCEPTANCE_TEST.md`](../WINDOWS_V1_ACCEPTANCE_TEST.md).

| # | Criterio | Stato | Evidenza / test | Ambiente | SHA | Residuo |
|---|---|---|---|---|---|---|
| 1 | Avvio e arresto affidabili | PASS (Mac, CI) · NOT VERIFIED (Windows utente) | `test_local_runtime.py`; launcher e desktop in CI | macOS ARM; runner Windows | `9766d6d` (CI 46411611220) | collaudo §6, §12 |
| 2 | Grafici con dati e provenienza | PASS Demo (Mac) · NOT VERIFIED MT5 | `test_synthetic_demo_candles…`, prova nel browser, badge fonte/qualità | macOS ARM | `9766d6d` | confronto H1 con MT5 (§9.2) |
| 3 | Simboli e timeframe | PASS (Mac) · NOT VERIFIED MT5 | M1…MN1 `test_every_app_interval_maps_to_its_mt5_timeframe`; simboli broker `test_stale_live_tick_keeps_verified_bars…` | macOS ARM | `63aef38` | §9.1, §9.6 |
| 4 | Indicatori verificati | PASS | `tests/test_indicators.py` (valori a mano, nessun look-ahead) | macOS ARM, CI | `63aef38` | VWAP non implementato: tick volume MT5 non è volume reale |
| 5 | EUR e valuta nativa | PASS (Mac) · NOT VERIFIED MT5 | `format.test.ts`, `test_usd_account_gets_eur_rate_only_from_a_fresh_broker_eurusd_tick` | macOS ARM | `63aef38` | Demo/Simulazione restano ledger virtuali in USD (D-decisione) |
| 6 | Connessione MT5 reale | BLOCKED (PC Windows) | script 9 passi; causa "worker deadline" corretta (R1) e provata in CI senza terminale | — | — | §5 |
| 7 | Saldi e prezzi coerenti con MT5 | BLOCKED (PC Windows) | — | — | — | §7, §9 |
| 8 | Strategie riproducibili e spiegabili | PASS | `tests/test_indicator_strategies.py`, `test_backtest_accepts_indicator_strategies…` | macOS ARM, CI | `ef6d4b1` | vedi tabella strategie |
| 9 | Backtest con costi, senza look-ahead | PASS | costi in `engine.py`; esecuzione alla barra successiva; walk-forward | macOS ARM, CI | `ef6d4b1` | singolo campione; OOS solo nel walk-forward SMA |
| 10 | Rischio applicato dal backend | PASS | `src/risk/`, `test_risk_manager.py` (16) | macOS ARM, CI | invariato | — |
| 11 | Demo e Simulazione separati | PASS | test parametrizzati; `test_demo_virtual_capital_never_appears_in_the_mt5_context` | macOS ARM, CI | `92c5073` | — |
| 12 | Test automatici | PASS (Mac, CI) | pytest 973/2 saltati, Vitest 92, tsc, ESLint, build, Ruff, cargo test 4 | macOS ARM; CI Windows/macOS | `9766d6d` (CI verde); nuovo SHA nell'issue #9 | §4 su Windows |
| 13 | Test Windows dell'utente | NOT VERIFIED | — | — | — | intera procedura |
| 14 | Nessun errore bloccante nascosto | PARZIALE: ora del server verificata su Windows il 10/12 (UTC+2, residuo 0, 9/9 PASS); W1/MN1 oltre 5 s alla prima lettura dello storico, corretto con un limite dedicato | `test_owner_case_utc_plus_2_synchronised_pc…`, `test_slow_first_history_download_gets_its_own_deadline…` | Windows (proprietario) e macOS ARM | `ec80b59` (Windows), nuovo SHA nell'issue #9 | W1/MN1 da riprovare su Windows; ora legale nello storico (limite dichiarato) |
| 15 | Ordini e automazione disabilitati | PASS | nessuna chiamata d'ordine nel codice; `test_connecting_and_reading_mt5_leaves_automation_stopped…` | macOS ARM, CI | `92c5073` | — |

### Stato delle strategie
| Strategia | Implementata | Nel backtest | Genera proposte | Esecuzione |
|---|---|---|---|---|
| SMA crossover | sì | sì (+ walk-forward) | sì (analisi) | no |
| EMA crossover / trend (EMA9/21/50, RSI14) | sì | no | sì (analisi) | no |
| RSI mean reversion | sì | sì | no | no |
| MACD crossover | sì | sì | no | no |
| Bollinger mean reversion | sì | sì | no | no |
| Breakout supporti/resistenze | sì | sì | no | no |
| Momentum, multi-indicatore, VWAP | no | no | no | no |

Stop loss e take profit: livelli teorici della proposta (`src/strategy/levels.py`) e protezione opzionale del
motore di backtest; le strategie di solo backtest escono con le proprie regole. Abilitarle per le proposte
richiede una decisione del proprietario (`AGENTS.md`). L'esecuzione resta disabilitata per tutte.

## Correzioni del 30/11 (prova del proprietario con MT5 Demo)
| Problema osservato | Causa | Correzione | Test |
|---|---|---|---|
| Dashboard con 10.000 USD invece del conto MT5 | dopo la verifica MT5 l'app restava nel contesto Demo (conto virtuale, capitale predefinito 10.000) | passaggio al contesto verificato; saldi Demo etichettati "non è un saldo broker" | `dopo la verifica MT5 riuscita passa al conto MT5 in euro…`, `test_demo_virtual_capital_never_appears_in_the_mt5_context` |
| Importi in EUR mostrati come "EUR" grezzo | numero + codice | `money()`: valuta del conto, formato italiano, nessuna conversione; valuta assente = "(valuta N/D)" | `format.test.ts`, `test_mt5_state_reports_the_terminal_balance_in_its_own_currency` |
| EURUSD non selezionabile in MT5 | catalogo fisso di 8 simboli | in MT5 simboli broker validati (EURUSD predefinito, suffissi) | `test_stale_live_tick_keeps_verified_bars_and_says_so` |
| Storico che scompare | un tick scaduto azzerava anche le candele | candele conservate, quota N/D con motivo | `test_api_stale_tick_clears_the_quote_but_keeps_verified_bars` |
| Candele Demo distorte | rumore indipendente, open = close −0,3%, volume a rampa | random walk deterministica, open = close precedente | `test_synthetic_demo_candles_are_continuous_and_ohlc_consistent` |

Limite noto, invariato: se il server MT5 usa un'ora diversa da UTC (es. UTC+2) le candele "nel futuro" sono
ancora scartate. Serve l'output dello script dal terminale del proprietario per decidere la correzione.

## Licenze e distribuzione (27/11)
| Controllo | Esito |
|---|---|
| Wheel distribuito `metatrader5-5.0.6231-cp311-cp311-win_amd64.whl` (sha256 `1e0fb5e4…918f918d`, 7 file, include `_core.cp311-win_amd64.pyd`) | ispezionato |
| `LICENSE.txt` nel wheel | **MIT completa**, "Copyright 2000-2025 MetaQuotes Ltd.": consente la redistribuzione se la nota di copyright e di permesso accompagna ogni copia |
| Pagine ufficiali (PyPI, documentazione MQL5 Python) | MIT su PyPI; nessuna restrizione di redistribuzione né EULA specifica del pacchetto. I "Terms and Conditions" del sito MQL5 non sono stati letti: riguardano il sito e il terminale, che l'app non distribuisce |
| Nota MIT nell'installer | prima: **assente** (nessun NOTICE nel bundle). Ora: `THIRD_PARTY_NOTICES.md` con il testo MIT di MetaQuotes nelle risorse Tauri e `LICENSE.txt` originale nel sidecar Windows |
| Dipendenze Python, npm, Rust | inventario rigenerato: nessuna licenza non dichiarata, nessuna GPL/AGPL. I testi completi delle altre licenze (MIT/BSD/Apache) **non** sono ancora inclusi: necessari prima di una release pubblica |
| Audit vulnerabilità | pip-audit 0, npm audit 0, cargo audit 0 vulnerabilità; 3 avvisi su dipendenze indirette di Tauri: `chrono` e `proc-macro-error` non mantenuti, `glib` 0.18 (solo Linux/GTK) "unsound" |
| Licenza del progetto | **manca `LICENSE`**: decisione del proprietario, non inventata |

Questo non è un parere legale. Per una candidata privata di test il blocco MetaTrader5 è risolto;
per la release pubblica servono la licenza del progetto e i testi completi delle licenze delle dipendenze.

Correzioni precedenti (R1–R7: worker MT5 su Windows, SDK nel `.venv` e nel sidecar, crash/timeout,
`tasklist` localizzato, profilo utente nella diagnostica): in `MT5_CONNECTION_FIX_REPORT.md` e
`EMERGENCY_DELIVERY_REPORT.md`.

## Test sull'albero candidato (macOS ARM, 27/11/2026)
- **Python:** compileall ok · pytest 927 passati / 2 saltati (solo Windows) / 1 warning (`websockets.legacy`
  deprecato, da uvicorn) · Ruff ok · `pip check` ok · pip-audit 0 vulnerabilità.
- **Frontend:** `npm ci` · Vitest 82 · `tsc` ok · `npm run lint` ok · `npm run build` ok · npm audit 0.
- **Rust:** `cargo test` 4 passati · `cargo check` ok · cargo audit 0 vulnerabilità, 3 avvisi (sopra).
- `git diff --check` ok. Su 25/11 (`1aeba37`, `49079ab`) i risultati restano attribuiti a quegli SHA.
- **CI Windows/macOS:** sullo SHA finale della PR #11, risultato nell'issue #9. Non si usano risultati di
  commit precedenti.

## Criteri di accettazione
| # | Criterio | Stato |
|---|---|---|
| 1 | Frontend e backend insieme | ✅ test API, prova nel browser |
| 2 | Desktop si avvia | ✅ CI su macOS ARM e Intel e su Windows Server; ⏳ Windows 11 |
| 3 | Sidecar | ✅ smoke frozen in CI, incluso il controllo MT5 |
| 4 | Dati coerenti | ✅ ledger per contesto, idempotenza |
| 5 | Prezzi frazionari | ✅ precisione dello strumento (test); ⏳ resa grafica con dati MT5 reali |
| 6 | Timezone | ✅ API: tutti gli orari con offset; ✅ MT5: nessuna conversione, scarto visibile; ⏳ ora reale del broker del proprietario |
| 7 | SQLite aggiornabile | ✅ versione, integrità, backup e rifiuto delle versioni future per il ledger. Gli altri database (controller dry-run, preferenze) restano con creazione idempotente. |
| 8 | Contesti isolati | ✅ test parametrizzati |
| 9 | MT5 read-only su Windows | ⏳ solo il proprietario può provarlo (`INSTALLATION_WINDOWS.md`) |
| 10 | Sicurezza | ✅ nessun segreto, nessun endpoint di scrittura broker, diagnostica senza dati del conto |
| 11 | CI verde sul candidato finale | vedi issue #9 |
| 12 | Revisione reciproca | NON VERIFICATO: Codex (issue #9) e Gemini (brief nell'issue #9, da consegnare) non hanno risposto. Il silenzio non vale come approvazione |
| 13 | Documentazione | ✅ questo report, `ARCHITECTURE.md`, `INSTALLATION_WINDOWS.md`, `INSTALLATION_MACOS.md`, `MT5_CONNECTION_FIX_REPORT.md`, `WORKLOG.md` |

## Cosa serve per approvare
1. **Proprietario, su Windows 11 con MT5 Demo aperto:** `.\.venv\Scripts\python.exe -m scripts.check_mt5_api --symbol EURUSD`,
   poi l'output incollato nell'issue #9. Se il passo 8 mostra uno scarto (es. +7200 s), si decide la
   correzione dell'ora del server su quella prova.
   Poi i passi 5–7 della stessa guida: Connessioni → Verifica MetaTrader 5 → conto in Panoramica.
2. **Codex e Gemini:** revisione indipendente di questo SHA (richiesta e brief nell'issue #9).
3. **Proprietario:** licenza del progetto; firma e notarizzazione (o candidata solo privata); approvazione
   esplicita del merge.

Installazione, aggiornamento e backup: `INSTALLATION_WINDOWS.md`, `INSTALLATION_MACOS.md`.
