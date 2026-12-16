# Orari MT5: come l'app li legge e li converte

## Cinque orologi diversi
| Orologio | Da dove viene | Come lo usa l'app |
|---|---|---|
| Ora locale di Windows | impostazioni del PC | mai, salvo per la diagnostica |
| UTC | `time.time()` del PC | riferimento di tutta l'app (API e grafici mostrano UTC) |
| Ora del server MT5 | orologio del broker (spesso UTC+2 d'inverno, UTC+3 d'estate) | misurata, mai impostata a mano |
| Timestamp dei tick (`time_msc`) | ora del server scritta come epoch | convertita: `UTC = tick − offset` |
| Timestamp delle candele (`time`) | ora del server scritta come epoch | convertita con lo stesso offset |

MT5 non restituisce UTC: scrive l'ora del server come se fosse UTC. Per questo, senza conversione, un broker
UTC+1 sembra "3600 s nel futuro".

## Come si misura l'offset (`src/broker/mt5_readonly.py`)
1. Alla connessione l'app guarda i simboli visibili nel Market Watch (massimo 30). Per circa 1,5 secondi
   aspetta un tick che **cambia**: un tick che cambia è appena arrivato, quindi il suo orario è "adesso"
   nell'ora del server.
2. `scarto = ora del tick − UTC del PC`. L'offset è lo scarto arrotondato al quarto d'ora (i fusi dei server
   sono multipli di 15 minuti). Il resto è il **residuo**: orologio del PC sfasato più la latenza.
3. Ogni lettura successiva rifà la misura se trova un tick che avanza. Quando il server cambia ora (ora
   legale), il primo tick dopo il cambio viene rifiutato. Dalla lettura successiva l'offset è già quello nuovo.
4. Senza nessun tick che avanza (mercato chiuso, feed fermo) l'offset **non è calibrato**. In quel caso
   quotazioni e candele restano N/D con il motivo: niente valori di riserva e niente offset predefinito.

Dati reali dal Windows del proprietario:
- **4/12, prima della correzione:** scarto grezzo di circa +3835 s, misurato su un tick non necessariamente fresco.
  L'ipotesi "UTC+1 più 235 s di orologio" **non è stata confermata**.
- **10/12, su `ec80b59`, server TenTrade-Server, MT5 5.0.0.6380:**
  - offset misurato da tick vivi: **+7200 s (UTC+2)**;
  - residuo **0 s**; PC allineato all'ora di rete (`w32tm`);
  - quotazione fresca (0,2 s); 9/9 passi PASS; 200 candele da M1 a D1.

  W1 e MN1 andavano oltre il limite di 5 s alla prima lettura dello storico: corretto, vedi sotto.

## Causa del +3835 s del 4/12
Lo scarto grezzo è *ora del tick − UTC del PC*. Su un tick che avanza vale *offset del server + sfasamento del PC*.
Su un tick fermo vale invece *offset − età del tick*.

Il 10/12, con tick vivi, sullo stesso server sono stati misurati +7200 s (UTC+2) con residuo 0 e PC allineato. Il 4/12
il codice non controllava se il tick si muoveva. 3835 s è compatibile con UTC+2 e un tick vecchio di 3365 s (circa
56 minuti). Non è compatibile con UTC+1 più 235 s di orologio, perché il PC risultava allineato all'ora di rete.

Questa resta la spiegazione più probabile, non una prova. La conferma arriva dalla diagnostica Windows
(`scripts/windows_diagnostica.ps1`, controlli `T-…`): per ogni simbolo separa
- ora locale di Windows e UTC;
- scarto grezzo del tick, offset al quarto d'ora e residuo;
- ora del server;
- distanza della candela M1 in corso dall'ora del server (deve stare tra −60 e 0 s);
- se il tick si stava muovendo;
- lo sfasamento del PC letto da `w32tm`.

## Soglie configurabili
| Cosa | Dove | Predefinito | Note |
|---|---|---|---|
| Sfasamento massimo dell'orologio | `MT5_MAX_CLOCK_SKEW_SECONDS` | 60 s | da 1 a 450 s; oltre, i segnali sono bloccati |
| Spread massimo rispetto al prezzo | `MT5_MAX_SPREAD_PRICE` | 0,001 (0,1%) | da 0,0001 a 0,01. È una scelta non validata su un broker reale; la diagnostica mostra lo spread reale (`S-…`) da confrontare |
| Spread massimo rispetto alla volatilità | `MAX_SPREAD_ATR` nel codice | 0,5 × ATR14 | |
| Età massima dell'offset salvato | `STORED_CLOCK_MAX_AGE_S` nel codice | 31 giorni | poi a mercato chiuso le candele sono N/D |
| Semaforo eventi | `config/eventi.json` | OPERARE | file mancante, malformato o illeggibile = BLOCCO |
| Limiti di rischio | `config/risk_limits.json` | 1% / 3% / 3% | file mancante o non valido = valori predefiniti, mai più larghi |

Le variabili d'ambiente si impostano prima dell'avvio, per esempio `$env:MT5_MAX_SPREAD_PRICE = '0.002'` in PowerShell.
Un valore fuori dai limiti viene ignorato e si usa quello predefinito.

## Regole che ne seguono
| Caso | Quotazione | Candele | Segnali |
|---|---|---|---|
| Offset calibrato, residuo ≤ soglia | mostrata (UTC) | mostrate (UTC) | ammessi |
| Offset calibrato, residuo > soglia | mostrata, scarto visibile | mostrate, scarto visibile | **bloccati** |
| Tick più vecchio di 120 s dopo la conversione | N/D "mercato chiuso o feed fermo" | mostrate | dipende dal residuo |
| Offset non calibrato | N/D | N/D | bloccati |
| Simbolo assente sul server | errore con il nome del simbolo | errore | bloccati |

La soglia è `MT5_MAX_CLOCK_SKEW_SECONDS` (predefinita 60 s, valida tra 1 e 450). Sotto il grafico l'app
mostra, per esempio, "Ora server MT5: UTC+2 … scarto orologio PC +0 s".

## Prima lettura di W1 e MN1
La prima richiesta di candele settimanali o mensili obbliga il terminale a scaricare quello storico dal server
del broker: sul PC del proprietario ha richiesto 5,27 s. Le letture dello storico hanno ora un limite proprio
(30 s, `_HISTORY_SECONDS` in `src/broker/mt5_process.py`). Quotazioni, conto e posizioni restano a 5 s.
Se una lettura va comunque oltre il limite (11/12: 30,25 s al primo scaricamento), il terminale continua a
scaricare da solo. L'app riconnette il worker, mostra "scaricamento dello storico in corso" e riprova alle
letture successive, al massimo 3 volte per simbolo e timeframe. Dopo 3 tentativi si ferma e chiede di aprire quel
grafico in MT5 e poi premere "Verifica MetaTrader 5". Nessuna candela viene inventata.
La diagnostica prova comunque tutti i 9 timeframe.

## Limiti noti
- **Ora legale nello storico.** Un solo offset vale per tutto lo storico letto. Le candele precedenti a un cambio
  d'ora del server risultano spostate di un'ora. Per correggerle servono le regole del fuso del broker, che MT5
  non espone tramite l'API Python: ricavarle da un'ipotesi (per esempio "ora legale europea") sarebbe un offset
  inventato. Per questo il limite è **segnalato nell'app**, sotto il grafico, e qui.
- **Mercato chiuso o feed fermo.** L'API Python non espone gli orari delle sessioni di trading. L'app distingue
  "nessun tick recente" da "dati non validi", ma non può dire se il mercato è chiuso per orario o se il feed è
  fermo. Il messaggio indica entrambe le possibilità.
- **Simboli aggiunti al Market Watch.** Prima di leggere tick e storico l'app chiama `symbol_select`, che
  aggiunge il simbolo al Market Watch. Non è un'operazione di trading.

## Test (macOS, con un terminale di prova etichettato come fixture)
`tests/test_mt5_readonly.py` copre:
- offset diversi (UTC+0, +1, +2, +5:30, −0:30);
- il caso reale +3835 s;
- il cambio di ora legale;
- il mercato chiuso alla connessione;
- un tick che si ferma dopo la calibrazione;
- un simbolo inesistente;
- la soglia configurabile.

`tests/test_mt5_dashboard_path.py` verifica che i segnali vengano bloccati via API.

## Mercato chiuso (fine settimana, festivi) — 14/12/2026

Senza tick nuovi l'ora del server non si può misurare. Prima il grafico restava vuoto (collaudo del 12/12, sabato). Ora:

1. **Simbolo aperto 24 ore su 24.** Se nessun simbolo visibile in Market Watch avanza, l'app prova fino a 3 simboli crypto del broker (nomi che iniziano con `BTC` o `ETH`): li aggiunge a Market Watch (non è un'operazione di trading) e misura l'offset dai loro tick. Se avanzano, l'orologio è **verificato** come a mercato aperto.
2. **Ultimo offset misurato.** Altrimenti l'app riusa l'ultimo offset misurato da tick live **sullo stesso server**, salvato in `mt5_clock.json` nella cartella dati (offset, residuo, simbolo, data della misura, server; nessun dato del conto). Vale al massimo 31 giorni. Le candele vengono posizionate in UTC con quell'offset, che viene mostrato come **NON VERIFICATO** con la data della misura; **segnali e quotazione restano bloccati** finché un tick live non lo conferma.
3. **Altrimenti** resta l'errore "clock not calibrated", nessun offset viene inventato.

L'offset salvato non viene mai scritto da una misura non verificata e non vale per un altro server. Se nel frattempo il server ha cambiato ora legale, il primo tick live sostituisce il valore salvato (test `test_live_tick_replaces_the_stored_offset_after_a_dst_change`); fino ad allora le candele possono essere spostate di un'ora, come già indicato sotto il grafico.

Test: `tests/test_mt5_readonly.py` (`test_closed_market_*`, `test_stored_offset_*`), `tests/test_mt5_process.py::test_only_a_verified_clock_is_stored_for_the_next_connect`, `tests/test_mt5_dashboard_path.py` (segnali bloccati, motivo nel mercato).
