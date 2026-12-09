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

Esempio reale (Windows del proprietario, 4/12/2026): scarto +3835 s → offset UTC+1 (3600 s), residuo +235 s.
I 235 s non si correggono a mano: indicano un orologio del PC indietro di circa 4 minuti (da verificare con
`w32tm`, vedi `scripts/windows/diagnostica_mt5.ps1`).

## Regole che ne seguono
| Caso | Quotazione | Candele | Segnali |
|---|---|---|---|
| Offset calibrato, residuo ≤ soglia | mostrata (UTC) | mostrate (UTC) | ammessi |
| Offset calibrato, residuo > soglia | mostrata, scarto visibile | mostrate, scarto visibile | **bloccati** |
| Tick più vecchio di 120 s dopo la conversione | N/D "mercato chiuso o feed fermo" | mostrate | dipende dal residuo |
| Offset non calibrato | N/D | N/D | bloccati |
| Simbolo assente sul server | errore con il nome del simbolo | errore | bloccati |

La soglia è `MT5_MAX_CLOCK_SKEW_SECONDS` (predefinita 60 s, valida tra 1 e 450). Sotto il grafico l'app
mostra "Ora server MT5: UTC+1 … scarto orologio PC +235 s".

## Limiti noti
- **Ora legale nello storico.** Un solo offset vale per tutto lo storico letto. Le candele precedenti a un cambio
  d'ora del server risultano spostate di un'ora. Per correggerle servono le regole del fuso del broker, che MT5
  non espone tramite l'API Python.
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
