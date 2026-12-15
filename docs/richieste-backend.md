# Richieste backend

## Metadati dell'unita di prezzo MT5

La risposta corrente di `GET /api/v1/market?context=mt5` non espone nei metadati una valuta o un'unita verificata per i prezzi dello strumento. Nell'osservazione locale, `metadata` contiene `clock`, `fetched_at`, `interval`, `price_digits`, `quality`, `source` e `volume_unit`, ma non `price_currency` o `price_unit`. Le unita degli indicatori prezzo, MACD e ATR sono `N/D`; RSI e Stocastico riportano `index`.

Richiesta:

- Esporre `metadata.price_currency` con la valuta del prezzo verificata dal terminale MT5, separata dalla valuta del conto.
- Restituire i campi solo quando la fonte terminale li conferma; altrimenti mantenere `N/D` e comunicare esplicitamente il motivo.
- Restituire in `Indicator.unit` l'unita effettiva per gli indicatori basati sui prezzi (prezzo, MACD e ATR) quando nota. RSI e Stocastico restano indici senza unita monetaria.
- Non dedurre valuta o unita dalla valuta del conto, dal nome del simbolo o da convenzioni del broker.

Il frontend usa un `metadata.price_currency` valido quando presente. In sua assenza mostra `N/D` con il motivo e non sostituisce il dato con la valuta del conto.
