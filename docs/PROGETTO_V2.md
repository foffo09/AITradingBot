# Progetto V2 — automazione su conto Demo (solo documento, NON iniziata)

Stato: proposta. La V2 parte solo dopo il merge della V1 e l'approvazione esplicita del proprietario (contratto, art. 7–8).
Nessuna riga di codice V2 è presente nella V1: invio ordini disabilitato, automazione STOPPED.

## 1. Obiettivo

Far eseguire all'app, **solo su un conto Demo MT5**, le operazioni che oggi propone soltanto:
apertura e chiusura, modifica di SL/TP, trailing stop, più posizioni entro il rischio totale, nessun duplicato,
ripresa dello stato dopo un riavvio, registro di ogni decisione con il motivo. In seguito un VPS facoltativo.
Nessun servizio a pagamento obbligatorio.

## 2. Principi che non cambiano

1. **Solo Demo**, verificato a ogni ciclo (`account_info().trade_mode == DEMO`); un conto reale ferma tutto.
2. **Un solo punto d'invio**: un nuovo modulo `src/execution/mt5_demo_executor.py`, l'unico autorizzato a chiamare
   `order_send`. Il test che oggi vieta i nomi di trading nel lettore resta valido per tutti gli altri moduli.
3. **Interruttore generale** spento per default (`config/automazione.json`: `"abilitata": false`) più l'arresto di
   emergenza già presente nella barra in alto, che diventa anche "chiudi tutto e ferma".
4. **Rischio prima di tutto**: ogni ordine passa da `lot_check` (1% / 3% / 3% da `config/risk_limits.json`), dal
   semaforo eventi (`config/eventi.json`), dall'orologio verificato e dal controllo spread. Nessuno può essere saltato.
5. **Niente dati inventati**: senza quotazione live, orologio verificato o specifiche del simbolo, nessun ordine.

## 3. Componenti

| Componente | Cosa fa |
|---|---|
| Motore decisioni | a ogni candela chiusa: segnali (`src/strategy/mt5_signals.py`), filtro strategia scelta, controllo rischio → intenzione d'ordine |
| Registro intenzioni (SQLite) | ogni intenzione con id univoco (simbolo, strategia, candela, direzione): impedisce i duplicati e permette la ripresa |
| Esecutore Demo | `order_send` con `magic` dell'app e commento con l'id dell'intenzione; verifica il risultato (`retcode`) e lo registra |
| Gestore posizioni | modifica SL/TP, trailing stop (passo minimo = `stops_level` del broker), chiusura per segnale opposto o fine sessione |
| Riconciliazione | all'avvio e ogni minuto confronta posizioni MT5 (filtrate per `magic`) con il registro; differenze → BLOCCO e avviso |
| Registro decisioni | una riga per ogni decisione, anche "nessuna azione", con motivo, dati usati e versione della strategia |

## 4. Regole operative

- Più posizioni contemporanee solo se il rischio aperto totale resta ≤ 3% del capitale (stop loss obbligatorio).
- Perdita giornaliera ≥ 3% → nessuna nuova apertura fino al giorno dopo (ora del server convertita in UTC).
- Semaforo PRUDENZA → rischio per operazione dimezzato; BLOCCO → nessuna nuova apertura, gestione delle posizioni aperte invariata.
- Mai più di un'intenzione per (simbolo, strategia, candela). Un ordine rifiutato non viene ritentato in automatico.
- Dopo un riavvio: riconciliazione prima di qualsiasi nuova decisione.

## 5. Fasi proposte

1. Registro intenzioni + riconciliazione in sola lettura (nessun invio): mostra cosa *farebbe* l'app.
2. Esecutore Demo dietro interruttore, un solo simbolo (XAUUSD), lotto minimo.
3. Modifica SL/TP e trailing stop.
4. Più posizioni e più simboli entro il rischio totale.
5. Facoltativo: guida per un VPS Windows con MT5 (nessun servizio a pagamento richiesto dall'app).

## 6. Collaudo richiesto per ogni fase

Test offline con terminale simulato (come `tests/test_mt5_readonly.py`), più un collaudo su Windows del proprietario
con conto Demo: apertura, modifica, chiusura, riavvio a metà operazione, conto reale rifiutato, arresto di emergenza.
