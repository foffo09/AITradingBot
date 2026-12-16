# Linee guida V2: automazione Demo, time machine, ricerca

Trascrizione di `docs/LINEE_GUIDA_V2.pdf` (proprietario, 16/12/2026). In caso di dubbio fa fede il PDF.

**Stato: codice BLOCCATO** finché V1 e V1.1 non sono unite in `main` e il proprietario scrive `AVVIA V2`. La ricerca
(fase 0) può iniziare subito, senza modificare il branch V1. Agenti, Codex, regole e collaudo sono quelli di
`LINEE_GUIDA_V1.md`; base tecnica: `docs/PROGETTO_V2.md`.

## Fase 0: ricerca

Il `ricercatore` studia i bot di trading open source su GitHub e le pratiche documentate. Consegna
`docs/ricerca/V2.md`: per ogni idea, fonte, licenza, beneficio atteso, rischio, costo di integrazione.

Un'idea per "alzare il win rate" si adotta solo se, fuori campione e con spread, commissioni e slippage, migliora il
risultato medio per operazione senza peggiorare il drawdown. Un win rate alto da solo non significa guadagno.

## Fasi di sviluppo

Un branch e una PR per fase, cancellati dopo il merge. Aggiorna di conseguenza `push_verificato.sh`.

1. **Time machine:** replay storico e simulazione di 10.000 scenari, con seme fisso, costi inclusi, risultati
   etichettati come simulati, mai mescolati ai dati del conto. Mostra la distribuzione di esiti e drawdown, non una
   previsione.
2. Registro intenzioni e riconciliazione, senza invio ordini.
3. Esecutore Demo: solo XAUUSD, lotto minimo.
4. SL/TP e trailing stop.
5. Più posizioni e simboli, rischio aperto totale massimo 3%.
6. Miglioramenti approvati dalla ricerca (strategie combinate, filtri di volatilità e regime, multi-timeframe), uno
   alla volta.
7. VPS, facoltativo e solo con approvazione della spesa.

## Sicurezza

- Unico punto con `order_send`: `src/execution/mt5_demo_executor.py`.
- `trade_mode == DEMO` verificato a ogni ciclo; un conto reale ferma tutto.
- Automazione spenta per default; la abilita solo il proprietario.
- Stop loss obbligatorio, nessun duplicato, nessun ritentativo automatico, limiti di `config/risk_limits.json` mai
  alzati dagli agenti.

## Collaudo di ogni fase

Test offline, poi Windows. Dalla fase 3 le prove con ordini Demo le avvia il proprietario ed è presente: apertura,
modifica, chiusura, riavvio a metà, conto reale rifiutato (simulato), emergenza. Merge con le stesse condizioni della
V1.
