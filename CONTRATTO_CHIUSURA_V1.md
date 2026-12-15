# Contratto Claude Code — Chiusura V1 AITradingBot

Destinatario: Claude Code (Mac). Repository foffo09/AITradingBot, branch agents/claude-v1-review-20261124, Pull Request #11. Ultimo commit noto: 5fe7cb3.

## 1. Obiettivo
Portare la V1 fino alla chiusura reale: tutti i controlli su Mac completati, CI verde su tutti i job, procedura di collaudo Windows pronta e ripetibile, nessun problema bloccante aperto. La V1 non è completa quando il codice compila, ma quando funziona su MT5 reale su Windows.

## 2. Regole inviolabili
1. Usa solo il branch agents/claude-v1-review-20261124 e la PR #11. Niente altri branch, worktree o repository. Niente force push. Non sovrascrivere modifiche dell'utente.
2. Solo conto Demo, solo lettura. Nessun ordine, nessun invio automatico, automazione STOPPED, invio ordini disabilitato.
3. Non aggiungere offset temporali arbitrari e non modificare i timestamp per far passare un test.
4. Non allargare da solo i tuoi permessi in .claude/settings.json.
5. Non dichiarare superato un test Windows che non è stato eseguito dall'utente. Non dichiarare letta una pagina Notion vuota o non accessibile.
6. Non usare dati sintetici per dichiarare funzionante un'integrazione reale.
7. Mai pushare con test rossi. Ogni comando di verifica deve fermarsi al primo errore (set -e o &&) e il risultato va controllato prima del push.
8. Il conto verificato è in USD: nessun valore va mostrato come EUR senza un cambio disponibile e verificato.
9. Non fare il merge finché tutti i criteri della sezione 7 sono soddisfatti.

## 3. Stato attuale
Dichiarato da Claude Code nel suo log; va riconfermato nel codice. (Mercato chiuso, D3/D5, B1, B2, C, F, G, V2 solo documento, revisione indipendente in 5fe7cb3, 1079 Python e 101 frontend verdi, incidenti 51e5f6f e f729bad.)

## 4. Cosa manca: lavoro su Mac
Per ogni punto: correggi, aggiungi un test, esegui la suite, commit e push solo a test verdi.
- 4.1 CI: controlla la CI dell'ultimo commit; job macOS in coda o cancellati per mancanza di runner non contano come verdi. Non considerare valida la CI di un commit vecchio.
- 4.2 Nessun ordine: cerca order_send, order_check, positions_close, richieste trade e scritture verso MT5. Ogni chiamata deve essere irraggiungibile e coperta da test. Test automatico che fallisce se compare una chiamata di invio ordine fuori da un elenco esplicito e vuoto.
- 4.3 Login e tipo di conto: con un conto reale l'app rifiuta di leggere e si disconnette se possibile, oppure avvisa chiaramente. Test che simula un conto reale lungo tutto il flusso (login, aggancio automatico, segnali, rischio). TenTrade-Server non deve essere bloccato.
- 4.4 Orario: broker senza crypto → offset non verificato, scadenza definita, segnali bloccati. Cambio ora legale con offset salvato. Offset osservato ~3835 s: non assumerlo, misurarlo separando ora locale Windows, UTC, ora server, tick e candele; documentare la causa.
- 4.5 Spread: soglia 0,1% configurabile, valore predefinito documentato, spread reale nella diagnostica Windows.
- 4.6 Password: mai in log, eccezioni, risposte, diagnostica, pacchetto Windows; comportamento senza keyring.
- 4.7 Eventi: file assente, malformato o illeggibile → BLOCCO, non OPERARE. Test.
- 4.8 Limitatore: non aggirabile senza sessione, memoria limitata.
- 4.9 Hook e comandi: fermarsi al primo errore; controllo pre-push che rifiuta il push se la suite non è verde.
- 4.10 Valuta: con conto USD nessun importo in EUR; valori mancanti N/D con motivo, mai zero.
- 4.11 Documentazione: piano, registro, causa dell'orario, soglie configurabili.

## 5. Pacchetto di collaudo Windows
1. scripts/windows_diagnostica.ps1, unico, in sola lettura: Python, versione MetaTrader5, terminale; w32tm /query /status; collegamento senza avviare il terminale (broker, server, valuta, tipo conto Demo); per ogni simbolo (EURUSD, XAUUSD, crypto se presente, nomi letti dal terminale) offset tick vs UTC, offset candele, spread e costi; candele M1…MN1; avvio servizio, aggancio con MT5 aperto e chiuso; automazione STOPPED e ordini disabilitati; semaforo OPERARE/PRUDENZA/BLOCCO ed eventi.json mancante; password assente dai log; mai ordini.
2. Report unico diagnostica_windows_AAAAMMGG_HHMM.json + riepilogo leggibile: per ogni controllo ID, descrizione, OK / KO / NON ESEGUITO, valore misurato. Niente password, token o chiavi.
3. docs/COLLAUDO_WINDOWS.md: comandi esatti, launcher, build del servizio prima dell'installer, via d'uscita se manca Rust.
4. Checklist manuale breve: aspetto dell'interfaccia, grafici senza deformazioni, pulsante di emergenza.
Senza modificare lo stato del conto e senza privilegi di amministratore, salvo dove indicato.

## 6. Ciclo di lavoro
1. Sezione 4 su Mac con CI verde sui job disponibili. 2. Sezione 5 pubblicata sulla PR. 3. All'utente: commit da collaudare, comando esatto, cosa incollare. 4. L'utente incolla il report. 5. Ogni KO: causa, correzione, test di regressione, push. 6. Ripeti. 7. Collaudo superato solo con report senza KO sull'ultimo commit.

## 7. Criteri per dichiarare completata la V1
Connessione MT5 stabile e conto Demo riconosciuto; dati del conto coerenti e valuta corretta; quotazioni e candele valide su tutti i timeframe; timestamp corretti con causa dell'offset documentata; grafici e indicatori; segnali, strategie, backtest riproducibili; interfaccia stabile e launcher; test e CI verdi su tutti i job dell'ultimo commit; collaudo Windows senza KO sull'ultimo commit; automazione STOPPED e invio ordini disabilitato verificato nel codice; nessun problema bloccante aperto. Solo allora aggiornare la PR #11 e fare merge, se GitHub lo consente e l'utente lo autorizza. La V2 non inizia prima.

## 8. Report finale
Tabella con una riga per criterio della sezione 7: stato (FATTO / DA PROVARE SU WINDOWS / APERTO), prova, note. Separatamente: cose non verificate, scelte non validate su broker reale, rischi residui. Non nascondere errori e non arrotondare gli esiti.
