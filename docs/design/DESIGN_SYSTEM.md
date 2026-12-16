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
quando il pannello viene aperto, per differire il montaggio dei contenuti. Con `open` e
`onOpenChange` diventa controllato: l'host può aprirlo da un link (per esempio
una voce della barra laterale); `id` permette di raggiungerlo con lo scroll.

Per una palette o una spaziatura diversa si possono sovrascrivere le variabili
`--ds-*` nel tema del progetto ospite. Le classi sono prefissate `ds-` per
limitare collisioni con gli stili dell'applicazione.

## Schema a pagina unica (V1.1)

Riferimento visivo: `docs/design/Design_1.pdf` (solo impaginazione e stile: i dati
del mock sono finti e non vanno mai riprodotti nell'app).

- Una sola pagina, divisa in sezioni con `id` stabile e titolo `h2`. La `Sidebar`
  non cambia pagina: porta alla sezione (`scrollIntoView`) e, se la sezione è
  chiusa in un `CollapsiblePanel` controllato, lo apre.
- Il contenuto secondario sta in pannelli a scomparsa, montati solo quando si
  aprono: la pagina non fa richieste in più all'avvio.
- La `SafetyBar` resta fissa in alto (`position: sticky`) con le informazioni di
  sicurezza; le sezioni hanno `scroll-margin-top` per non finirci sotto.

## Movimento

- Solo decorativo e leggero: dissolvenza delle sezioni, rotazione 3D del logo
  all'avvio, pulsazione dei punti di stato. Mai trasformazioni su grafici,
  tabelle o numeri.
- Solo CSS, niente librerie: nessun costo sull'avvio.
- Spento con `data-motion="off"` sull'elemento radice (preferenza dell'utente) e
  sempre spento con `prefers-reduced-motion: reduce`.
