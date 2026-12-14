# Design system riutilizzabile

Il pacchetto in `frontend/src/design-system/` contiene token CSS e componenti
di presentazione generici. Non importa API, dati, configurazione o logica
dell'AITradingBot; per riutilizzarlo in un'altra app React basta copiare la
cartella e avere React come peer dependency.

## Contenuto

- `tokens.css`: colori per tema chiaro/scuro, spaziatura, tipografia, raggi,
  ombre e larghezza predefinita della sidebar.
- `components.tsx` / `components.css`: Sidebar, MetricCard, DataTable, Button,
  StatusBadge, CollapsiblePanel e SafetyBar.
- `index.ts`: esportazioni pubbliche.

## Uso

Importare i token una volta nell'entry point e i componenti dal pacchetto:

```tsx
import "./design-system/tokens.css";
import {
  Button,
  CollapsiblePanel,
  DataTable,
  MetricCard,
  SafetyBar,
  Sidebar,
  StatusBadge,
} from "./design-system";
```

Il tema è ereditato dall'attributo `data-theme` sull'elemento radice o su un
contenitore:

```tsx
<div data-theme={theme}>
  <MetricCard label="Elementi" value={count} description={source} />
</div>
```

I componenti ricevono contenuti già formattati dal chiamante: non applicano
formule, valute o fallback numerici. `DataTable` distingue `rows={undefined}`
(fonte non disponibile) da un array vuoto; chi lo usa fornisce il messaggio
adeguato in entrambi i casi. I pulsanti non hanno azioni applicative predefinite.
`CollapsiblePanel` accetta anche una funzione come contenuto e la invoca solo
quando il pannello viene aperto, per differire il montaggio dei contenuti.

Per una palette o una spaziatura diversa si possono sovrascrivere le variabili
`--ds-*` nel tema del progetto ospite. Le classi sono prefissate `ds-` per
limitare collisioni con gli stili dell'applicazione.
